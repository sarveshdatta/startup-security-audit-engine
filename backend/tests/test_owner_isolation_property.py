"""Property-based test for owner isolation (Task 2.4).

Feature: startup-security-audit-engine, Property 1: Owner isolation across all
reads and queries.

For any set of users with their audit records, and any authenticated user,
every record returned by a single-record fetch or by any list/query operation
belongs to that user; records of other users are never returned.

**Validates: Requirements 2.2, 2.3, 12.1**
"""

from __future__ import annotations

from typing import Any

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from shared.schemas import Severity
from testing.generators import owner_specs

from app.repositories import AuditRepository, FindingRepository

# DB-backed property: relax the per-example deadline (real Postgres round-trips
# are far slower than the default 200ms) and allow the function-scoped fixtures
# to be reused across examples (state is reset explicitly at the top of each).
_DB_SETTINGS = settings(
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)


@_DB_SETTINGS
@given(specs=owner_specs(min_owners=2, max_owners=3), seed=st.integers())
def test_owner_isolation_across_reads_and_queries(
    database: Any,
    reset_db: Any,
    seeder: Any,
    specs: list[dict[str, Any]],
    seed: int,
) -> None:
    reset_db()
    seeded = seeder.seed_world(specs)

    # Identifiers owned by every other user, used to prove they never leak.
    all_audit_ids = {a.audit_id for owner in seeded for a in owner.audits}
    all_finding_ids = {
        fid for owner in seeded for a in owner.audits for fid in a.finding_ids
    }

    for owner in seeded:
        own_audit_ids = {a.audit_id for a in owner.audits}
        own_finding_ids = {fid for a in owner.audits for fid in a.finding_ids}
        foreign_audit_ids = all_audit_ids - own_audit_ids
        foreign_finding_ids = all_finding_ids - own_finding_ids

        with database.session() as session:
            audit_repo = AuditRepository(session, owner.owner_id)
            finding_repo = FindingRepository(session, owner.owner_id)

            # 1. Listing returns exactly this owner's audits, nothing more.
            listed = {a.id for a in audit_repo.list_audits()}
            assert listed == own_audit_ids

            # 2. Single-record fetch succeeds only for owned audits...
            for audit_id in own_audit_ids:
                assert audit_repo.get(audit_id) is not None
            # ...and never returns another user's audit.
            for foreign_id in foreign_audit_ids:
                assert audit_repo.get(foreign_id) is None

            # 3. Finding queries only ever surface this owner's findings.
            for audit in owner.audits:
                for finding in finding_repo.list_for_audit(audit.audit_id):
                    assert finding.id in own_finding_ids
            # Filtered queries also respect isolation across severities.
            for severity in Severity:
                for audit in owner.audits:
                    results = finding_repo.list_for_audit(
                        audit.audit_id, severity=severity
                    )
                    assert all(f.id in own_finding_ids for f in results)
                    assert all(f.severity == severity for f in results)

            # 4. A foreign finding is never retrievable by id.
            for foreign_fid in foreign_finding_ids:
                assert finding_repo.get(foreign_fid) is None
