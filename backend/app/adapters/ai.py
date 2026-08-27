from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..engine import classify
from ..models import Category, Level


@dataclass(frozen=True)
class AnalysisResult:
    category: Category
    confidence: float
    urgency: Level
    source: str


class ComplaintAnalyzer(Protocol):
    def analyze(self, description: str) -> AnalysisResult: ...


class RuleFallbackAnalyzer:
    def analyze(self, description: str) -> AnalysisResult:
        category, confidence, urgency = classify(description)
        return AnalysisResult(category, confidence, urgency, "FALLBACK")

