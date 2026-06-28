# Design Document — Version 1.0 (MVP)

## Overview

This document describes the technical design for **Version 1.0** of the Startup
Security Audit Engine — a deliberately small, **single-user**, **synchronous**,
defensive-only application. A signed-in user uploads AWS configuration
artifacts; the backend parses them, runs a deterministic rule-based analysis,
maps findings to compliance frameworks, computes a security score, asks Amazon
Bedrock for plain-language explanations and remediation (behind a defensive-only
guardrail), and serves a dashboard plus a downloadable PDF report.

This design supersedes the pre-1.0 multi-tenant, worker-based design. See
ADR 0003 for the scope-reduction decision and what was removed.

### Key principles

1. **Single-user ownership.** Every audit is owned by one user (`owner_id`).
   There is no tenant model, RLS, or RBAC in V1.0; access control is "the
   authenticated user may only access audits they own."
2. **Synchronous, in-process pipeline.** No queues, workers, or event bus. An
   upload is parsed → analyzed → scored → mapped → explained → assembled within
   request handling (a short-lived in-process task), and the audit reaches a
   terminal state before results are served.
3. **Determinism where it matters.** Parsing, rule evaluation, compliance
   mapping, and scoring are pure and reproducible. The AI layer only adds
   explanatory text on top of deterministic findings.
4. **Defensive-only by construction.** Every AI output passes a deterministic
   validation gate; offensive content is never persisted or displayed.

### Removed vs. pre-1.0 (see ADR 0003)

Multi-tenancy/RLS, RBAC roles, MFA, the multi-cloud plugin abstraction,
Azure/GCP, Redis, OpenSearch, EventBridge, SQS, Lambda, ECS, Kubernetes/Docker
and CI/CD scanning, background workers, scheduled scans, email, collaboration,
billing, advanced attack-chain reasoning, and compliance frameworks beyond the
three named.

## 1. High-Level Architecture

```mermaid
graph TB
    User["User Browser"]
    FE["Next.js Frontend"]
    Cognito["Amazon Cognito"]
    API["FastAPI Backend (single service)"]
    PG["PostgreSQL"]
    S3["Amazon S3 (artifacts + PDFs)"]
    Bedrock["Amazon Bedrock"]

    User --> FE
    FE --> Cognito
    FE --> API
    API --> Cognito
    API --> PG
    API --> S3
    API --> Bedrock
```

### Request lifecycle (upload → results)

1. The user authenticates with Cognito and the frontend obtains a JWT.
2. The frontend calls the backend with the JWT; backend middleware validates it
   and resolves the authenticated user (Req 1).
3. `POST /audits` validates inputs, stores artifacts in S3, creates an Audit
   owned by the user (state `pending`), then **synchronously** runs the
   pipeline (Req 14): Parser → Analyzer → Compliance_Mapper → Scoring_Service →
   AI_Explainer (guardrailed) → Report_Service, and sets the Audit `completed`
   or `failed`.
4. The user views the dashboard and downloads PDF reports; reads are
   owner-scoped (Req 2).

## 2. Synchronous Analysis Pipeline

```mermaid
graph TD
    IN["Uploaded Inputs"] --> NORM["1. Parse / Normalize (deterministic)"]
    NORM --> RULES["2. Rule-Based Analyzer (deterministic)"]
    RULES --> FIND["Findings + Severities"]
    FIND --> SCORE["3. Scoring (deterministic)"]
    FIND --> MAP["4. Compliance Mapping (deterministic)"]
    FIND --> AI["5. AI Explanation (Bedrock)"]
    AI --> GUARD["6. Defensive-Only Validation"]
    GUARD --> REPORT["7. Report Assembly"]
    SCORE --> REPORT
    MAP --> REPORT
```

The deterministic stages (1–4) are the sole source of findings, severities,
score, and compliance status. The AI stage (5) only produces explanatory and
advisory text grounded in findings; the guardrail (6) withholds any output that
contains exploit code, payloads, or offensive tooling and records a violation
(Req 11). AI failure degrades gracefully (Req 8.5).

## 3. AWS Services

| Service | Role | Why |
|---|---|---|
| Amazon Cognito | User sign-in, JWT issuance | Managed auth; standards-based tokens (Req 1) |
| Amazon S3 | Stores uploaded artifacts, normalized representations, generated PDFs | Durable, encrypted object storage (Req 3.6, 13.1) |
| PostgreSQL (RDS in deployment) | Relational store for users, audits, findings, mappings, remediations, reports | Relational integrity; owner-scoped queries (Req 2) |
| Amazon Bedrock | LLM explanations + remediation text | Managed foundation models; no model hosting (Req 8) |

Deferred (post-1.0): Redis, OpenSearch, SQS, EventBridge, Lambda, ECS,
CloudFront/API Gateway as separate tiers. V1.0 runs as a single FastAPI service
+ PostgreSQL + S3 + Bedrock. Production deployment infrastructure (Terraform) is
deferred; V1.0 runs via Docker Compose for local/dev (FastAPI + PostgreSQL),
with S3 and Bedrock accessed via AWS credentials at runtime.

## 4. Backend Architecture (modules)

A single FastAPI application. Modules:

- **Auth_Service** (`app/services/auth_service.py`, `app/core/security.py`,
  `app/adapters/cognito.py`): Cognito JWT validation, `AuthContext` (user_id,
  email), `require_session`, sign-out. No roles/MFA in V1.0.
  - Interface: `authenticate(token) -> AuthContext`, `require_session(header)
    -> AuthContext`, `sign_out(access_token)`.
- **Upload_Service** (`app/services/upload_service.py`): validate inputs by
  type, enforce size limits, validate GitHub URL, store to S3, create the Audit.
  - Interface: `upload(AuthContext, [InputArtifact]) -> Audit`.
- **Parser** (`app/analysis/parsers/`): per-type normalization to
  `NormalizedModel`; per-input parse-error isolation.
  - Interface: `normalize(InputArtifact) -> NormalizedModel | ParseError`.
- **Analyzer** (`app/analysis/rules/`, `app/analysis/analyzer.py`): deterministic
  rule set → Findings (IAM, network, cloud-misconfig, secrets). Pure functions
  `Rule(NormalizedModel) -> [Finding]`.
  - Interface: `analyze(NormalizedModel) -> [Finding]`.
- **Compliance_Mapper** (`app/services/compliance_mapper.py`,
  `shared/compliance-data/`): map findings to controls for the three frameworks;
  per-audit summary.
  - Interface: `map_finding(Finding) -> [ComplianceMapping]`, `summarize(audit)`.
- **Scoring_Service** (`app/services/scoring.py`): pure `compute_score([Finding])
  -> int` in [0,100]; deterministic and severity-monotonic.
- **AI_Explainer** (`app/ai/explainer.py`, `app/ai/prompts.py`,
  `app/ai/guardrail.py`, `app/adapters/bedrock.py`): per-finding explanation +
  remediation (AWS-native suggestion + cost indicator) via Bedrock; output
  validated by `DefensiveOutputValidator`; graceful degradation.
- **Report_Service** (`app/services/report_service.py`): dashboard read model;
  executive/technical PDF generation; defensive-only disclosure.
- **Orchestrator** (`app/services/audit_pipeline.py`): runs the synchronous
  pipeline and manages Audit state transitions.
- **Repositories** (`app/repositories/`): owner-scoped data access (carry
  `owner_id`); audit list newest-first; finding queries.

Each module has comprehensive type hints, docstrings, and explicit error
handling. Dependencies are injected (session factory, S3/Bedrock adapters) so
the pipeline is unit-testable with fakes.

## 5. Frontend Architecture

Next.js (App Router) + TypeScript + Tailwind. Pages: `/login`, `/dashboard`,
`/audits`, `/audits/new` (upload workflow), `/audits/[id]` (status + results),
`/audits/[id]/report` (viewer + PDF download). Components: `UploadWorkflow`,
`ScoreGauge`, `RiskDistributionChart`, `CriticalFindingsList`,
`ComplianceStatusPanel`, `RemediationProgressBar`, `ReportViewer`. Auth via
Cognito (Amplify/Hosted UI); JWT attached to API calls; unauthenticated users
redirected to `/login`. Server state via TanStack Query; light client state via
Zustand. Shared contracts mirrored in `frontend/lib/schemas`.

## 6. Database Design

PostgreSQL is the system of record. **No tenant table, no RLS, no roles** in
V1.0. Every audit row carries `owner_id` (the Cognito subject / user id) and all
queries are filtered by the authenticated user's id.

```mermaid
erDiagram
    USER ||--o{ AUDIT : owns
    AUDIT ||--o{ INPUT_ARTIFACT : contains
    AUDIT ||--o{ FINDING : produces
    FINDING ||--o{ COMPLIANCE_MAPPING : mapped_to
    FINDING ||--o{ REMEDIATION : has

    USER {
        uuid id PK
        string cognito_sub
        string email
        timestamp created_at
    }
    AUDIT {
        uuid id PK
        uuid owner_id FK
        string state
        int security_score
        string failure_reason
        timestamp created_at
    }
    INPUT_ARTIFACT {
        uuid id PK
        uuid audit_id FK
        string input_type
        string s3_key
        string normalized_s3_key
        string status
        string parse_error
    }
    FINDING {
        uuid id PK
        uuid audit_id FK
        string category
        string severity
        string resource_id
        jsonb evidence
        boolean resolved
        timestamp created_at
    }
    COMPLIANCE_MAPPING {
        uuid id PK
        uuid finding_id FK
        string framework
        string control_id
        boolean unmapped
    }
    REMEDIATION {
        uuid id PK
        uuid finding_id FK
        text recommendation
        string aws_service
        string cost_indicator
        text explanation
        boolean ai_unavailable
    }
```

Indexes: `AUDIT (owner_id, created_at DESC)` (history), `AUDIT (owner_id, id)`
(owner-scoped fetch), `FINDING (audit_id, severity)` (risk distribution),
`FINDING (audit_id, resolved)` (remediation progress), `COMPLIANCE_MAPPING
(finding_id, framework)`.

Retention/deletion: deleting an audit cascades to its artifacts, findings,
mappings, and remediations and removes its S3 objects (Req 12.3).

## 7. API Design

JSON over HTTPS; Cognito JWT in `Authorization: Bearer`. Standard error
envelope `{ "error": { "code", "message", "details" } }`. Errors: 400, 401, 404
(also returned for non-owned audits to avoid existence leakage), 409, 413, 422,
500.

| Method & Path | Description | Success |
|---|---|---|
| `DELETE /auth/session` | Sign out | 204 |
| `POST /audits` | Upload inputs; run synchronous analysis | 201 `AuditDetail` (completed/failed) |
| `GET /audits` | List the user's audits, newest first | 200 `[AuditSummary]` |
| `GET /audits/{id}` | Audit detail | 200 / 404 |
| `GET /audits/{id}/findings` | Findings (filter by severity) | 200 |
| `PATCH /findings/{id}` | Mark resolved/unresolved | 200 |
| `GET /audits/{id}/dashboard` | Dashboard read model | 200 |
| `GET /audits/{id}/compliance` | Compliance summary | 200 |
| `GET /audits/{id}/report?variant=` | Report data | 200 |
| `POST /audits/{id}/report/export` | Generate PDF (executive/technical) | 200 `{ downloadUrl }` |
| `DELETE /audits/{id}` | Delete audit + artifacts | 204 |

Requests asking for offensive content are refused with `403` and a
defensive-scope message (Req 11.3).

## 8. Security Architecture

- **Authentication:** Cognito JWT (RS256, JWKS-verified). Unauthenticated
  requests denied (Req 1.3).
- **Access control:** owner-scoped — every read/write filters by the
  authenticated user's id; non-owned access returns 404 (Req 2).
- **Encryption:** S3 SSE and TLS in transit; PostgreSQL encrypted at rest in
  deployment (Req 13).
- **Secret handling:** secrets detected in inputs are redacted in stored and
  displayed findings; secret values and raw credentials are excluded from logs
  (Req 5.7, 13.3).
- **Defensive-only guardrail:** prompt constraints + a deterministic
  `DefensiveOutputValidator` gate before persistence/display; offensive-intent
  requests refused (Req 11).
- **Input validation:** per-type validators, size limits, GitHub URL format
  (Req 3).

## 9. Deployment (V1.0)

Production Terraform is deferred. V1.0 runs via **Docker Compose** (FastAPI +
PostgreSQL) for local/dev, with S3 and Bedrock accessed using AWS credentials
supplied via environment at runtime. A future milestone may add managed
deployment.

## 10. Folder Structure (V1.0)

```text
startup-security-audit-engine/
├── frontend/                      # Next.js + TypeScript + Tailwind
├── backend/
│   ├── app/
│   │   ├── api/                   # routers (auth, audits, findings, reports)
│   │   ├── services/              # upload, scoring, compliance, report, audit_pipeline
│   │   ├── analysis/              # parsers/ and rules/ (+ analyzer.py)
│   │   ├── ai/                    # explainer.py, prompts.py, guardrail.py
│   │   ├── repositories/          # owner-scoped data access
│   │   ├── models/                # ORM + Pydantic
│   │   ├── adapters/              # cognito, s3, bedrock
│   │   └── core/                  # config, security, errors
│   └── tests/
├── shared/
│   ├── schemas/                   # provider-neutral contracts
│   └── compliance-data/           # framework mapping tables
├── testing/                       # shared PBT generators
├── docs/                          # ADRs + architecture index
└── docker-compose.yml             # local run (FastAPI + PostgreSQL)
```

The pre-1.0 top-level `workers/` and `infrastructure/` packages are removed
(analysis runs in-process; production infra deferred).

## 11. Sequence Diagrams

### Upload and synchronous analysis (Req 3, 5, 7, 8, 14)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant UP as Upload_Service
    participant PIPE as Audit Pipeline
    participant S3 as S3
    participant DB as PostgreSQL
    participant BR as Bedrock
    U->>API: POST /audits (inputs, JWT)
    API->>UP: upload(inputs)
    UP->>S3: store artifacts
    UP->>DB: create Audit (pending, owner_id)
    API->>PIPE: run(audit_id)
    PIPE->>PIPE: parse -> analyze -> score -> map
    PIPE->>BR: explain findings (guardrailed)
    PIPE->>DB: persist findings/score/mappings/remediations; state=completed
    API-->>U: 201 AuditDetail (completed)
```

### Report export (Req 10)

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant RS as Report_Service
    participant DB as PostgreSQL
    participant S3 as S3
    U->>API: POST /audits/{id}/report/export (variant)
    API->>RS: export_pdf(id, variant)
    RS->>DB: load findings, score, mappings
    RS->>RS: assemble + defensive-only disclosure
    RS->>S3: store PDF
    RS-->>U: { downloadUrl }
```

## Correctness Properties

Property-based tests (Hypothesis in Python, fast-check in TS), minimum 100
examples each, tagged `Feature: startup-security-audit-engine, Property {n}`.

**Property 1: Owner isolation.** For any set of users and their audits, every
record returned by a single-record fetch or any list/query belongs to the
requesting user; other users' records are never returned. (Req 2.2, 2.3, 12.1)

**Property 2: Normalization round-trip.** For any successfully parsed input,
deserializing then re-serializing the normalized representation yields an
equivalent model. (Req 4.3)

**Property 3: Parse-failure isolation.** For any batch of inputs, unparseable
inputs are recorded as errors while parseable inputs are still normalized.
(Req 4.2)

**Property 4: Scoring determinism + monotonicity.** Identical finding sets yield
identical scores; adding a higher-severity finding never increases the score;
the score is always in [0,100]. (Req 7.1, 7.2, 7.3, 7.4)

**Property 5: Defensive-only validation.** For any AI output containing
prohibited offensive content, the validator classifies it as a violation and
the output is withheld; benign explanatory text is allowed. (Req 11.2, 11.4)

**Property 6: Invalid-input rejection.** For any input that fails type/size/URL
validation, the upload is rejected with a descriptive, input-identifying error.
(Req 3.3, 3.4, 3.5)

**Property 7: Deletion unretrievability.** For any audit a user deletes, the
audit and its children are subsequently unretrievable via the repositories.
(Req 12.3)

**Property 8: Unauthenticated denial.** For any request without a valid session,
protected audit-data access is denied. (Req 1.3)

## Error Handling

Deterministic stages raise typed errors mapped to the API envelope. AI/Bedrock
failures are caught and degrade gracefully (finding retains deterministic data;
explanation marked unavailable; audit not failed solely due to AI). Pipeline
failures set the audit `failed` with a reason, preserving produced deterministic
results.

## Testing Strategy

Dual unit + property-based tests. Hypothesis (Python, ≥100 examples) for the
eight properties above; fast-check (TS) for frontend contract logic. A real
PostgreSQL via Docker (testcontainers) backs persistence/ownership/deletion
tests. Bedrock and S3 are exercised through injected fakes so the suite runs
without AWS credentials. One property test per numbered property; unit tests for
parsers, rules, validators, and API error mapping.
