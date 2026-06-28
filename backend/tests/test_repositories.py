"""Unit tests for the owner-scoped repository layer (Task 2.3).

Exercises the repositories against a real PostgreSQL database with multi-user
seed data: newest-first history listing, owner-filtered single-record fetch,
finding queries by severity and resolved state, and the guarantee that
cross-owner access returns nothing.

_Requirements: 2.2, 2.3, 12.1_
"""

from __future__ import annotations

import uuid
from typing import Any

from shared.schemas import Severity

from app.models.schemas import FindingCreate
from app.repositories import AuditRepository, FindingRepository


def test_list_returns_audits_newest_first(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("acme@example.test")
    first = seeder.create_audit(owner_id)
    second = seeder.create_audit(owner_id)
    third = seeder.create_audit(owner_id)

    with database.session() as session:
        repo = AuditRepository(session, owner_id)
        ordered = [a.id for a in repo.list_audits()]

    # Creation time descending => most recently created first (Req 12.1).
    assert ordered == [third, second, first]


def test_get_returns_only_own_record(database: Any, reset_db: Any, seeder: Any) -> None:
    reset_db()
    owner_a = seeder.create_user("a@example.test")
    owner_b = seeder.create_user("b@example.test")
    audit_a = seeder.create_audit(owner_a)

    with database.session() as session:
        repo = AuditRepository(session, owner_a)
        assert repo.get(audit_a) is not None

    # Owner B cannot fetch owner A's audit -> None (API maps to 404).
    with database.session() as session:
        repo = AuditRepository(session, owner_b)
        assert repo.get(audit_a) is None


def test_list_excludes_other_owners(database: Any, reset_db: Any, seeder: Any) -> None:
    reset_db()
    owner_a = seeder.create_user("a@example.test")
    owner_b = seeder.create_user("b@example.test")
    seeder.create_audit(owner_a)
    seeder.create_audit(owner_a)
    seeder.create_audit(owner_b)

    with database.session() as session:
        repo = AuditRepository(session, owner_a)
        assert len(repo.list_audits()) == 2

    with database.session() as session:
        repo = AuditRepository(session, owner_b)
        assert len(repo.list_audits()) == 1


def test_create_uses_repository_owner(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("a@example.test")
    with database.session() as session:
        repo = AuditRepository(session, owner_id)
        audit = repo.create()
        assert audit.owner_id == owner_id


def test_finding_queries_by_severity_and_resolved(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("a@example.test")
    audit_id = seeder.create_audit(owner_id)

    with database.session() as session:
        repo = FindingRepository(session, owner_id)
        repo.add(
            audit_id,
            FindingCreate(
                category="network",
                severity=Severity.CRITICAL,
                resource_id="r1",
                resolved=False,
            ),
        )
        repo.add(
            audit_id,
            FindingCreate(
                category="iam",
                severity=Severity.LOW,
                resource_id="r2",
                resolved=True,
            ),
        )
        repo.add(
            audit_id,
            FindingCreate(
                category="iam",
                severity=Severity.CRITICAL,
                resource_id="r3",
                resolved=True,
            ),
        )

    with database.session() as session:
        repo = FindingRepository(session, owner_id)
        assert len(repo.list_for_audit(audit_id)) == 3
        criticals = repo.list_for_audit(audit_id, severity=Severity.CRITICAL)
        assert len(criticals) == 2
        assert all(f.severity == Severity.CRITICAL for f in criticals)
        resolved = repo.list_for_audit(audit_id, resolved=True)
        assert len(resolved) == 2
        assert all(f.resolved for f in resolved)
        resolved_critical = repo.list_for_audit(
            audit_id, severity=Severity.CRITICAL, resolved=True
        )
        assert len(resolved_critical) == 1


def test_findings_not_visible_across_owners(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_a = seeder.create_user("a@example.test")
    owner_b = seeder.create_user("b@example.test")
    audit_a = seeder.create_audit(owner_a)
    finding_a = seeder.add_finding(owner_a, audit_a, Severity.HIGH)

    with database.session() as session:
        repo = FindingRepository(session, owner_b)
        # Cross-owner single fetch and listing both yield nothing.
        assert repo.get(finding_a) is None
        assert repo.list_for_audit(audit_a) == []


def test_add_artifact_and_finding_reject_foreign_audit(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_a = seeder.create_user("a@example.test")
    owner_b = seeder.create_user("b@example.test")
    audit_a = seeder.create_audit(owner_a)

    with database.session() as session:
        audit_repo = AuditRepository(session, owner_b)
        finding_repo = FindingRepository(session, owner_b)
        from app.models.enums import InputType
        from app.models.schemas import InputArtifactCreate

        assert (
            audit_repo.add_artifact(
                audit_a, InputArtifactCreate(input_type=InputType.VPC)
            )
            is None
        )
        assert (
            finding_repo.add(
                audit_a,
                FindingCreate(
                    category="network", severity=Severity.LOW, resource_id="r"
                ),
            )
            is None
        )


def test_get_missing_audit_returns_none(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("a@example.test")
    with database.session() as session:
        repo = AuditRepository(session, owner_id)
        assert repo.get(uuid.uuid4()) is None
