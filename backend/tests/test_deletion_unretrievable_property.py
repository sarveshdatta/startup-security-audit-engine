"""Property-based test for deletion unretrievability (Task 2.5).

Feature: startup-security-audit-engine, Property 7: Deletion renders an audit
and its children unretrievable (data-store portion; the S3 artifact portion is
validated when the storage adapter lands).

For any audit a user deletes, subsequent attempts to retrieve the record or its
associated stored inputs/children through the repositories fail, and no
residual rows remain in the database.

**Validates: Requirements 12.3**
"""

from __future__ import annotations

from typing import Any

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import func, select
from testing.generators import audit_specs

from app.models.orm import (
    ComplianceMappingRow,
    Finding,
    InputArtifact,
    Remediation,
)
from app.repositories import AuditRepository, FindingRepository

_DB_SETTINGS = settings(
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)


def _residual_child_rows(database: Any, audit_id: Any) -> int:
    """Count every child row that should have been cascade-deleted."""
    with database.session() as session:
        artifacts = session.scalar(
            select(func.count())
            .select_from(InputArtifact)
            .where(InputArtifact.audit_id == audit_id)
        )
        findings = session.scalar(
            select(func.count())
            .select_from(Finding)
            .where(Finding.audit_id == audit_id)
        )
        # Compliance mappings / remediations reach the audit via their finding.
        mappings = session.scalar(
            select(func.count())
            .select_from(ComplianceMappingRow)
            .join(Finding, ComplianceMappingRow.finding_id == Finding.id)
            .where(Finding.audit_id == audit_id)
        )
        remediations = session.scalar(
            select(func.count())
            .select_from(Remediation)
            .join(Finding, Remediation.finding_id == Finding.id)
            .where(Finding.audit_id == audit_id)
        )
    return (artifacts or 0) + (findings or 0) + (mappings or 0) + (remediations or 0)


@_DB_SETTINGS
@given(spec=audit_specs(), seed=st.integers())
def test_deleted_audit_and_children_are_unretrievable(
    database: Any,
    reset_db: Any,
    seeder: Any,
    spec: dict[str, Any],
    seed: int,
) -> None:
    reset_db()
    owner_id = seeder.create_user("acme@example.test")
    audit_id = seeder.create_audit(owner_id)

    for input_type_value in spec["artifact_types"]:
        seeder.add_artifact(owner_id, audit_id, input_type_value)
    finding_ids = [
        seeder.add_finding(owner_id, audit_id, severity)
        for severity in spec["finding_severities"]
    ]
    for finding_id in finding_ids:
        seeder.add_finding_children(finding_id)

    # Delete through the repository (the authorized deletion path).
    with database.session() as session:
        assert AuditRepository(session, owner_id).delete(audit_id) is True

    # The record and its children are unretrievable via the repositories...
    with database.session() as session:
        audit_repo = AuditRepository(session, owner_id)
        finding_repo = FindingRepository(session, owner_id)
        assert audit_repo.get(audit_id) is None
        assert audit_repo.list_artifacts(audit_id) == []
        assert finding_repo.list_for_audit(audit_id) == []
        for finding_id in finding_ids:
            assert finding_repo.get(finding_id) is None

    # ...and no residual rows remain anywhere in the database.
    assert _residual_child_rows(database, audit_id) == 0
