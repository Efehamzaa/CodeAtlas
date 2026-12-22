"""Bağımlılıkları OSV.dev açık zafiyet veritabanında sorgular (SCA)."""

import logging
import math
import re
from concurrent.futures import ThreadPoolExecutor

import requests

from app.core.config import settings
from app.engines.discovery.manifests import Dependency

from .findings import Finding

log = logging.getLogger(__name__)

OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_VULN = "https://api.osv.dev/v1/vulns/{}"
MAX_VULN_DETAILS = 200
SEVERITY_ORDER = ["info", "low", "medium", "high", "critical"]


# --- CVSS v3 temel skor hesabı (vektör metninden) ------------------------------
_CVSS_W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3_score(vector: str) -> float | None:
    try:
        parts = dict(p.split(":", 1) for p in vector.split("/")[1:])
        scope_changed = parts["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[parts["PR"]]
        iss = 1 - (1 - _CVSS_W["C"][parts["C"]]) * (1 - _CVSS_W["I"][parts["I"]]) * (1 - _CVSS_W["A"][parts["A"]])
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
        exploit = 8.22 * _CVSS_W["AV"][parts["AV"]] * _CVSS_W["AC"][parts["AC"]] * pr * _CVSS_W["UI"][parts["UI"]]
        if impact <= 0:
            return 0.0
        raw = 1.08 * (impact + exploit) if scope_changed else impact + exploit
        return _roundup(min(raw, 10))
    except (KeyError, ValueError, IndexError):
        return None


def _score_to_severity(score: float) -> str:
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    if score > 0:
        return "low"
    return "info"


def vuln_severity(vuln: dict) -> tuple[str, float | None]:
    score = None
    for sev in vuln.get("severity") or []:
        if str(sev.get("type", "")).startswith("CVSS_V3"):
            score = cvss3_score(sev.get("score", ""))
            if score is not None:
                break
    label = str((vuln.get("database_specific") or {}).get("severity", "")).upper()
    mapped = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "MEDIUM": "medium", "LOW": "low"}.get(label)
    if mapped:
        return mapped, score
    if score is not None:
        return _score_to_severity(score), score
    return "medium", None


def _version_key(v: str) -> tuple:
    parts = re.findall(r"\d+|[A-Za-z]+", v)
    return tuple((0, int(p)) if p.isdigit() else (-1, p) for p in parts)


def fixed_version(vuln: dict, pkg_name: str, current: str) -> str | None:
    candidates = []
    for aff in vuln.get("affected") or []:
        if (aff.get("package") or {}).get("name", "").lower() != pkg_name.lower():
            continue
        for rng in aff.get("ranges") or []:
            for ev in rng.get("events") or []:
                fixed = ev.get("fixed")
                if fixed and _version_key(fixed) > _version_key(current):
                    candidates.append(fixed)
    return min(candidates, key=_version_key) if candidates else None


def _fetch_vuln(vid: str) -> tuple[str, dict | None]:
    try:
        r = requests.get(OSV_VULN.format(vid), timeout=settings.OSV_TIMEOUT_SECONDS)
        return vid, (r.json() if r.status_code == 200 else None)
    except (requests.RequestException, ValueError):
        return vid, None


def check_dependencies(deps: list[Dependency]) -> tuple[list[Finding], str, dict[str, list[str]]]:
    """Döner: (bulgular, durum, paket anahtarı -> zafiyet kimlikleri).

    durum: "ok" | "skipped" | "failed" | "partial"
    """
    queryable = [d for d in deps if d.version]
    if not settings.OSV_ENABLED:
        return [], "skipped", {}
    if not queryable:
        return [], "ok", {}

    queries = [{"package": {"name": d.name, "ecosystem": d.ecosystem}, "version": d.version} for d in queryable]
    results: list[dict] = []
    try:
        for start in range(0, len(queries), 500):
            r = requests.post(OSV_BATCH, json={"queries": queries[start:start + 500]}, timeout=settings.OSV_TIMEOUT_SECONDS)
            r.raise_for_status()
            results.extend(r.json().get("results") or [])
    except (requests.RequestException, ValueError) as exc:
        log.warning("OSV sorgusu başarısız: %s", exc)
        return [], "failed", {}

    per_dep: list[tuple[Dependency, list[str]]] = []
    all_ids: list[str] = []
    for dep, res in zip(queryable, results):
        ids = [v["id"] for v in (res or {}).get("vulns") or [] if "id" in v]
        if ids:
            per_dep.append((dep, ids))
            all_ids.extend(i for i in ids if i not in all_ids)

    status = "ok"
    if len(all_ids) > MAX_VULN_DETAILS:
        status = "partial"
    details: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for vid, data in pool.map(_fetch_vuln, all_ids[:MAX_VULN_DETAILS]):
            if data:
                details[vid] = data

    findings: list[Finding] = []
    vuln_map: dict[str, list[str]] = {}
    for dep, ids in per_dep:
        worst = "low"
        worst_score = None
        fixes: list[str] = []
        advisories = []
        for vid in ids:
            data = details.get(vid) or {}
            sev, score = vuln_severity(data) if data else ("medium", None)
            if SEVERITY_ORDER.index(sev) > SEVERITY_ORDER.index(worst):
                worst = sev
            if score is not None and (worst_score is None or score > worst_score):
                worst_score = score
            fx = fixed_version(data, dep.name, dep.version) if data else None
            if fx:
                fixes.append(fx)
            aliases = data.get("aliases") or []
            cve = next((a for a in aliases if a.startswith("CVE-")), None)
            advisories.append({
                "id": vid,
                "cve": cve,
                "summary": (data.get("summary") or data.get("details") or "").strip().split("\n")[0][:220],
                "severity": sev,
                "fixed": fx,
            })

        target = max(fixes, key=_version_key) if fixes else None
        key = f"{dep.ecosystem}:{dep.name.lower()}"
        vuln_map[key] = ids
        top = sorted(advisories, key=lambda a: SEVERITY_ORDER.index(a["severity"]), reverse=True)
        ids_text = ", ".join(a["cve"] or a["id"] for a in top[:4]) + (f" ve {len(top) - 4} kayıt daha" if len(top) > 4 else "")
        how = (
            f"{dep.name} paketini en az {target} sürümüne yükseltin" if target
            else f"{dep.name} için yamalı bir sürüm yayımlanmamış olabilir; paketi değiştirmeyi veya etkilenen özelliği kullanmamayı değerlendirin"
        )
        cmd = f"pip install -U '{dep.name}>={target}'" if dep.ecosystem == "PyPI" and target else (
            f"npm install {dep.name}@{target}" if target else None)
        rec = how + (f" (ör. {cmd})." if cmd else ".") + f" Ardından {dep.source_file} dosyasındaki sürümü güncelleyin."
        approx = "" if dep.exact else f" Not: sürüm '{dep.spec}' aralığından tahmin edildi; kurulu sürüm daha yeni olabilir."
        findings.append(Finding(
            "DEP-VULNERABLE", dep.source_file, None,
            snippet=f"{dep.name} {dep.spec or dep.version}",
            detail=f"{dep.name} {dep.version}: {len(ids)} kayıtlı zafiyet ({ids_text}).{approx}",
            severity=worst,
            confidence="high" if dep.exact else "medium",
            in_test=dep.is_dev,
            extra={
                "title": f"{dep.name} {dep.version} sürümünde bilinen zafiyet",
                "recommendation": rec,
                "references": [f"https://osv.dev/vulnerability/{a['id']}" for a in top[:3]],
                "package": {
                    "name": dep.name, "ecosystem": dep.ecosystem, "version": dep.version,
                    "fixed_version": target, "cvss": worst_score, "advisories": top[:10],
                    "is_dev": dep.is_dev,
                },
            },
        ))
    return findings, status, vuln_map
