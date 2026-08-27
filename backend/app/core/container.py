from dataclasses import dataclass

from ..adapters.ai import RuleFallbackAnalyzer
from ..adapters.decisions import StandaloneDecisionAdapter
from ..repositories.complaints import MemoryComplaintRepository
from ..persistence import PostgresStatePersistence
from ..services.complaints import ComplaintService
from ..store import Store, store
from .config import settings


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
    runtime_store = store
    if settings.persistence_backend == "postgres":
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is required when PERSISTENCE_BACKEND=postgres")
        runtime_store = Store(analyzer, decisions, seed_data=False)
        persistence = PostgresStatePersistence(settings.database_url)
        if not persistence.load(runtime_store):
            runtime_store.seed()
            persistence.save(runtime_store)
        runtime_store.set_persistence(persistence.save)
    runtime_store.analyzer = analyzer
    runtime_store.decisions = decisions
    repository = MemoryComplaintRepository(runtime_store)
    complaints = ComplaintService(repository, runtime_store)
    return ApplicationContainer(analyzer, decisions, runtime_store, repository, complaints)


container = build_container()
