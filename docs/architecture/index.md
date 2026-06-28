# Architecture Index — Version 1.0 (MVP)

A high-level map of the implemented architecture. Links to the spec and decision
records rather than duplicating them.

- Requirements: `.kiro/specs/startup-security-audit-engine/requirements.md`
- Design: `.kiro/specs/startup-security-audit-engine/design.md`
- ADRs: [`docs/adr/`](../adr/)

> V1.0 is a single-user, synchronous, defensive-only MVP. See
> [ADR 0003](../adr/0003-v1-mvp-scope-reduction.md) for the scope reduction
> (multi-tenancy, RBAC/MFA, workers/queues, multi-cloud, and most managed
> services were removed). ADR 0001/0002 are superseded for V1.0 and retained as
> the reference for a future multi-tenant, asynchronous direction.

## Overall Architecture

A single FastAPI backend serves a Next.js frontend. A signed-in user uploads AWS
configuration artifacts; the backend parses them, runs a deterministic
rule-based analysis, maps findings to three compliance frameworks, computes a
security score, asks Amazon Bedrock for plain-language explanations and
remediation (behind a defensive-only guardrail), and serves a dashboard and PDF
report. Stores: PostgreSQL (system of record), Amazon S3 (artifacts + PDFs),
Amazon Bedrock (AI). Processing is synchronous and in-process.

## Authentication

Cognito JWT validation (RS256/JWKS) resolves an `AuthContext` (user_id, email).
Unauthenticated requests are denied; sign-out terminates the session. No roles
or MFA in V1.0.

## Access Control (Owner Scoping)

Every audit carries an `owner_id`; all reads/writes filter by the authenticated
user's id, and non-owned access returns 404. This replaces the pre-1.0
tenant/RLS/role model (ADR 0003).

## Synchronous Analysis Pipeline

Upload → parse/normalize → deterministic analyzer → scoring + compliance mapping
→ Bedrock explanation (guardrailed) → report assembly, all in-process. The
deterministic stages are the sole source of findings, severity, score, and
compliance; the AI stage only adds explanatory text and degrades gracefully.

## Shared Contracts

`shared/schemas/` holds provider-neutral, dependency-free domain types reused by
the backend; the frontend mirrors them in `frontend/lib/schemas` (camelCase wire
format, identical enum values).

## Defensive-Only Guardrail

A deterministic `DefensiveOutputValidator` gates every AI output before
persistence/display; offensive content is withheld and a violation recorded.
Offensive-intent API requests are refused with 403. This is mandatory and
central to the product (Requirement 11).

## Property-Based Testing

Hypothesis (Python) and fast-check (TS), ≥100 examples each. V1.0 properties:
1 owner isolation, 2 normalization round-trip, 3 parse-failure isolation,
4 scoring determinism + monotonicity, 5 defensive-only validation, 6 invalid-
input rejection, 7 deletion unretrievability, 8 unauthenticated denial. A real
PostgreSQL (Docker/testcontainers) backs persistence tests; S3/Bedrock use
injected fakes.

## Current ADRs

- [ADR 0001 — Authorization Architecture](../adr/0001-authorization-architecture.md) (superseded for V1.0)
- [ADR 0002 — Persistence and Tenant Isolation](../adr/0002-persistence-and-tenant-isolation.md) (superseded for V1.0)
- [ADR 0003 — Version 1.0 MVP Scope Reduction](../adr/0003-v1-mvp-scope-reduction.md) (active)

## Deferred (post-1.0)

Multi-tenancy/RLS, RBAC, MFA, multi-cloud plugins, Azure/GCP, Redis, OpenSearch,
EventBridge, SQS, Lambda, ECS, Kubernetes/Docker and CI/CD scanning, background
workers, scheduled scans, email, collaboration, billing, advanced attack-chain
reasoning, and additional compliance frameworks. Production Terraform is
deferred; V1.0 runs via Docker Compose.
