# Implementation Plan — Version 1.0 (MVP)

## Overview

This plan implements the Version 1.0 MVP defined in the re-scoped
`requirements.md` and `design.md`: a single-user, synchronous, defensive-only
application (Authentication, Database, File Upload, AWS Configuration Parser,
AWS Security Analyzer, Compliance Mapping, Security Score, Amazon Bedrock AI
Explanation, Dashboard, PDF Report).

It supersedes the pre-1.0 plan (see ADR 0003). Work already completed that V1.0
keeps (monorepo foundation, shared contracts, Cognito JWT validation, sign-out)
is marked complete. Multi-tenancy/RLS/roles/MFA, the `workers/`/`ai/`/
`infrastructure/` packages built earlier are removed in Milestone 2.

Conventions: Kiro checkbox tasks; `_Requirements: X.Y_` traceability; property
tests use Hypothesis (Python) / fast-check (TS) at ≥100 examples and reference
the design's Property numbers. AWS-backed dependencies (S3, Bedrock) are
exercised through injected fakes so the suite runs without AWS credentials; a
real PostgreSQL (Docker/testcontainers) backs persistence tests.

---

## Milestone 1: Foundation (COMPLETE)

- [x] 1. Project foundation and repository setup
  - [x] 1.1 Monorepo structure and root tooling
  - [x] 1.2 Shared domain contracts (Python + TS mirror)
  - [x] 1.3 Python test + PBT tooling (pytest, Hypothesis, ruff, black, mypy)
  - [x] 1.4 Next.js frontend + Vitest + fast-check
  - [x] 1.5 Shared PBT generators scaffold

---

## Milestone 2: MVP Re-scope and Rework

Reduce the codebase to V1.0 single-user, synchronous scope.

- [x] 2. MVP re-scope and rework
  - [x] 2.1 Simplify authentication to JWT + owner identity
    - Keep Cognito JWT validation, `require_session`, sign-out; remove the
      role-permission matrix, MFA policy, and tenant claim handling.
      `AuthContext` carries `user_id` and `email` only. Remove
      `app/core/authorization.py`, `app/core/mfa.py` and their tests.
    - Definition of Done: auth validates tokens and denies unauthenticated; no
      roles/MFA remain; auth tests pass.
    - _Requirements: 1.1, 1.2, 1.3, 1.4_
  - [x] 2.2 Write property test for unauthenticated denial
    - **Property 8: Unauthenticated requests are denied protected data**
    - **Validates: Requirements 1.3**
  - [x] 2.3 Rework persistence to user-owned model
    - Tables: `user`, `audit` (owner_id), `input_artifact`, `finding`,
      `compliance_mapping`, `remediation`. Drop `tenant`, `role`, `user_role`,
      `event_log`, `attack_path`, RLS policies, and the tenant session GUC.
      Single V1.0 baseline migration. Owner-scoped repositories; audit list
      newest-first; finding queries; cascade deletion.
    - Definition of Done: migrations apply on a fresh DB; owner-scoped fetch/
      list; cross-owner access returns nothing; deletion cascades.
    - _Requirements: 2.1, 2.2, 2.3, 5.2, 7.1, 12.1, 12.3, 13.1_
  - [x] 2.4 Write property test for owner isolation
    - **Property 1: Owner isolation across all reads and queries**
    - **Validates: Requirements 2.2, 2.3, 12.1**
  - [x] 2.5 Write property test for deletion unretrievability
    - **Property 7: Deletion renders an audit and children unretrievable**
    - **Validates: Requirements 12.3**
  - [x] 2.6 Remove workers, ai, and infrastructure packages
    - Delete the top-level `workers/`, `ai/`, and `infrastructure/` packages
      (analysis and AI run in `backend/app`; production infra deferred). Update
      the root `pyproject.toml` aggregate test paths, editable installs, and
      README setup steps; uninstall the removed editable packages.
    - Definition of Done: repo builds; aggregate suite passes; no references to
      removed packages remain.
    - _Requirements: 14.1_

---

## Milestone 3: File Upload and Storage

- [ ] 3. File upload and storage
  - [ ] 3.1 Implement input validators (type, size, GitHub URL)
    - Validate Terraform, CloudFormation, IAM, Security Group, VPC, GitHub URL;
      enforce max size; descriptive input-identifying errors.
    - _Requirements: 3.1, 3.3, 3.4, 3.5_
  - [ ] 3.2 Implement S3 artifact storage adapter
    - `app/adapters/s3.py` with an injectable client (fake in tests); store and
      delete artifacts/PDFs; SSE enabled.
    - _Requirements: 3.6, 13.1, 12.3_
  - [ ] 3.3 Implement Upload_Service creating a user-owned audit
    - On ≥1 valid input, store artifacts and create an Audit (pending) owned by
      the user, associating all valid inputs.
    - _Requirements: 3.2, 2.1_
  - [ ] 3.4 Write property test for invalid-input rejection
    - **Property 6: Invalid inputs are rejected with an input-identifying error**
    - **Validates: Requirements 3.3, 3.4, 3.5**

---

## Milestone 4: AWS Configuration Parser

- [ ] 4. AWS configuration parser
  - [ ] 4.1 Implement type-specific parsers to NormalizedModel
    - Parse each MVP input type into resources/identities/network rules.
    - _Requirements: 4.1_
  - [ ] 4.2 Implement per-input parse-error isolation
    - Unparseable inputs recorded as errors; the rest still normalized.
    - _Requirements: 4.2_
  - [ ] 4.3 Write property test for parse-failure isolation
    - **Property 3: Parse failures are isolated**
    - **Validates: Requirements 4.1, 4.2**
  - [ ] 4.4 Write property test for normalization round-trip
    - **Property 2: Normalized representation round-trip**
    - **Validates: Requirements 4.3**

---

## Milestone 5: AWS Security Analyzer, Compliance, and Scoring

- [ ] 5. Security analyzer, compliance, and scoring
  - [ ] 5.1 Implement the rule-based analyzer and rule set
    - Versioned deterministic rules for IAM over-permissiveness, VPC/Security
      Group exposure, cloud misconfiguration, and secrets detection. Each
      Finding has exactly one severity; public-exposure findings are High/
      Critical; secret findings are High/Critical and redacted.
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_
  - [ ] 5.2 Implement Compliance_Mapper for the three frameworks
    - Versioned mapping tables for AWS Well-Architected Security Pillar, CIS AWS
      Foundations, OWASP Top 10; per-audit covered/unmapped summary.
    - _Requirements: 6.1, 6.2, 6.3, 6.4_
  - [ ] 5.3 Implement deterministic Scoring_Service
    - Pure `compute_score([Finding]) -> int` in [0,100]; deterministic;
      severity-monotonic; prioritized remediation ordering.
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 8.4_
  - [ ] 5.4 Write property test for scoring determinism and monotonicity
    - **Property 4: Scoring is deterministic and severity-monotonic**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4**

---

## Milestone 6: Amazon Bedrock AI Explanation

- [ ] 6. Bedrock AI explanation
  - [ ] 6.1 Implement the defensive-only output validator
    - Pure `validate(text) -> {allowed | violation, reasons}`; withholds exploit
      code/payloads/offensive tooling; records violations.
    - _Requirements: 11.1, 11.2, 11.4_
  - [ ] 6.2 Write property test for defensive-only output validation
    - **Property 5: Defensive-only output validation**
    - **Validates: Requirements 11.2, 11.4**
  - [ ] 6.3 Implement the Bedrock adapter and AI_Explainer
    - `app/adapters/bedrock.py` (injectable client; fake in tests); per-finding
      explanation + remediation with AWS-native suggestion and cost indicator;
      output passes the guardrail; graceful degradation when unavailable.
    - _Requirements: 8.1, 8.2, 8.3, 8.5, 11.2_

---

## Milestone 7: Synchronous Pipeline and API

- [ ] 7. Synchronous pipeline and API
  - [ ] 7.1 Implement the audit pipeline orchestrator
    - Run parse → analyze → score → map → explain → assemble synchronously;
      manage state transitions to completed/failed; preserve deterministic
      results on AI/pipeline failure.
    - _Requirements: 14.1, 14.2, 14.3, 5.8, 8.5_
  - [ ] 7.2 Implement FastAPI app, error envelope, and auth middleware
    - App wiring with DI; standard error envelope and exception handlers; auth +
      owner-enforcement middleware (404 for non-owned); defensive-scope refusal
      at the API boundary.
    - _Requirements: 1.3, 2.2, 11.3_
  - [ ] 7.3 Implement audit and findings endpoints
    - `POST /audits` (upload + synchronous analysis), `GET /audits`,
      `GET /audits/{id}`, `GET /audits/{id}/findings`, `PATCH /findings/{id}`,
      `DELETE /audits/{id}`.
    - _Requirements: 3.2, 12.1, 12.2, 12.3, 9.6_

---

## Milestone 8: Dashboard and PDF Report

- [ ] 8. Dashboard and PDF report
  - [ ] 8.1 Implement dashboard read model and endpoints
    - Score, risk distribution by severity, critical findings, compliance
      status, remediation progress; `GET /audits/{id}/dashboard`,
      `GET /audits/{id}/compliance`.
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
  - [ ] 8.2 Implement PDF report generation (executive + technical)
    - Assemble report; executive PDF (no low-level evidence); technical PDF
      (full evidence + mappings + remediation); defensive-only disclosure in
      every report; `GET /audits/{id}/report`, `POST /audits/{id}/report/export`.
    - _Requirements: 10.1, 10.2, 10.3, 10.4_

---

## Milestone 9: Frontend

- [ ] 9. Frontend
  - [ ] 9.1 Authentication flow and route guards
    - Cognito sign-in/out; attach JWT; redirect unauthenticated users to login.
    - _Requirements: 1.1, 1.3, 1.4_
  - [ ] 9.2 Upload workflow and audit history
    - Multi-input upload with client-side validation; audit list newest-first;
      audit detail with status.
    - _Requirements: 3.1, 12.1, 12.2_
  - [ ] 9.3 Dashboard and report viewer
    - ScoreGauge, RiskDistributionChart, CriticalFindingsList,
      ComplianceStatusPanel, RemediationProgressBar (toggle resolved),
      ReportViewer with PDF download.
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 10.2, 10.3_

---

## Milestone 10: End-to-End Integration and Hardening

- [ ] 10. End-to-end integration and hardening
  - [ ] 10.1 End-to-end integration test (upload → analyze → dashboard → PDF)
    - Drive the full synchronous flow against real PostgreSQL with fake S3/
      Bedrock; assert a completed audit with score, findings, compliance, PDF.
    - _Requirements: 14.1, 14.2, 9.1, 10.1_
  - [ ] 10.2 Docker Compose for local run and documentation
    - `docker-compose.yml` (FastAPI + PostgreSQL); update README setup/usage;
      add a V1.0 deployment checklist and production-readiness notes.
    - _Requirements: 13.1, 13.2_
  - [ ] 10.3 Release validation
    - Full property suite green (Properties 1–8), unit/edge coverage, black/
      ruff/mypy, frontend test/build; confirm defensive-only behavior end to end.
    - _Requirements: 11.1, 11.2, 11.3, 11.4_
