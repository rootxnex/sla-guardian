from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .models import Category, Level

VALUE = {Level.LOW: .25, Level.MEDIUM: .50, Level.HIGH: .75, Level.CRITICAL: 1.0}
IMPACT = {Level.LOW: .25, Level.MEDIUM: .60, Level.HIGH: 1.0, Level.CRITICAL: 1.0}


def priority(severity: Level, impact: Level, urgency: Level) -> tuple[int, Level, list[str]]:
    score = round(100 * (.50 * VALUE[severity] + .35 * IMPACT[impact] + .15 * VALUE[urgency]))
    level = Level.CRITICAL if score >= 80 else Level.HIGH if score >= 60 else Level.MEDIUM if score >= 40 else Level.LOW
    reasons = [f"{severity.value.title()} severity", f"{impact.value.title()} customer impact", f"{urgency.value.title()} urgency signal"]
    return score, level, reasons


def sla_state(start: datetime, duration_minutes: int, now: datetime) -> dict:
    deadline = start + timedelta(minutes=duration_minutes)
    elapsed = max(0.0, (now - start).total_seconds() / 60)
    consumed = 100 * elapsed / duration_minutes
    return {
        "deadline": deadline,
        "consumed_percent": round(consumed, 1),
        "remaining_minutes": round((deadline - now).total_seconds() / 60),
        "time_pressure": 100 * min(1, (consumed / 100) ** 2),
    }


def escalation(priority_score: int, consumed_percent: float, reopened: bool, department_available: bool, queue_stress: float, breached_minutes: float = 0) -> tuple[float, str, list[str]]:
    pressure = 100 * min(1, (max(0, consumed_percent) / 100) ** 2)
    score = min(100, max(0, .82 * pressure + .08 * priority_score + 4 * reopened + 4 * (not department_available) + .02 * queue_stress))
    level = "ESCALATE L2" if score >= 90 else "ESCALATE L1" if score >= 75 else "WATCH" if score >= 60 else "NORMAL"
    if consumed_percent >= 100:
        level, score = "ESCALATE L2", max(score, 90)
    if breached_minutes >= 30:
        level, score = "L3 MANAGEMENT", 100
    reasons = [f"{consumed_percent:.0f}% of SLA consumed"]
    reasons.append("Assigned department available" if department_available else "Assigned department unavailable")
    if reopened:
        reasons.append("Complaint was reopened")
    if queue_stress >= 80:
        reasons.append("Department queue is under high load")
    return round(score, 1), level, reasons


KEYWORDS = {
    Category.PAYMENT: ("payment", "deducted", "charged", "transaction", "debit"),
    Category.REFUND: ("refund", "reimburse", "money back"),
    Category.DELIVERY: ("delivery", "delivered", "shipping", "courier", "parcel"),
    Category.PRODUCT: ("product", "damaged", "broken", "defective"),
    Category.TECHNICAL: ("error", "bug", "crash", "website", "app", "login code"),
    Category.ACCOUNT: ("account", "password", "locked", "sign in", "profile"),
}


def classify(text: str) -> tuple[Category, float, Level]:
    lowered = text.lower()
    scores = {category: sum(keyword in lowered for keyword in words) for category, words in KEYWORDS.items()}
    category, hits = max(scores.items(), key=lambda pair: pair[1])
    if hits == 0:
        return Category.OTHER, .35, Level.MEDIUM
    urgent = any(word in lowered for word in ("fraud", "unauthorized", "emergency", "stolen", "urgent"))
    high = urgent or any(word in lowered for word in ("deducted", "charged", "locked", "failed"))
    return category, min(.95, .70 + .08 * hits), Level.CRITICAL if urgent else Level.HIGH if high else Level.MEDIUM


def utcnow() -> datetime:
    return datetime.now(timezone.utc)

