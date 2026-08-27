"""Intrinsic complaint importance. Time and SLA inputs are intentionally absent."""

from config import PRIORITY_RULE_VERSION, PRIORITY_THRESHOLDS, PRIORITY_WEIGHTS
from models import DecisionResult, PriorityInput


def calculate_priority(data: PriorityInput) -> DecisionResult:
    raw = vars(data)
    weighted = {name: raw[name] * weight for name, weight in PRIORITY_WEIGHTS.items()}
    score = round(sum(weighted.values()), 2)
    components = {name: round(value, 2) for name, value in weighted.items()}
    level = next(level for threshold, level in PRIORITY_THRESHOLDS if score >= threshold)
    ranked = sorted(raw.items(), key=lambda item: item[1] * PRIORITY_WEIGHTS[item[0]], reverse=True)
    reasons = tuple(f"{name.replace('_', ' ').title()}: {value:.0f}/100" for name, value in ranked[:3] if value > 0)
    if not reasons:
        reasons = ("No intrinsic importance signals were present",)
    return DecisionResult(score, level, reasons, PRIORITY_RULE_VERSION, components)
