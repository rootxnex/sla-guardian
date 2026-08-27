from dataclasses import dataclass

from ..adapters.ai import RuleFallbackAnalyzer
from ..adapters.decisions import StandaloneDecisionAdapter
from ..repositories.complaints import MemoryComplaintRepository
from ..services.complaints import ComplaintService
from ..store import Store, store


@dataclass(frozen=True)
class ApplicationContainer:
    analyzer: RuleFallbackAnalyzer
    decisions: StandaloneDecisionAdapter
    store: Store
    repository: MemoryComplaintRepository
    complaints: ComplaintService


def build_container() -> ApplicationContainer:
    analyzer = RuleFallbackAnalyzer()
    decisions = StandaloneDecisionAdapter()
    store.analyzer = analyzer
    store.decisions = decisions
    repository = MemoryComplaintRepository(store)
    complaints = ComplaintService(repository, store)
    return ApplicationContainer(analyzer, decisions, store, repository, complaints)


container = build_container()
