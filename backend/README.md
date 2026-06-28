# backend

FastAPI application serving the Startup Security Audit Engine REST API.

> Placeholder package. Tooling and code are added in later tasks
> (see spec Tasks 1.3 onward).

## Structure

| Path                  | Purpose                                                       |
| --------------------- | ------------------------------------------------------------- |
| `app/api/`            | Route handlers (audits, auth, reports)                        |
| `app/services/`       | Auth_Service, Ingestion_Service, Analysis_Service, …          |
| `app/repositories/`   | Tenant-scoped PostgreSQL data access                          |
| `app/models/`         | Pydantic + ORM models                                         |
| `app/adapters/`       | S3, SQS, Cognito, Secrets Manager adapters                    |
| `app/core/`           | Config, errors, security guards                               |
| `app/db/`             | Engine, session factory, tenant-context (RLS) management      |
| `migrations/`         | Alembic migrations (schema, indexes, RLS policies)            |
| `tests/`              | Unit + property-based tests                                   |
