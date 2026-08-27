from __future__ import annotations

from difflib import SequenceMatcher
import re

SYNONYMS = {
    "debited": "deducted", "debit": "deducted", "charged": "deducted", "amount": "money",
    "checkout": "order", "purchase": "order", "shipment": "delivery", "parcel": "delivery",
    "signin": "login", "logged": "login", "crashes": "crash", "reimbursement": "refund",
}
STOP = {"the", "a", "an", "my", "i", "was", "is", "but", "and", "to", "did", "not", "has", "have"}


def normalize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.casefold())
    return [SYNONYMS.get(token, token) for token in tokens if token not in STOP]


def semantic_similarity(left: str, right: str) -> float:
    left_tokens, right_tokens = normalize(left), normalize(right)
    a, b = set(left_tokens), set(right_tokens)
    jaccard = len(a & b) / max(1, len(a | b))
    sequence = SequenceMatcher(None, " ".join(left_tokens), " ".join(right_tokens)).ratio()
    return round(min(1.0, 0.7 * jaccard + 0.3 * sequence), 4)


def duplicate_score(similarity: float, same_customer: bool, same_category: bool, temporal_proximity: float = 100) -> float:
    return round(0.70 * similarity * 100 + 15 * same_customer + 10 * same_category + 0.05 * temporal_proximity, 2)
