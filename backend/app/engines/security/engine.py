"""Güvenlik motorunun giriş noktası: tüm tarayıcıları çalıştırır, sonuçları birleştirir ve risk skorunu hesaplar."""

import ast

from app.engines.discovery.manifests import Dependency
from app.services.scanner import SourceFile

from .dependencies import check_dependencies
from .findings import Finding
from .generic_sast import scan_dockerfile, scan_javascript, scan_sensitive_file
from .python_sast import scan_python
from .risk import compute_risk, risk_summary_text
from .rules import RULES, SEVERITIES
from .secrets import scan_secrets


def scan_code(files: list[SourceFile], python_trees: dict[str, ast.AST]) -> list[Finding]:
    findings: list[Finding] = []
    for f in files:
        findings += scan_sensitive_file(f)
        if f.content is None:
            continue
        findings += scan_secrets(f)
        if f.extension == ".py":
            findings += scan_python(f, python_trees.get(f.path))
        findings += scan_javascript(f)
        findings += scan_dockerfile(f)
    return findings


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen = set()
    out = []
    for f in findings:
        key = (f.rule_id, f.file_path, f.line)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def build_security_report(code_findings: list[Finding], deps: list[Dependency], files_scanned: int) -> dict:
    dep_findings, dep_status, vuln_map = check_dependencies(deps)
    findings = _dedupe(code_findings + dep_findings)

    risk, contributions = compute_risk(findings)

    order = {s: i for i, s in enumerate(SEVERITIES)}
    indexed = sorted(
        zip(findings, contributions),
        key=lambda fc: (order[fc[0].effective_severity], fc[0].in_test, -fc[1], fc[0].file_path, fc[0].line or 0),
    )
    total_contrib = sum(contributions) or 1.0
    finding_dicts = []
    for i, (f, c) in enumerate(indexed, start=1):
        d = f.to_dict(i)
        d["score_impact"] = round(risk["score"] * c / total_contrib, 1)
        finding_dicts.append(d)

    risk["summary"] = risk_summary_text(risk, finding_dicts)
    risk["top_drivers"] = [
        {"id": d["id"], "title": d["title"], "file_path": d["file_path"], "line": d["line"],
         "severity": d["severity"], "points": d["score_impact"]}
        for d in sorted(finding_dicts, key=lambda d: d["score_impact"], reverse=True)[:5]
        if d["score_impact"] > 0
    ]

    return {
        "risk": risk,
        "findings": finding_dicts,
        "scan": {
            "files_scanned": files_scanned,
            "rules": len(RULES),
            "dependencies_checked": sum(1 for d in deps if d.version),
            "dependency_check": dep_status,
        },
        "vulnerable_packages": vuln_map,
    }
