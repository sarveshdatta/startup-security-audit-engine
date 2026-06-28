# ADR 0003: Version 1.0 MVP Scope Reduction

- Status: Accepted
- Date: 2026-06-27
- Supersedes (in part): ADR 0001 (Authorization Architecture), ADR 0002
  (Persistence and Tenant Isolation)
- Context: Project scope changed to a single-user Version 1.0 MVP.

## Context

The project was re-scoped to a deliberately small Version 1.0 MVP. The MVP
implements only: Authentication, Database, File Upload, AWS Configuration
Parser, AWS Security Analyzer, Amazon Bedrock AI Explanation, Security Score,
Compliance Mapping (three frameworks), Dashboard, and PDF Report. A large set of
enterprise/future capabilities is removed or deferred.

## Decision

### 1. Single-user ownership replaces multi-tenancy

Multi-tenancy is removed. There is no tenant model, no Row-Level Security, and
no tenant session context. Access control collapses to **owner scoping**: every
audit carries an `owner_id` and all queries filter by the authenticated user's
id; access to a non-owned audit returns 404. This supersedes ADR 0002's
tenant-isolation decisions and ADR 0001's role-permission matrix.

### 2. Authentication simplified to JWT + identity

Cognito JWT validation and "deny unauthenticated" are retained. Role-based
access control (the `Action`/`Role` matrix) and per-tenant MFA are removed.
`AuthContext` carries `user_id` and `email` only. This supersedes ADR 0001's
authorization matrix; the authn/authz separation rationale no longer applies
because there is no authorization layer in V1.0.

### 3. Synchronous, in-process processing replaces workers/queues

Analysis runs synchronously within request handling. SQS, EventBridge, Lambda,
ECS, background workers, and scheduled scans are removed. The deterministic
pipeline (parse → analyze → score → map) and the AI explanation stage run
in-process; the audit reaches a terminal state before results are served.

### 4. AWS-only analyzer; no plugin abstraction

The multi-cloud `AnalysisPlugin` abstraction (and Azure/GCP) is removed. The
analyzer targets AWS directly. Provider attribution remains in the shared
contracts but there is a single AWS code path.

### 5. Reduced infrastructure and dependencies

Redis, OpenSearch, EventBridge, SQS, Lambda, and ECS are removed. Production
Terraform is deferred; V1.0 runs via Docker Compose (FastAPI + PostgreSQL) with
S3 and Bedrock accessed via runtime AWS credentials. The pre-1.0 `workers/` and
`infrastructure/` packages are deleted.

### 6. Compliance limited to three frameworks

Only AWS Well-Architected Security Pillar, CIS AWS Foundations, and OWASP Top 10
are supported. NIST CSF, MITRE ATT&CK, and ISO 27001 are removed.

### 7. Retained from earlier milestones

- Monorepo foundation, shared provider-neutral contracts, and the property-based
  testing discipline (Hypothesis/fast-check, ≥100 examples).
- Cognito JWT validation and sign-out.
- The defensive-only safety constraint and its output-validation guardrail —
  this remains mandatory and central.

## Consequences

- Positive: a much smaller, shippable surface; simpler data and deployment
  model; faster path to a working product; retained correctness discipline and
  defensive-only guarantees.
- Trade-off: multi-tenant isolation, RBAC, MFA, async scalability, and
  multi-cloud are deferred; re-introducing them later will require reworking the
  ownership model and adding the asynchronous tier back. ADR 0001/0002 remain on
  record as the design for that future direction.
- Removed code: `app/core/authorization.py`, `app/core/mfa.py`, tenant/RLS/role
  tables and their tests, the `workers/` and `infrastructure/` packages.

## Status of prior ADRs

ADR 0001 and ADR 0002 are **superseded for V1.0** but retained as the reference
design for a future multi-tenant, asynchronous direction.
