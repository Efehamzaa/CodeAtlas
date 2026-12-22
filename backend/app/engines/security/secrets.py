"""Satır bazlı gizli bilgi (API anahtarı, token, özel anahtar) taraması. Her metin dosyasına uygulanır."""

import math
import re

from app.services.scanner import LOCK_FILES, SourceFile

from .findings import Finding, clip, mask

# (kural, desen, gizli değerin bulunduğu grup)
SECRET_PATTERNS: list[tuple[str, re.Pattern, int]] = [
    ("SECRET-AWS-ACCESS-KEY", re.compile(r"\b((?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{16})\b"), 1),
    ("SECRET-AWS-SECRET-KEY", re.compile(r"(?i)aws.{0,20}?(?:secret|private).{0,20}?['\"]([A-Za-z0-9/+=]{40})['\"]"), 1),
    ("SECRET-GITHUB-TOKEN", re.compile(r"\b((?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})\b"), 1),
    ("SECRET-GITLAB-TOKEN", re.compile(r"\b(glpat-[A-Za-z0-9_\-]{20,})\b"), 1),
    ("SECRET-ANTHROPIC-KEY", re.compile(r"\b(sk-ant-[A-Za-z0-9_\-]{32,})\b"), 1),
    ("SECRET-OPENAI-KEY", re.compile(r"\b(sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}T3BlbkFJ[A-Za-z0-9_\-]{20,}|sk-(?:proj|svcacct|admin)-[A-Za-z0-9_\-]{40,})\b"), 1),
    ("SECRET-GOOGLE-API-KEY", re.compile(r"\b(AIza[0-9A-Za-z_\-]{35})\b"), 1),
    ("SECRET-SLACK-TOKEN", re.compile(r"\b(xox[baprs]-[0-9A-Za-z\-]{10,})\b"), 1),
    ("SECRET-SLACK-WEBHOOK", re.compile(r"(https://hooks\.slack\.com/services/T[A-Za-z0-9_]+/B[A-Za-z0-9_]+/[A-Za-z0-9_]+)"), 1),
    ("SECRET-STRIPE-KEY", re.compile(r"\b((?:sk|rk)_live_[0-9a-zA-Z]{24,})\b"), 1),
    ("SECRET-SENDGRID-KEY", re.compile(r"\b(SG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43})\b"), 1),
    ("SECRET-TWILIO-KEY", re.compile(r"\b(SK[0-9a-fA-F]{32})\b"), 1),
    ("SECRET-NPM-TOKEN", re.compile(r"\b(npm_[A-Za-z0-9]{36})\b"), 1),
    ("SECRET-HUGGINGFACE-TOKEN", re.compile(r"\b(hf_[A-Za-z0-9]{34,})\b"), 1),
    ("SECRET-DISCORD-TOKEN", re.compile(r"\b([MN][A-Za-z\d]{23,25}\.[\w-]{6}\.[\w-]{27,38})\b"), 1),
    ("SECRET-PRIVATE-KEY", re.compile(r"(-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----)"), 1),
    ("SECRET-DB-URL", re.compile(r"\b((?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|rediss|amqp|mssql)(?:\+\w+)?://[^:\s/'\"@]+:([^@\s'\"/]{3,})@[^\s'\"]+)"), 2),
    ("SECRET-JWT", re.compile(r"\b(eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})\b"), 1),
]

# Adı gizli bilgi çağrıştıran değişkene sabit metin atanması (her dilde)
GENERIC_ASSIGNMENT = re.compile(
    r"""(?ix)
    (?P<key>[\w.\-]*(?:password|passwd|pwd|secret|api[_\-]?key|apikey|access[_\-]?key|auth[_\-]?key|
        private[_\-]?key|client[_\-]?secret|token|credentials?)[\w.\-]*)
    ['"]?\s*(?::=|=>|=|:)\s*
    (?P<q>['"])(?P<value>[^'"\s]{6,200})(?P=q)
    """
)

PLACEHOLDER_HINTS = (
    "your", "example", "changeme", "change_me", "change-me", "changethis", "change_this", "invalid", "wrong", "incorrect", "random", "placeholder", "dummy", "sample", "xxxx",
    "****", "<", ">", "${", "{{", "%(", "todo", "replace", "insert", "fake", "test", "mock", "redacted",
    "secret_here", "key_here", "here", "none", "null", "undefined", "process.env", "os.environ",
    "getenv", "env(", "config.", "settings.", "1234", "abcd", "password", "secret", "localhost",
)

SKIP_EXTENSIONS = {".md", ".mdx", ".rst", ".svg", ".lock", ".map", ".csv", ".tsv", ".ipynb"}


def _entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = {c: value.count(c) for c in set(value)}
    return -sum((n / len(value)) * math.log2(n / len(value)) for n in counts.values())


def _is_placeholder(value: str) -> bool:
    low = value.lower()
    if any(h in low for h in PLACEHOLDER_HINTS):
        return True
    if len(set(value)) <= 3:  # "aaaaaa", "000000"
        return True
    return False


def env_has_real_values(content: str) -> bool:
    """.env içinde gizli bilgi adlı bir anahtara gerçek görünen bir değer atanmış mı?"""
    for line in content.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip("'\"")
        if re.search(r"(?i)(pass|secret|key|token|credential|auth|dsn|database_url)", key) and len(value) >= 6 and not _is_placeholder(value):
            return True
    return False


def scan_secrets(f: SourceFile) -> list[Finding]:
    if f.content is None or f.minified or f.name.lower() in LOCK_FILES:
        return []
    findings: list[Finding] = []
    is_doc = f.extension in SKIP_EXTENSIONS
    is_example = any(k in f.name.lower() for k in (".example", ".sample", ".template", ".dist"))

    for lineno, line in enumerate(f.content.splitlines(), start=1):
        if len(line) > 2000:
            continue
        matched_on_line = False
        for rule_id, pattern, group in SECRET_PATTERNS:
            for m in pattern.finditer(line):
                value = m.group(group)
                if rule_id == "SECRET-DB-URL" and _is_placeholder(value):
                    continue
                if is_doc and rule_id in {"SECRET-JWT", "SECRET-DB-URL"}:
                    continue
                masked_line = line.replace(value, mask(value)) if rule_id != "SECRET-PRIVATE-KEY" else line
                findings.append(Finding(
                    rule_id, f.path, lineno, clip(masked_line),
                    confidence="medium" if (is_doc or is_example) else "high",
                    in_test=f.is_test,
                ))
                matched_on_line = True
                break
            if matched_on_line:
                break

        if matched_on_line or is_doc or is_example:
            continue
        m = GENERIC_ASSIGNMENT.search(line)
        if m:
            value = m.group("value")
            key = m.group("key").lower()
            # "token_url", "password_field" gibi gizli olmayan adları ve düşük rastgelelikteki değerleri ele
            if any(key.endswith(s) for s in ("_url", "_uri", "_endpoint", "_field", "_label", "_name", "_type", "_header", "_path", "_length", "_len")):
                continue
            if _is_placeholder(value) or _entropy(value) < 3.0:
                continue
            masked_line = line.replace(value, mask(value))
            findings.append(Finding(
                "SECRET-GENERIC", f.path, lineno, clip(masked_line),
                detail=f"Anahtar: '{m.group('key')}'.",
                confidence="medium", in_test=f.is_test,
            ))
    return findings
