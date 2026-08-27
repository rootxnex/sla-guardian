create extension if not exists pgcrypto;
create extension if not exists vector;

-- Runtime snapshot preserves the complete complaint domain lifecycle atomically.
-- It is used by the PostgreSQL persistence adapter while normalized tables remain
-- available for reporting and future query-specific repositories.
create table if not exists sla_guardian_runtime_state (
    state_key text primary key,
    payload jsonb not null,
    updated_at timestamptz not null default now()
);

do $$ begin create type complaint_category as enum ('PAYMENT','REFUND','DELIVERY','PRODUCT','TECHNICAL','ACCOUNT','OTHER'); exception when duplicate_object then null; end $$;
do $$ begin create type complaint_status as enum ('OPEN','ASSIGNED','IN_PROGRESS','RESOLVED','CLOSED','REOPENED'); exception when duplicate_object then null; end $$;
do $$ begin create type priority_level as enum ('LOW','MEDIUM','HIGH','CRITICAL'); exception when duplicate_object then null; end $$;
do $$ begin create type escalation_level as enum ('NORMAL','WATCH','L1','L2','L3'); exception when duplicate_object then null; end $$;
do $$ begin create type relationship_type as enum ('DUPLICATE','RELATED'); exception when duplicate_object then null; end $$;

create table if not exists departments (
    id uuid primary key default gen_random_uuid(),
    code text not null unique,
    name text not null,
    available boolean not null default true,
    capacity integer not null default 10 check (capacity > 0),
    backup_department_id uuid references departments(id),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists sla_policies (
    id uuid primary key default gen_random_uuid(),
    severity priority_level not null,
    category complaint_category,
    duration_minutes integer not null check (duration_minutes > 0),
    version integer not null default 1 check (version > 0),
    active boolean not null default true,
    created_at timestamptz not null default now(),
    unique nulls not distinct (severity, category, version)
);

create table if not exists complaints (
    id uuid primary key default gen_random_uuid(),
    complaint_number text not null unique,
    customer_id text not null,
    title text not null check (char_length(title) between 3 and 200),
    description text not null check (char_length(description) between 8 and 5000),
    location text,
    category complaint_category not null default 'OTHER',
    category_source text not null check (category_source in ('USER','AI','FALLBACK')),
    category_confidence numeric(5,4) not null default 0 check (category_confidence between 0 and 1),
    severity priority_level not null,
    customer_impact priority_level not null,
    priority_score numeric(5,2) not null check (priority_score between 0 and 100),
    priority priority_level not null,
    priority_reason jsonb not null default '[]',
    priority_rule_version text not null,
    assigned_department_id uuid references departments(id),
    status complaint_status not null default 'OPEN',
    sla_duration_minutes integer not null check (sla_duration_minutes > 0),
    sla_started_at timestamptz not null,
    sla_deadline timestamptz not null,
    sla_policy_version integer not null default 1,
    sla_cycle integer not null default 1 check (sla_cycle > 0),
    escalation_score numeric(5,2) not null default 0 check (escalation_score between 0 and 100),
    escalation_level escalation_level not null default 'NORMAL',
    escalation_reason jsonb not null default '[]',
    escalation_rule_version text not null,
    reopen_count integer not null default 0 check (reopen_count >= 0),
    version integer not null default 1 check (version > 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    check (sla_deadline = sla_started_at + make_interval(mins => sla_duration_minutes))
);

create table if not exists complaint_events (
    id uuid primary key default gen_random_uuid(),
    complaint_id uuid not null references complaints(id) on delete cascade,
    event_type text not null,
    payload jsonb not null default '{}',
    actor text not null default 'SYSTEM',
    created_at timestamptz not null default now()
);

create table if not exists complaint_sla_cycles (
    id uuid primary key default gen_random_uuid(),
    complaint_id uuid not null references complaints(id) on delete cascade,
    cycle integer not null check (cycle > 0),
    duration_minutes integer not null check (duration_minutes > 0),
    policy_version integer not null check (policy_version > 0),
    started_at timestamptz not null,
    deadline timestamptz not null,
    completed_at timestamptz,
    status text not null default 'ACTIVE' check (status in ('ACTIVE','COMPLETED')),
    unique (complaint_id, cycle),
    check (deadline = started_at + make_interval(mins => duration_minutes))
);

create table if not exists escalation_events (
    id uuid primary key default gen_random_uuid(),
    complaint_id uuid not null references complaints(id) on delete cascade,
    sla_cycle integer not null,
    level escalation_level not null,
    score numeric(5,2) not null check (score between 0 and 100),
    reason jsonb not null default '[]',
    created_at timestamptz not null default now(),
    unique (complaint_id, sla_cycle, level)
);

create table if not exists incidents (
    id uuid primary key default gen_random_uuid(),
    title text not null,
    category complaint_category not null,
    status text not null default 'POSSIBLE' check (status in ('POSSIBLE','EMERGING','CONFIRMED','RESOLVED')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists complaint_incidents (
    complaint_id uuid not null references complaints(id) on delete cascade,
    incident_id uuid not null references incidents(id) on delete cascade,
    similarity_score numeric(5,4) check (similarity_score between 0 and 1),
    created_at timestamptz not null default now(),
    primary key (complaint_id, incident_id)
);

create table if not exists complaint_relationships (
    id uuid primary key default gen_random_uuid(),
    complaint_id uuid not null references complaints(id) on delete cascade,
    related_complaint_id uuid not null references complaints(id) on delete cascade,
    relationship relationship_type not null,
    similarity_score numeric(5,4) check (similarity_score between 0 and 1),
    created_at timestamptz not null default now(),
    check (complaint_id <> related_complaint_id),
    unique (complaint_id, related_complaint_id, relationship)
);

create index if not exists complaints_unresolved_priority_idx on complaints (priority_score desc, created_at)
    where status not in ('RESOLVED','CLOSED');
create index if not exists complaints_unresolved_escalation_idx on complaints (escalation_score desc, created_at)
    where status not in ('RESOLVED','CLOSED');
create index if not exists complaints_sla_deadline_idx on complaints (sla_deadline)
    where status not in ('RESOLVED','CLOSED');
create index if not exists complaints_department_status_idx on complaints (assigned_department_id, status);
create index if not exists complaints_category_created_idx on complaints (category, created_at desc);
create index if not exists complaint_events_timeline_idx on complaint_events (complaint_id, created_at desc);
create index if not exists complaint_sla_cycles_timeline_idx on complaint_sla_cycles (complaint_id, cycle desc);
create index if not exists relationships_related_idx on complaint_relationships (related_complaint_id);

alter table departments enable row level security;
alter table complaints enable row level security;
alter table complaint_events enable row level security;
alter table complaint_sla_cycles enable row level security;
alter table escalation_events enable row level security;
alter table incidents enable row level security;
alter table complaint_incidents enable row level security;
alter table complaint_relationships enable row level security;

-- Access is intentionally denied until deployment-specific RLS policies are created.
-- The backend connects with a server-only credential. Never expose it to a browser.
