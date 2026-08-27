from __future__ import annotations

from typing import Protocol

from ..models import Complaint, Department
from ..schemas.complaints import ComplaintFilters
from ..store import Store


class ComplaintRepository(Protocol):
    def get(self, complaint_id: str) -> Complaint | None: ...
    def list(self, filters: ComplaintFilters) -> tuple[list[Complaint], int]: ...
    def departments(self) -> list[Department]: ...
    def department(self, department_id: str) -> Department | None: ...


class MemoryComplaintRepository:
    """Zero-secret demo adapter. PostgreSQL implements the same boundary."""

    def __init__(self, store: Store) -> None:
        self.store = store

    def get(self, complaint_id: str) -> Complaint | None:
        return self.store.get(complaint_id)

    def list(self, filters: ComplaintFilters) -> tuple[list[Complaint], int]:
        items = [self.store.get(cid) for cid in self.store.complaints]
        items = [item for item in items if item]
        if filters.status:
            items = [item for item in items if item.status == filters.status]
        if filters.category:
            items = [item for item in items if item.category == filters.category]
        if filters.department_id:
            items = [item for item in items if item.department_id == filters.department_id]
        if filters.priority_level:
            items = [item for item in items if item.priority_level == filters.priority_level]
        if filters.escalation_level:
            items = [item for item in items if item.escalation_level == filters.escalation_level]
        if filters.search:
            needle = filters.search.casefold()
            items = [item for item in items if needle in item.description.casefold() or needle in item.customer_id.casefold()]
        total = len(items)
        return items[filters.offset:filters.offset + filters.limit], total

    def departments(self) -> list[Department]:
        return list(self.store.departments.values())

    def department(self, department_id: str) -> Department | None:
        return self.store.departments.get(department_id)

