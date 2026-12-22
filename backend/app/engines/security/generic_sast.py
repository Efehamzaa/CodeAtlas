"""JavaScript/TypeScript, Dockerfile ve depo dosyaları için güvenlik kuralları."""

import re
from pathlib import PurePosixPath

from app.services.scanner import SourceFile

from .findings import Finding, clip
from .secrets import env_has_real_values

JS_EXTENSIONS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte"}

JS_RULES: list[tuple[str, re.Pattern, str]] = [
    ("JS-EVAL", re.compile(r"(?<![\w.$])eval\s*\(\s*(?!['\"`][^'\"`]*['\"`]\s*\))"), "high"),
    ("JS-EVAL", re.compile(r"\bnew\s+Function\s*\("), "high"),
    ("JS-XSS-HTML", re.compile(r"\.(?:inner|outer)HTML\s*\+?=(?!=)\s*(?!['\"`]\s*['\"`]?\s*;?\s*$)"), "medium"),
    ("JS-XSS-HTML", re.compile(r"dangerouslySetInnerHTML\s*=\s*\{"), "medium"),
    ("JS-XSS-HTML", re.compile(r"\bdocument\.write(?:ln)?\s*\("), "medium"),
    ("JS-XSS-HTML", re.compile(r"v-html\s*="), "medium"),
    ("JS-TLS-VERIFY-OFF", re.compile(r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED['\"]?\s*\]?\s*=\s*['\"]?0"), "medium"),
    ("JS-TOKEN-LOCALSTORAGE", re.compile(r"localStorage\.setItem\s*\(\s*['\"`][^'\"`]*(?:token|jwt|auth|session)[^'\"`]*['\"`]", re.I), "low"),
    ("JS-CORS-WILDCARD", re.compile(r"(?:origin\s*:\s*['\"]\*['\"]|Access-Control-Allow-Origin['\"]?\s*[,:]\s*['\"]\*['\"])"), "medium"),
]

JS_SQL = re.compile(r"\.(?:query|execute|raw|\$queryRawUnsafe|\$executeRawUnsafe)\s*\(\s*(?:`[^`]*\$\{|['\"][^'\"]*['\"]\s*\+)", re.I)
JS_SQL_KEYWORD = re.compile(r"(?i)\b(select|insert|update|delete)\b")
JS_EXEC = re.compile(r"(?<![\w.])(?:child_process\.|cp\.)?(exec|execSync)\s*\(")

SENSITIVE_FILES: list[tuple[str, re.Pattern]] = [
    ("FILE-ENV-COMMITTED", re.compile(r"^\.env(?:\.(?!example$|sample$|template$|dist$|defaults?$|test$|ci$)[\w.-]+)?$", re.I)),
    ("FILE-KEY-COMMITTED", re.compile(r"^(?:id_rsa|id_dsa|id_ecdsa|id_ed25519)$|\.(?:pem|key|p12|pfx|jks|keystore|ppk|asc)$", re.I)),
    ("FILE-CREDENTIALS", re.compile(r"^(?:credentials(?:\.json)?|service[-_]?account.*\.json|client_secret.*\.json|\.npmrc|\.pypirc|\.htpasswd|\.netrc|\.git-credentials|\.dockercfg|secrets\.ya?ml)$", re.I)),
    ("FILE-DATABASE", re.compile(r"\.(?:sqlite3?|db)$", re.I)),
]


def _strip_line_comment(line: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith(("//", "*", "/*")):
        return ""
    return line


def scan_javascript(f: SourceFile) -> list[Finding]:
    if f.content is None or f.minified or f.extension not in JS_EXTENSIONS:
        return []
    findings: list[Finding] = []
    content = f.content
    uses_child_process = "child_process" in content
    for lineno, raw in enumerate(content.splitlines(), start=1):
        line = _strip_line_comment(raw)
        if not line or len(line) > 2000:
            continue
        for rule_id, pattern, _sev in JS_RULES:
            if pattern.search(line):
                findings.append(Finding(rule_id, f.path, lineno, clip(raw), in_test=f.is_test))
                break
        if JS_SQL.search(line) and JS_SQL_KEYWORD.search(line):
            findings.append(Finding("JS-SQL-INJECTION", f.path, lineno, clip(raw), in_test=f.is_test))
        if uses_child_process and JS_EXEC.search(line):
            findings.append(Finding("JS-COMMAND-EXEC", f.path, lineno, clip(raw), in_test=f.is_test))
    return findings


def scan_dockerfile(f: SourceFile) -> list[Finding]:
    if f.content is None or f.language != "Docker":
        return []
    findings: list[Finding] = []
    has_user = False
    last_user_root = False
    for lineno, raw in enumerate(f.content.splitlines(), start=1):
        line = raw.strip()
        upper = line.upper()
        if upper.startswith("FROM "):
            image = line.split()[1] if len(line.split()) > 1 else ""
            if image.lower() != "scratch" and "$" not in image and (":" not in image.split("/")[-1] or image.endswith(":latest")) and "@sha256" not in image:
                findings.append(Finding("DOCKER-LATEST", f.path, lineno, clip(raw), in_test=f.is_test))
        elif upper.startswith("USER "):
            has_user = True
            last_user_root = line.split()[1].lower() in {"root", "0", "0:0"} if len(line.split()) > 1 else False
    if not has_user or last_user_root:
        findings.append(Finding("DOCKER-ROOT", f.path, None, None, in_test=f.is_test,
                                detail="Dosyada root olmayan bir USER tanımı yok." if not has_user else None))
    return findings


def scan_sensitive_file(f: SourceFile) -> list[Finding]:
    name = PurePosixPath(f.path).name
    for rule_id, pattern in SENSITIVE_FILES:
        if pattern.search(name):
            if rule_id == "FILE-CREDENTIALS" and name.lower() == ".npmrc" and f.content is not None and "_auth" not in f.content:
                return []  # yalnızca registry ayarı içeren .npmrc zararsızdır
            if rule_id == "FILE-KEY-COMMITTED" and f.content is not None and name.lower().endswith((".pem", ".asc")) and "PRIVATE KEY" not in f.content:
                return []  # açık anahtar / sertifika paylaşılabilir
            if rule_id == "FILE-ENV-COMMITTED" and f.content is not None and not env_has_real_values(f.content):
                return [Finding(rule_id, f.path, None, None, severity="medium", confidence="medium", in_test=f.is_test,
                                detail="Değerler örnek veya boş görünüyor; yine de gerçek anahtarlar yanlışlıkla bu dosyaya yazılıp depoya gidebilir.")]
            return [Finding(rule_id, f.path, None, None, detail=f"Dosya: {f.path}", in_test=f.is_test)]
    return []
