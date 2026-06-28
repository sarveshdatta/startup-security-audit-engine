"""Pytest + Hypothesis configuration and database test fixtures.

Two responsibilities:

1. Register/activate the project Hypothesis profile enforcing >=100 examples
   per property (the deterministic correctness guarantees rely on thorough
   property coverage, e.g. owner isolation, Req 2.2/2.3).
2. Provide a real PostgreSQL instance (via ``testcontainers`` / Docker) with
   the migrations applied, plus seeding helpers, for the persistence tests.

The PostgreSQL fixtures are *lazy* and session-scoped: they start a container
only when a test actually requests them, so unrelated unit tests (e.g. auth)
neither require Docker nor pay the start-up cost. If Docker is unavailable the
DB-dependent tests skip with a clear reason rather than fail.
"""

from __future__ import annotations

import io
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from hypothesis import settings
from shared.schemas import ComplianceFramework, CostIndicator, Severity
from sqlalchemy import text

settings.register_profile("sace", max_examples=100)
settings.load_profile("sace")

_BACKEND_DIR = Path(__file__).resolve().parents[1]

# Every table the migrations create. Truncating the parents (``user``,
# ``audit``) cascades to all children; ``user`` is quoted because it is a
# reserved word in PostgreSQL.
_ALL_TABLES = (
    '"user"',
    "audit",
    "input_artifact",
    "finding",
    "compliance_mapping",
    "remediation",
)


# --- PostgreSQL container + migrations ---------------------------------------
@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """Start a throwaway PostgreSQL container and yield its psycopg v3 URL.

    Skips (rather than fails) when Docker or the image cannot be started, so
    the suite remains runnable in environments without a Docker daemon.
    """
    try:
        from testcontainers.postgres import PostgresContainer
    except ImportError:  # pragma: no cover - dev dependency missing
        pytest.skip("testcontainers is not installed")

    try:
        container = PostgresContainer("postgres:16-alpine", driver="psycopg")
        container.start()
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"Docker/PostgreSQL unavailable: {exc}")

    try:
        yield container.get_connection_url()
    finally:
        container.stop()


@pytest.fixture(scope="session")
def database(postgres_url: str) -> Iterator[Any]:
    """Apply migrations to the container and yield a :class:`Database`.

    Migrations are run once per session via the Alembic API, exercising the
    real migration path (not ``create_all``) so the schema/index assertions
    validate what production will run.
    """
    from alembic import command
    from alembic.config import Config

    from app.db import Database

    cfg = Config(str(_BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(_BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", postgres_url)
    command.upgrade(cfg, "head")

    db = Database(postgres_url)
    try:
        yield db
    finally:
        db.dispose()


@pytest.fixture
def reset_db(database: Any) -> Callable[[], None]:
    """Return a callable that truncates all tables (between tests/examples)."""

    def _reset() -> None:
        with database.engine.begin() as conn:
            conn.execute(
                text("TRUNCATE " + ", ".join(_ALL_TABLES) + " RESTART IDENTITY CASCADE")
            )

    return _reset


# --- Seeding helpers ---------------------------------------------------------
@dataclass
class SeededAudit:
    """Identifiers of one seeded audit and its children."""

    audit_id: uuid.UUID
    finding_ids: list[uuid.UUID] = field(default_factory=list)
    artifact_ids: list[uuid.UUID] = field(default_factory=list)


@dataclass
class SeededUser:
    """Identifiers of one seeded user (owner) and their audits."""

    owner_id: uuid.UUID
    audits: list[SeededAudit] = field(default_factory=list)


class Seeder:
    """Maps provider-neutral seeding specs onto the owner-scoped repositories.

    Used by the persistence tests to build multi-user data sets in the real
    database. User rows are created directly (there is no user repository in the
    MVP); audits, findings, artifacts, and finding children are created through
    the repository layer / ORM exactly as production code would.
    """

    def __init__(self, database: Any) -> None:
        self._db = database

    def create_user(
        self, email: str = "user@example.com", *, cognito_sub: str | None = None
    ) -> uuid.UUID:
        from app.models.orm import User

        user = User(
            cognito_sub=cognito_sub or f"sub-{uuid.uuid4().hex}",
            email=email or "user@example.com",
        )
        with self._db.session() as session:
            session.add(user)
            session.flush()
            return user.id

    def create_audit(self, owner_id: uuid.UUID) -> uuid.UUID:
        from app.repositories import AuditRepository

        with self._db.session() as session:
            repo = AuditRepository(session, owner_id)
            audit = repo.create()
            return audit.id

    def add_finding(
        self,
        owner_id: uuid.UUID,
        audit_id: uuid.UUID,
        severity: Severity,
        *,
        category: str = "network",
        resolved: bool = False,
    ) -> uuid.UUID:
        from app.models.schemas import FindingCreate
        from app.repositories import FindingRepository

        with self._db.session() as session:
            repo = FindingRepository(session, owner_id)
            finding = repo.add(
                audit_id,
                FindingCreate(
                    category=category,
                    severity=severity,
                    resource_id=f"res-{uuid.uuid4().hex[:8]}",
                    resolved=resolved,
                ),
            )
            assert finding is not None
            return finding.id

    def add_artifact(
        self, owner_id: uuid.UUID, audit_id: uuid.UUID, input_type_value: str
    ) -> uuid.UUID:
        from app.models.enums import InputType
        from app.models.schemas import InputArtifactCreate
        from app.repositories import AuditRepository

        with self._db.session() as session:
            repo = AuditRepository(session, owner_id)
            artifact = repo.add_artifact(
                audit_id,
                InputArtifactCreate(
                    input_type=InputType(input_type_value),
                    s3_key=f"s3://bucket/{uuid.uuid4().hex}",
                ),
            )
            assert artifact is not None
            return artifact.id

    def add_finding_children(self, finding_id: uuid.UUID) -> None:
        """Add a compliance mapping and a remediation to a finding (via ORM)."""
        from app.models.orm import ComplianceMappingRow, Remediation

        with self._db.session() as session:
            session.add(
                ComplianceMappingRow(
                    finding_id=finding_id,
                    framework=ComplianceFramework.AWS_WELL_ARCHITECTED_SECURITY,
                    control_id="SEC-1",
                    unmapped=False,
                )
            )
            session.add(
                Remediation(
                    finding_id=finding_id,
                    recommendation="Restrict the resource.",
                    aws_service="AWS IAM",
                    cost_indicator=CostIndicator.LOW,
                    explanation=None,
                    ai_unavailable=False,
                )
            )

    def seed_world(self, specs: list[dict[str, Any]]) -> list[SeededUser]:
        """Materialize a list of user specs into the database.

        Returns the created identifiers so tests can assert exactly which rows
        each user should (and should not) see.
        """
        result: list[SeededUser] = []
        for u_index, spec in enumerate(specs):
            owner_id = self.create_user(spec.get("email") or f"user-{u_index}@x.test")
            seeded = SeededUser(owner_id=owner_id)
            for audit_spec in spec.get("audits", []):
                audit_id = self.create_audit(owner_id)
                s_audit = SeededAudit(audit_id=audit_id)
                for severity in audit_spec.get("finding_severities", []):
                    s_audit.finding_ids.append(
                        self.add_finding(owner_id, audit_id, severity)
                    )
                for input_type_value in audit_spec.get("artifact_types", []):
                    s_audit.artifact_ids.append(
                        self.add_artifact(owner_id, audit_id, input_type_value)
                    )
                seeded.audits.append(s_audit)
            result.append(seeded)
        return result


@pytest.fixture
def seeder(database: Any) -> Seeder:
    """Return a :class:`Seeder` bound to the test database."""
    return Seeder(database)


# --- In-memory S3 fake (Milestone 3) -----------------------------------------
class FakeS3Client:
    """A minimal in-memory stand-in for a boto3 S3 client.

    Implements just the surface the :class:`app.adapters.s3.S3ArtifactStorage`
    adapter uses, storing object bodies keyed by ``(bucket, key)`` together with
    the encryption parameters requested on ``put_object`` so tests can assert
    that server-side encryption was requested (Req 13.1). Test-only; never
    shipped, since the adapter's client is injected.
    """

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict[str, Any]] = {}

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ServerSideEncryption: str | None = None,
        SSEKMSKeyId: str | None = None,
    ) -> dict[str, Any]:
        self.objects[(Bucket, Key)] = {
            "Body": Body,
            "ServerSideEncryption": ServerSideEncryption,
            "SSEKMSKeyId": SSEKMSKeyId,
        }
        return {}

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        stored = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(stored["Body"])}

    def list_objects_v2(self, *, Bucket: str, Prefix: str = "") -> dict[str, Any]:
        contents = [
            {"Key": key}
            for (bucket, key) in sorted(self.objects)
            if bucket == Bucket and key.startswith(Prefix)
        ]
        return {"Contents": contents}

    def delete_objects(self, *, Bucket: str, Delete: dict[str, Any]) -> dict[str, Any]:
        deleted: list[dict[str, str]] = []
        for obj in Delete["Objects"]:
            key = obj["Key"]
            if self.objects.pop((Bucket, key), None) is not None:
                deleted.append({"Key": key})
        return {"Deleted": deleted}


@pytest.fixture
def fake_s3_client() -> FakeS3Client:
    """Return a fresh in-memory S3 client fake."""
    return FakeS3Client()
