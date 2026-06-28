# ADR 0002: Persistence and Tenant Isolation

- Status: Accepted
- Date: 2026-06-27
- Context: Milestone 3 (Database and Persistence Layer), Tasks 5.1–5.6
- Related requirements: 2.1, 2.4, 2.5 (tenant isolation), 5.2, 7.2, 10.4, 11.1,
  14.1, 14.2, 16.1, 16.3 (schema, history, deletion, data protection)

## Context

The platform is multi-tenant: every tenant's audit data must be strictly
isolated, audit history must be retrievable newest-first, and deleting an audit
must render it and its associated records unretrievable. Milestone 2 (ADR 0001)
deliberately deferred *resource-level* tenant isolation to the persistence
layer, reserving the seam (`AuthContext.tenant_id` and the `resource` parameter
on `authorize`). This ADR records how the persistence layer realizes that
isolation and the related data-lifecycle guarantees.

## Decisions

### 1. SQLAlchemy 2.x typed ORM is the system of record; Pydantic models are the DTOs

ORM models (`backend/app/models/orm.py`) implement the design's ER diagram with
typed `Mapped[...]` columns and own all persistence concerns. Separate Pydantic
models (`backend/app/models/schemas.py`) own validation/serialization at the
service and API boundaries. Provider-neutral classifications (Severity,
Provider, ComplianceFramework, CostIndicator) are **reused** from
`shared.schemas` rather than redefined, and are persisted as their string value
via a non-native `Enum` (a `VARCHAR` + `CHECK` constraint) for portability and
additive evolution.

Rationale: keeping persistence and validation models distinct prevents ORM
concerns leaking into the API contract and vice versa; reusing the shared enums
preserves a single source of truth across packages.

### 2. Migrations are driven from `Base.metadata`, with RLS applied as explicit SQL

The Alembic baseline migration creates tables and indexes from
`Base.metadata` (so the schema can never drift from the ORM models) and then
applies the Row-Level Security policies — which SQLAlchemy does not model — as
explicit SQL.

Rationale: a single source of truth for table/index DDL eliminates ORM/schema
drift, while RLS remains visible and reviewable as first-class migration SQL.

### 3. Tenant isolation is enforced in two layers (defense in depth)

- **Application layer (primary):** every repository is constructed with the
  caller's `tenant_id` (from `AuthContext`) and filters *every* read and write
  by it. There is no repository method that lacks a tenant to filter by, so a
  query cannot accidentally omit tenant scope. Cross-tenant fetches return
  nothing (the API maps this to `404` to avoid existence leakage).
- **Database layer (backstop):** PostgreSQL Row-Level Security policies on every
  tenant-scoped table restrict rows to the active tenant. Tables carrying
  `tenant_id` compare it directly; tables scoped indirectly (e.g. findings,
  remediations) use a subquery through their parent. Policies read the
  transaction-local `app.current_tenant` GUC; when it is unset the predicate is
  `NULL` and **no** rows are visible (fail closed). `FORCE ROW LEVEL SECURITY`
  subjects even the table owner to the policy (only superusers bypass it), so
  the application's non-superuser DB role is always constrained.

Rationale: the application filter is the primary, testable mechanism; RLS is the
backstop that contains the blast radius of any future missing filter. This is
exactly the "missing application filter cannot leak cross-tenant rows" guarantee
from the design.

### 4. The tenant context travels via a transaction-local session GUC

`Database.tenant_session(tenant_id)` opens a transaction and sets
`app.current_tenant` using `set_config(key, value, is_local => true)`, so the
setting is scoped to the transaction and discarded on commit/rollback (no
leakage across pooled connections). The value is always **parameter-bound**,
never string-interpolated, eliminating SQL-injection surface.

Rationale: a transaction-local GUC is the standard, safe way to feed per-request
tenant context to RLS without per-statement plumbing, and it composes cleanly
with connection pooling.

### 5. Complete, transactional deletion via cascading foreign keys

Deleting an audit removes its input artifacts, findings (and each finding's
compliance mappings and remediations), and attack paths through
`ON DELETE CASCADE` foreign keys combined with ORM `cascade="all,
delete-orphan"` + `passive_deletes`, all within a single transaction. Event-log
entries are intentionally **retained** (the audit trail outlives the audited
record, Req 19); they reference the audit by a non-foreign-key `resource_id`.
S3 artifact deletion is wired separately in Milestone 13.

Rationale: cascading FKs make removal complete and atomic at the data layer
(Req 14.2, 16.3) without bespoke deletion code, while preserving accountability.

### 6. Composition root + dependency injection for sessions

`Database` owns the engine and `sessionmaker` and is constructed once, then
injected. Repositories receive a `Session` and `tenant_id` via their
constructor (constructor injection), keeping data access testable and free of
global state.

## Consequences

- Positive: strong, two-layer tenant isolation that is both unit- and
  property-tested (Property 1) against a real database; complete, transactional
  deletion (Property 22, data-store portion); schema that cannot drift from the
  models; clean DI seams for sessions and repositories.
- Trade-off: persistence tests require a Docker daemon (real PostgreSQL via
  `testcontainers`) to exercise RLS and migrations faithfully; they **skip**
  gracefully when Docker is unavailable.
- Follow-up: Milestone 5 wires repositories behind the API with the auth/tenant
  middleware; Milestone 13 adds S3 artifact deletion to complete Property 22.

## Testing

- Schema/index/RLS presence is asserted after applying the real migrations.
- Repository unit tests cover newest-first history, tenant-filtered fetch,
  finding queries by severity/resolved, and cross-tenant denial.
- A dedicated RLS test connects as a **non-superuser** role to prove the
  backstop blocks cross-tenant reads independently of the application filter.
- Property 1 (tenant isolation) and Property 22 (deletion unretrievability,
  data-store portion) run a minimum of 100 Hypothesis examples each against a
  real PostgreSQL instance.
