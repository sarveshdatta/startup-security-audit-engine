"""Audit cascade deletion test (Task 2.3).

Deleting an audit must transactionally remove all of its child rows — input
artifacts, findings (and each finding's compliance mappings and remediations) —
leaving no residual rows.

_Requirements: 12.3_
"""

from __future__ import annotations

from typing import Any

from shared.schemas import Severity
from sqlalchemy import func, select

from app.models.orm import (
    Audit,
    ComplianceMappingRow,
    Finding,
    InputArtifact,
    Remediation,
)
from app.repositories import AuditRepository, FindingRepository


def _count(database: Any, model: Any) -> int:
    with database.session() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def _build_full_audit(seeder: Any, owner_id: Any) -> Any:
    """Seed an audit with artifacts, findings, and finding children."""
    audit_id = seeder.create_audit(owner_id)
    seeder.add_artifact(owner_id, audit_id, "terraform")
    seeder.add_artifact(owner_id, audit_id, "vpc")
    finding_a = seeder.add_finding(owner_id, audit_id, Severity.CRITICAL)
    finding_b = seeder.add_finding(owner_id, audit_id, Severity.LOW)
    seeder.add_finding_children(finding_a)
    seeder.add_finding_children(finding_b)
    return audit_id


def test_delete_removes_audit_and_all_children(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("acme@example.test")
    audit_id = _build_full_audit(seeder, owner_id)

    # Sanity: children exist before deletion.
    assert _count(database, InputArtifact) == 2
    assert _count(database, Finding) == 2
    assert _count(database, ComplianceMappingRow) == 2
    assert _count(database, Remediation) == 2

    with database.session() as session:
        repo = AuditRepository(session, owner_id)
        assert repo.delete(audit_id) is True

    # The audit and every child row are gone.
    assert _count(database, Audit) == 0
    assert _count(database, InputArtifact) == 0
    assert _count(database, Finding) == 0
    assert _count(database, ComplianceMappingRow) == 0
    assert _count(database, Remediation) == 0


def test_delete_makes_audit_unretrievable_via_repositories(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_id = seeder.create_user("acme@example.test")
    audit_id = _build_full_audit(seeder, owner_id)

    with database.session() as session:
        AuditRepository(session, owner_id).delete(audit_id)

    with database.session() as session:
        audit_repo = AuditRepository(session, owner_id)
        finding_repo = FindingRepository(session, owner_id)
        assert audit_repo.get(audit_id) is None
        assert audit_repo.list_artifacts(audit_id) == []
        assert finding_repo.list_for_audit(audit_id) == []


def test_delete_cross_owner_audit_is_noop(
    database: Any, reset_db: Any, seeder: Any
) -> None:
    reset_db()
    owner_a = seeder.create_user("a@example.test")
    owner_b = seeder.create_user("b@example.test")
    audit_a = seeder.create_audit(owner_a)

    # Owner B cannot delete owner A's audit; nothing is removed.
    with database.session() as session:
        repo = AuditRepository(session, owner_b)
        assert repo.delete(audit_a) is False

    with database.session() as session:
        repo = AuditRepository(session, owner_a)
        assert repo.get(audit_a) is not None
