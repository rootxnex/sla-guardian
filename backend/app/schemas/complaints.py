from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from ..models import Category, Level, Status

CleanText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ComplaintCreateRequest(BaseModel):
    customer_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)] | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=5000)]
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=250)] | None = None
    category: Category | None = None
    severity: Level
    customer_impact: Level
    sla_duration_minutes: int | None = Field(default=None, ge=1, le=43200)


class ComplaintUpdateRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)] | None = None
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=250)] | None = None
    category: Category | None = None
    status: Status | None = None
    department_id: str | None = Field(default=None, min_length=1, max_length=80)
    sla_duration_minutes: int | None = Field(default=None, ge=1, le=43200)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    expected_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def contains_update(self):
        values = self.model_dump(exclude_none=True)
        if not (set(values) - {"reason", "expected_version"}):
            raise ValueError("At least one mutable complaint field is required")
        return self


class ComplaintFilters(BaseModel):
    status: Status | None = None
    category: Category | None = None
    department_id: str | None = None
    priority_level: Level | None = None
    escalation_level: str | None = None
    search: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class SimulationRequestV1(BaseModel):
    complaint_id: str = Field(min_length=1, max_length=80)
    wait_minutes: int = Field(default=0, ge=0, le=10080)
    department_available: bool | None = None
    new_sla_duration_minutes: int | None = Field(default=None, ge=1, le=43200)
    mark_reopened: bool = False
    queue_load_percent: float | None = Field(default=None, ge=0, le=100)


class LoginRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    password: Annotated[str, StringConstraints(min_length=8, max_length=256)]


class RelationshipCreateRequest(BaseModel):
    related_complaint_id: str = Field(min_length=1, max_length=80)
    relationship_type: str = Field(pattern="^(DUPLICATE|RELATED)$")
    similarity_score: float | None = Field(default=None, ge=0, le=1)
