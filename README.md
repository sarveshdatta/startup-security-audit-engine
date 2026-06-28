# Startup Security Audit Engine

An AI-powered, **defensive-only** SaaS platform that helps startup founders,
technical leaders, and investors understand security risks in cloud
infrastructure without commissioning a full penetration test.

Users submit infrastructure artifacts (infrastructure-as-code, IAM/network
configuration, repository URLs, and more). The platform analyzes them, detects
misconfigurations and risks, maps findings to recognized compliance frameworks,
explains likely attack paths **conceptually**, and produces prioritized
remediation guidance and professional reports.

> **Defensive-only guarantee.** This product analyzes and explains risk and
> remediation. It never produces exploit code, attack payloads, weaponized
> scripts, or offensive tooling. See Requirement 11 in the spec.

## Status

This repository is in active, milestone-based development. It is a single-user,
synchronous, defensive-only Version 1.0 MVP (see
[ADR 0003](./docs/adr/0003-v1-mvp-scope-reduction.md)). Implemented so far: the
monorepo skeleton and shared contracts (Milestone 1); Cognito-backed JWT
authentication and sign-out; and the PostgreSQL persistence layer —
owner-scoped repositories and an Alembic baseline migration (Milestone 2).
Application code is added incrementally per
`.kiro/specs/startup-security-audit-engine/tasks.md`.

## Monorepo Layout

| Package          | Purpose                                                        |
| ---------------- | -------------------------------------------------------------- |
| `frontend/`      | Next.js + TypeScript + Tailwind web application                |
| `backend/`       | FastAPI application (API, analysis, AI, persistence)           |
| `shared/`        | Cross-cutting shared schemas/contracts and compliance data     |
| `docs/`          | Architecture and operational documentation                     |
| `testing/`       | Shared test utilities, generators, and fixtures                |

## Specification

The full spec lives in `.kiro/specs/startup-security-audit-engine/`:

- `requirements.md` — product requirements (EARS format)
- `design.md` — technical design
- `tasks.md` — incremental implementation roadmap

## Technology Stack

- **Frontend:** Next.js, TypeScript, Tailwind CSS
- **Backend:** FastAPI (Python)
- **AI:** Amazon Bedrock
- **Database:** PostgreSQL (Amazon RDS / Aurora)
- **Storage:** Amazon S3
- **Auth:** Amazon Cognito

> Processing is synchronous and in-process in V1.0; queues, workers, and most
> managed services are deferred (see ADR 0003).

## Development Setup

Prerequisites: Python 3.11+ and Node.js 20+ (for the `frontend/` package).

Clone and initialize from scratch:

```bash
# 1. Clone
git clone <repository-url> startup-security-audit-engine
cd startup-security-audit-engine

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip

# 3. Install the shared contracts plus the backend package in editable mode,
#    including dev tooling (pytest, hypothesis, ruff, black, mypy).
#    The root project (".") is the shared `sace-shared` distribution and must
#    be installed so the package can import `shared.schemas`.
pip install -e . -e "./backend[dev]"
```

Run the test suites:

```bash
# Aggregate suite from the repo root (backend + shared testing utilities):
pytest

# Or the backend suite on its own:
(cd backend && pytest)
```

> **Database tests need Docker.** The backend persistence tests (migration,
> repositories, and the owner-isolation / deletion property tests) spin up a
> real PostgreSQL instance with
> [`testcontainers`](https://testcontainers.com/), which requires a running
> Docker daemon. When Docker is unavailable these tests **skip** with a clear
> reason rather than fail, so the rest of the suite still runs. The backend
> runtime depends on SQLAlchemy 2.x, psycopg (v3), and Alembic; migrations live
> in `backend/migrations/` and are applied with `alembic upgrade head` (the
> database URL is supplied via the `DATABASE_URL` environment variable).

Run formatting, linting, and type checks:

```bash
black --check backend shared testing
ruff check backend shared testing
mypy --config-file backend/pyproject.toml backend/app backend/tests shared
```

### Frontend

The `frontend/` package (Next.js + TypeScript + Tailwind) is managed with npm:

```bash
cd frontend
npm install          # install dependencies
npm test             # run the Vitest + fast-check suite
npm run build        # production build (also type-checks)
npm run typecheck    # standalone type-check
npm run dev          # local dev server
```

## License

See [LICENSE](./LICENSE) (placeholder — to be finalized).
