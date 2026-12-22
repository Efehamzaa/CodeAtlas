from dataclasses import dataclass, field

from .rules import RULES

MAX_SNIPPET = 160


@dataclass
class Finding:
    rule_id: str
    file_path: str
    line: int | None = None
    snippet: str | None = None
    detail: str | None = None  # kurala özel ek açıklama (ör. değişken adı, paket sürümü)
    severity: str | None = None  # kuralın varsayılanını ezmek için
    confidence: str = "high"  # high | medium | low
    in_test: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def rule(self):
        return RULES[self.rule_id]

    @property
    def effective_severity(self) -> str:
        return self.severity or self.rule.severity

    def to_dict(self, index: int) -> dict:
        r = self.rule
        description = r.description if not self.detail else f"{r.description} {self.detail}"
        recommendation = self.extra.get("recommendation") or r.recommendation
        return {
            "id": f"F{index:04d}",
            "rule_id": r.id,
            "title": self.extra.get("title") or r.title,
            "category": r.category,
            "severity": self.effective_severity,
            "confidence": self.confidence,
            "file_path": self.file_path,
            "line": self.line,
            "snippet": self.snippet,
            "description": description,
            "beginner_explanation": r.beginner,
            "recommendation": recommendation,
            "cwe": r.cwe,
            "references": list(self.extra.get("references") or r.references),
            "in_test": self.in_test,
            "package": self.extra.get("package"),
        }


def clip(line: str) -> str:
    line = line.strip()
    return line if len(line) <= MAX_SNIPPET else line[: MAX_SNIPPET - 1] + "…"


def mask(value: str) -> str:
    """Raporda gizli değerin kendisini asla göstermemek için maskeler."""
    if len(value) <= 8:
        return "•" * len(value)
    return value[:4] + "•" * min(len(value) - 6, 24) + value[-2:]
