"""Durable PostgreSQL snapshot adapter.

The operational tables remain the normalized source for reporting/migrations.
This runtime snapshot preserves the complete in-process domain graph atomically
while the service is migrated from the original memory store.
"""
from __future__ import annotations

from datetime import datetime

from .models import Complaint, ComplaintRelationship, Department, EscalationRecord, Incident, SLACycle


class PostgresStatePersistence:
    def __init__(self, database_url: str) -> None:
        try:
            import psycopg
        except ImportError as exc:  # clear deployment failure, never silently fall back
            raise RuntimeError("PostgreSQL mode requires psycopg; install backend/requirements.txt") from exc
        self.psycopg, self.database_url = psycopg, database_url
        with self.psycopg.connect(self.database_url) as connection, connection.cursor() as cursor:
            cursor.execute("""create table if not exists sla_guardian_runtime_state (
                state_key text primary key, payload jsonb not null, updated_at timestamptz not null default now())""")

    def load(self, store) -> bool:
        with self.psycopg.connect(self.database_url) as connection, connection.cursor() as cursor:
            cursor.execute("select payload from sla_guardian_runtime_state where state_key = 'primary'")
            row = cursor.fetchone()
        if not row:
            return False
        data = row[0]
        store.departments = {key: Department.model_validate(value) for key, value in data["departments"].items()}
        store.complaints = {key: Complaint.model_validate(value) for key, value in data["complaints"].items()}
        store.relationships = [ComplaintRelationship.model_validate(value) for value in data["relationships"]]
        store.incidents = {key: Incident.model_validate(value) for key, value in data["incidents"].items()}
        store.sla_cycles = {key: [SLACycle.model_validate(value) for value in values] for key, values in data["sla_cycles"].items()}
        store.escalation_records = {(item["complaint_id"], item["sla_cycle"], item["level"]): EscalationRecord.model_validate(item)
            for item in data["escalation_records"]}
        store.next_id = int(data.get("next_id", 1040))
        return True

    def save(self, store) -> None:
        payload = {
            "departments": {key: value.model_dump(mode="json") for key, value in store.departments.items()},
            "complaints": {key: value.model_dump(mode="json") for key, value in store.complaints.items()},
            "relationships": [value.model_dump(mode="json") for value in store.relationships],
            "incidents": {key: value.model_dump(mode="json") for key, value in store.incidents.items()},
            "sla_cycles": {key: [value.model_dump(mode="json") for value in values] for key, values in store.sla_cycles.items()},
            "escalation_records": [value.model_dump(mode="json") for value in store.escalation_records.values()],
            "next_id": store.next_id,
        }
        with self.psycopg.connect(self.database_url) as connection, connection.cursor() as cursor:
            cursor.execute("""insert into sla_guardian_runtime_state (state_key, payload, updated_at)
                values ('primary', %s::jsonb, now()) on conflict (state_key)
                do update set payload = excluded.payload, updated_at = excluded.updated_at""", (self.psycopg.types.json.Jsonb(payload),))
