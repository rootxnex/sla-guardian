from app.adapters.ai import RuleFallbackAnalyzer
from app.api.dependencies import complaint_service


def test_local_nlp_enrichment_is_deterministic_and_has_no_external_model():
    analyzer = RuleFallbackAnalyzer()
    text = "UPI transaction TXN-98765 was deducted and the order failed."
    first, second = analyzer.enrich(text), analyzer.enrich(text)
    assert first == second
    assert first.category == "PAYMENT"
    assert "TXN-98765" in first.references
    assert first.model == "local-rule-nlp-1.0"


def test_enrichment_remains_advisory_to_the_decision_engine():
    complaint_id = next(iter(complaint_service.store.complaints))
    result = complaint_service.enrichment(complaint_id)
    assert result["advisory_only"] is True
    assert "separately" in result["decision_engine_note"]
