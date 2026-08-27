from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Protocol

from ..engine import classify
from ..models import Category, Level


@dataclass(frozen=True)
class AnalysisResult:
    category: Category
    confidence: float
    urgency: Level
    source: str


@dataclass(frozen=True)
class EnrichmentResult:
    """Local, deterministic text enrichment; it never calls an external API."""

    category: Category
    confidence: float
    urgency: Level
    language: str
    references: tuple[str, ...]
    matched_keywords: tuple[str, ...]
    summary: str
    model: str = "local-rule-nlp-1.0"


class ComplaintAnalyzer(Protocol):
    def analyze(self, description: str) -> AnalysisResult: ...
    def enrich(self, description: str) -> EnrichmentResult: ...


class RuleFallbackAnalyzer:
    _KEYWORDS = {
        Category.PAYMENT: ("payment", "deducted", "charged", "upi", "card", "transaction"),
        Category.REFUND: ("refund", "reimbursement", "return"),
        Category.DELIVERY: ("delivery", "parcel", "shipment", "courier"),
        Category.TECHNICAL: ("crash", "error", "bug", "app", "website"),
        Category.ACCOUNT: ("account", "login", "password", "locked", "sign in"),
        Category.PRODUCT: ("product", "damaged", "defect", "quality"),
        Category.OTHER: (),
    }

    def analyze(self, description: str) -> AnalysisResult:
        category, confidence, urgency = classify(description)
        return AnalysisResult(category, confidence, urgency, "FALLBACK")

    def enrich(self, description: str) -> EnrichmentResult:
        analysis = self.analyze(description)
        normalized = description.casefold()
        matched = tuple(word for word in self._KEYWORDS[analysis.category] if word in normalized)
        # Identifiers require a separator or a numeric suffix; ordinary phrases such
        # as "UPI transaction" must never be presented as an extracted reference.
        references = tuple(dict.fromkeys(re.findall(
            r"\b(?:(?:cmp|ord|order|txn|tx|ref)[_:#-]?[0-9]{3,}|upi[_:#-]?[a-z0-9]{6,})\b",
            description, re.I)))[:10]
        language = "en" if re.search(r"[a-zA-Z]", description) else "und"
        compact = " ".join(description.split())
        summary = compact[:217].rstrip() + ("…" if len(compact) > 217 else "")
        return EnrichmentResult(analysis.category, max(0.0, min(1.0, analysis.confidence)), analysis.urgency,
            language, references, matched, summary)
