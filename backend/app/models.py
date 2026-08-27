from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Level(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Category(str, Enum):
    PAYMENT = "PAYMENT"
    REFUND = "REFUND"
    DELIVERY = "DELIVERY"
    PRODUCT = "PRODUCT"
    TECHNICAL = "TECHNICAL"
    ACCOUNT = "ACCOUNT"
    OTHER = "OTHER"


class Status(str, Enum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


class ComplaintCreate(BaseModel):
    customer_id: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=8, max_length=5000)
    category: Category | None = None
    severity: Level
    customer_impact: Level


class StatusUpdate(BaseModel):
    status: Status


class ReopenRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class SimulationRequest(BaseModel):
    wait_minutes: int = Field(default=0, ge=0, le=10080)
    department_available: bool | None = None
    new_sla_duration_minutes: int | None = Field(default=None, ge=1, le=43200)
    mark_reopened: bool = False
    queue_load_percent: float | None = Field(default=None, ge=0, le=100)


class AvailabilityUpdate(BaseModel):
    available: bool


class Department(BaseModel):
    department_id: str
    name: str
    available: bool = True
    capacity: int = 10
    active_cases: int = 0
    backup_department_id: str | None = None


class Event(BaseModel):
    event_type: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime


class Complaint(BaseModel):
    complaint_id: str
    customer_id: str
    title: str = "Complaint"
    description: str
    location: str | None = None
    category: Category
    category_source: Literal["USER", "FALLBACK"]
    category_confidence: float
    severity: Level
    customer_impact: Level
    urgency_tier: Level
    priority_score: int
    priority_level: Level
    priority_reasons: list[str]
    department_id: str
    routing_reason: str
    sla_duration_minutes: int
    sla_started_at: datetime
    sla_deadline: datetime
    sla_policy_version: int = 1
    escalation_score: float
    escalation_level: str
    escalation_reasons: list[str]
    status: Status = Status.ASSIGNED
    reopen_count: int = 0
    sla_cycle: int = 1
    stored_escalation_level: int = 0
    duplicate_of: str | None = None
    incident_id: str | None = None
    incident_magnitude: float = 0
    reassignment_count: int = 0
    created_at: datetime
    updated_at: datetime
    version: int = 1
    events: list[Event] = Field(default_factory=list)


class SLACycle(BaseModel):
    cycle: int
    started_at: datetime
    deadline: datetime
    duration_minutes: int
    policy_version: int
    status: Literal["ACTIVE", "COMPLETED"] = "ACTIVE"
    completed_at: datetime | None = None


class EscalationRecord(BaseModel):
    complaint_id: str
    sla_cycle: int
    level: str
    score: float
    reasons: list[str]
    created_at: datetime


class ComplaintRelationship(BaseModel):
    complaint_id: str
    related_complaint_id: str
    relationship_type: Literal["DUPLICATE", "RELATED"]
    similarity_score: float
    created_at: datetime


class Incident(BaseModel):
    incident_id: str
    title: str
    category: Category
    status: Literal["POSSIBLE", "EMERGING", "CONFIRMED", "RESOLVED"] = "POSSIBLE"
    complaint_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
