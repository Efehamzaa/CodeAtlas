"""Analiz hattı: klonla → tara → keşfet → kodu çözümle → güvenlik → mimari → rehber → AI."""

import logging
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import datetime, timezone

from app.engines.ai.explainer import explain
from app.engines.architecture.code_parsers import parse_javascript, parse_python, python_router_prefixes
from app.engines.architecture.graph import build_architecture
from app.engines.discovery.manifests import collect_dependencies
from app.engines.discovery.technologies import detect_technologies
from app.engines.knowledge.guide import build_guide
from app.engines.security.engine import build_security_report, scan_code
from app.engines.security.rules import SEVERITIES
from app.services import repository_service
from app.services.repository_service import RepoRef
from app.services.scanner import CODE_LANGUAGES, scan_repository

log = logging.getLogger(__name__)

STEPS = [
    ("clone", "Depo indiriliyor"),
    ("scan", "Dosyalar taranıyor"),
    ("discovery", "Teknolojiler ve bağımlılıklar belirleniyor"),
    ("parse", "Kod yapısı çözümleniyor"),
    ("security", "Güvenlik kuralları çalıştırılıyor"),
    ("dependencies", "Bağımlılık zafiyetleri sorgulanıyor"),
    ("architecture", "Mimari diyagramlar oluşturuluyor"),
    ("ai", "Açıklamalar hazırlanıyor"),
]

LANGUAGE_COLORS = {
    "Python": "#5b8fd6", "TypeScript": "#4aa3c7", "JavaScript": "#e3c45a", "HTML": "#e07a52", "CSS": "#9b7fd1",
    "SCSS": "#c27aa5", "Java": "#c9864a", "Go": "#5fc0c9", "Rust": "#c98a6a", "C#": "#6fb36f", "C++": "#d46a8f",
    "C": "#8a9bb0", "Ruby": "#d05a5a", "PHP": "#8a8fd6", "Shell": "#7fbf7f", "Kotlin": "#b07fe0", "Swift": "#f08a5a",
    "Vue": "#5fbf8f", "Svelte": "#f0784a", "Jupyter": "#e8a04a", "SQL": "#c0a070", "Docker": "#4a90c0",
}

ProgressFn = Callable[[str], None]


def _language_stats(files) -> list[dict]:
    lines: Counter = Counter()
    counts: Counter = Counter()
    for f in files:
        if f.language in CODE_LANGUAGES and not f.minified:
            lines[f.language] += f.lines
            counts[f.language] += 1
    total = sum(lines.values()) or 1
    return [
        {"name": lang, "files": counts[lang], "lines": n, "percent": round(100 * n / total, 1), "color": LANGUAGE_COLORS.get(lang, "#8a9bb0")}
        for lang, n in lines.most_common()
    ]


def run_analysis(analysis_id: str, ref: RepoRef, progress: ProgressFn) -> dict:
    started = time.monotonic()
    repo_path = None
    try:
        progress("clone")
        repo_path, commit = repository_service.clone_repository(ref)

        progress("scan")
        scan = scan_repository(repo_path)
        files = scan.files

        progress("discovery")
        deps, package_jsons = collect_dependencies(files)
        technologies = [t.to_dict() for t in detect_technologies(deps, files)]

        progress("parse")
        infos = {}
        trees = {}
        for f in files:
            if f.content is None or f.minified:
                continue
            if f.extension == ".py":
                info, tree = parse_python(f)
                infos[f.path] = info
                if tree is not None:
                    trees[f.path] = tree
                    # FastAPI/Flask router önekini endpoint yollarına ekle
                    prefixes = python_router_prefixes(tree)
                    if len(prefixes) == 1:
                        for r in info.routes:
                            r.path = (prefixes[0].rstrip("/") + "/" + r.path.lstrip("/")).rstrip("/") or "/"
            elif f.extension in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte"}:
                if not f.path.endswith(".d.ts"):
                    infos[f.path] = parse_javascript(f)

        progress("security")
        code_findings = scan_code(files, trees)

        progress("dependencies")
        security = build_security_report(code_findings, deps, files_scanned=sum(1 for f in files if f.content is not None))
        vulnerable = security.pop("vulnerable_packages")

        progress("architecture")
        order = {s: i for i, s in enumerate(SEVERITIES)}
        finding_counts: dict[str, dict] = defaultdict(lambda: {"count": 0, "max": None})
        for fd in security["findings"]:
            fc = finding_counts[fd["file_path"]]
            fc["count"] += 1
            if fc["max"] is None or order[fd["severity"]] < order[fc["max"]]:
                fc["max"] = fd["severity"]
        arch = build_architecture(files, infos, package_jsons, dict(finding_counts))

        languages = _language_stats(files)
        code_files = [f for f in files if f.language in CODE_LANGUAGES and not f.minified]
        stats = {
            "total_files": len(files),
            "code_files": len(code_files),
            "code_lines": sum(f.lines for f in code_files),
            "total_lines": sum(f.lines for f in files),
            "test_files": sum(1 for f in files if f.is_test),
            "skipped_large_files": scan.skipped_large,
            "skipped_symlinks": scan.skipped_symlinks,
            "truncated": scan.truncated,
            "languages": languages,
        }

        dep_sev: dict[str, str] = {}
        for fd in security["findings"]:
            if fd.get("package"):
                dep_sev[f"{fd['package']['ecosystem']}:{fd['package']['name'].lower()}"] = fd["severity"]
        dependencies = []
        for d in sorted(deps, key=lambda d: (d.ecosystem, d.is_dev, d.name.lower())):
            key = f"{d.ecosystem}:{d.name.lower()}"
            dependencies.append({
                **d.to_dict(),
                "vulnerabilities": len(vulnerable.get(key, [])),
                "max_severity": dep_sev.get(key),
            })

        guide = build_guide(
            files, languages, technologies, arch, package_jsons,
            deps_files=sorted({d.source_file for d in deps}), stats=stats,
        )
        arch.pop("_layer_of", None)
        arch.pop("_in_degree", None)

        report = {
            "id": analysis_id,
            "schema_version": 2,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "repository": {
                "url": ref.web_url, "host": ref.host, "owner": ref.owner, "name": ref.name,
                "full_name": f"{ref.owner}/{ref.name}", "commit": commit,
            },
            "stats": stats,
            "technologies": technologies,
            "dependencies": dependencies,
            "security": security,
            "architecture": arch,
            "guide": guide,
        }

        progress("ai")
        report["ai"] = explain(report)
        report["duration_seconds"] = round(time.monotonic() - started, 1)
        return report
    finally:
        repository_service.cleanup(repo_path)
