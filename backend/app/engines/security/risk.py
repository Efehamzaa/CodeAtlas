"""Bulgulardan 0-100 arası, açıklanabilir bir risk skoru üretir.

Skor yapay zekâdan bağımsızdır: aynı depo her zaman aynı skoru alır ve skorun hangi
bulgulardan geldiği tek tek gösterilir.

Yöntem
1. Her bulgunun ağırlığı = ciddiyet puanı x güven çarpanı x bağlam çarpanı (test/dev kodu daha az sayılır).
2. Aynı kural tekrar ettikçe katkısı azalır (k. tekrar 0.6^k ile çarpılır); 50 aynı uyarı skoru tek başına şişirmez.
3. Ham toplam, doygunluk eğrisiyle 0-100'e eşlenir: skor = 100 x (1 - e^(-ham/45)).
4. Doğrulanmış kritik bir bulgu varsa skor en az 50, yüksek bir bulgu varsa en az 25 olur.
"""

import math
from collections import defaultdict

from .findings import Finding
from .rules import CATEGORY_LABELS, SEVERITIES

SEVERITY_POINTS = {"critical": 30.0, "high": 14.0, "medium": 5.0, "low": 1.5, "info": 0.0}
CONFIDENCE_FACTOR = {"high": 1.0, "medium": 0.7, "low": 0.35}
TEST_FACTOR = 0.3
REPEAT_DECAY = 0.6
SATURATION = 45.0

LEVELS = [
    (70, "critical", "Kritik", "Acil müdahale gerektiren, kolayca istismar edilebilecek sorunlar var."),
    (45, "high", "Yüksek", "Yayına almadan önce düzeltilmesi gereken ciddi sorunlar var."),
    (20, "medium", "Orta", "Önemli ama acil olmayan iyileştirmeler gerekiyor."),
    (0, "low", "Düşük", "Belirgin bir güvenlik sorunu bulunmadı."),
]

METHODOLOGY = [
    "Her bulgu ciddiyetine göre puan alır: kritik 30, yüksek 14, orta 5, düşük 1,5.",
    "Puan, tespitin güvenilirliğiyle çarpılır (yüksek ×1, orta ×0,7, düşük ×0,35).",
    "Test dosyalarındaki ve yalnızca geliştirmede kullanılan bağımlılıklardaki bulgular ×0,3 ile sayılır.",
    "Aynı türden bulgular tekrarlandıkça her biri bir öncekinin %60'ı kadar puan ekler.",
    "Toplam puan 0-100 aralığına doygunluk eğrisiyle yerleştirilir; doğrulanmış kritik bir bulgu skoru en az 50'ye çeker.",
]


def finding_weight(f: Finding) -> float:
    w = SEVERITY_POINTS[f.effective_severity] * CONFIDENCE_FACTOR.get(f.confidence, 0.7)
    return w * TEST_FACTOR if f.in_test else w


def compute_risk(findings: list[Finding]) -> tuple[dict, list[float]]:
    """Döner: (risk özeti, her bulgunun skora katkısı — findings ile aynı sırada)."""
    contributions = [0.0] * len(findings)
    by_rule: dict[str, list[int]] = defaultdict(list)
    for i, f in enumerate(findings):
        by_rule[f.rule_id].append(i)

    for indices in by_rule.values():
        ranked = sorted(indices, key=lambda i: finding_weight(findings[i]), reverse=True)
        for k, i in enumerate(ranked):
            contributions[i] = finding_weight(findings[i]) * (REPEAT_DECAY ** k)

    raw = sum(contributions)
    score = round(100 * (1 - math.exp(-raw / SATURATION)))

    floor_reason = None
    confirmed = [f for f in findings if f.confidence == "high" and not f.in_test]
    if any(f.effective_severity == "critical" for f in confirmed) and score < 50:
        score, floor_reason = 50, "Doğrulanmış kritik bir bulgu olduğu için skor en az 50 olarak belirlendi."
    elif any(f.effective_severity == "high" for f in confirmed) and score < 25:
        score, floor_reason = 25, "Doğrulanmış yüksek seviyeli bir bulgu olduğu için skor en az 25 olarak belirlendi."
    score = max(0, min(100, score))

    level = next(lv for lv in LEVELS if score >= lv[0])

    counts = {s: 0 for s in SEVERITIES}
    for f in findings:
        counts[f.effective_severity] += 1

    cat_raw: dict[str, float] = defaultdict(float)
    cat_count: dict[str, int] = defaultdict(int)
    for f, c in zip(findings, contributions):
        cat_raw[f.rule.category] += c
        cat_count[f.rule.category] += 1
    breakdown = []
    for cat, label in CATEGORY_LABELS.items():
        share = (cat_raw[cat] / raw) if raw else 0.0
        breakdown.append({
            "category": cat,
            "label": label,
            "count": cat_count[cat],
            "points": round(score * share, 1),
            "share": round(share, 3),
        })

    risk = {
        "score": score,
        "level": level[1],
        "label": level[2],
        "headline": level[3],
        "raw_points": round(raw, 1),
        "counts": counts,
        "breakdown": breakdown,
        "floor_reason": floor_reason,
        "methodology": METHODOLOGY,
    }
    return risk, contributions


def risk_summary_text(risk: dict, findings_dicts: list[dict]) -> str:
    c = risk["counts"]
    total = sum(c.values())
    if total == 0:
        return "Tarama kurallarımız bu depoda bir güvenlik sorunu bulmadı. Bu, deponun tamamen güvenli olduğu anlamına gelmez; yalnızca bilinen kalıpların görülmediğini gösterir."
    parts = []
    for sev, word in (("critical", "kritik"), ("high", "yüksek"), ("medium", "orta"), ("low", "düşük")):
        if c[sev]:
            parts.append(f"{c[sev]} {word}")
    top = max(risk["breakdown"], key=lambda b: b["points"])
    text = f"Toplam {total} bulgu var ({', '.join(parts)}). Skora en çok katkıyı '{top['label'].lower()}' kategorisi yapıyor."
    first = next((f for f in findings_dicts if f["severity"] in ("critical", "high") and not f["in_test"]), None)
    if first:
        loc = f"{first['file_path']}" + (f":{first['line']}" if first.get("line") else "")
        text += f" İlk bakmanız gereken yer: {first['title']} ({loc})."
    return text
