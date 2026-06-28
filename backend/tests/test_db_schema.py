"""Schema validation for the V1.0 baseline migration (Task 2.3).

Applies the migration to a fresh PostgreSQL database (via the ``database``
fixture) and asserts that every ERD table and the documented composite indexes
are present. This validates the Definition of Done: "migrations apply on a
fresh DB; indexes present". V1.0 has no Row-Level Security (ADR 0003).

_Requirements: 2.1, 5.2, 7.1, 12.1, 13.1_
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import inspect, text

# Every entity from the V1.0 design ER diagram (Section 6).
_EXPECTED_TABLES = {
    "user",
    "audit",
    "input_artifact",
    "finding",
    "compliance_mapping",
    "remediation",
}

# Tables removed in the V1.0 re-scope (ADR 0003) must not exist.
_REMOVED_TABLES = {
    "tenant",
    "role",
    "user_account",
    "user_role",
    "event_log",
    "attack_path",
    "audit_record",
}

# The documented composite indexes (design Section 6).
_EXPECTED_INDEXES = {
    "audit": {"ix_audit_owner_created", "ix_audit_owner_id"},
    "finding": {"ix_finding_audit_severity", "ix_finding_audit_resolved"},
    "compliance_mapping": {"ix_compliance_mapping_finding_framework"},
}


def test_all_erd_tables_created(database: Any) -> None:
    inspector = inspect(database.engine)
    actual = set(inspector.get_table_names())
    missing = _EXPECTED_TABLES - actual
    assert not missing, f"migration did not create tables: {sorted(missing)}"


def test_removed_tables_absent(database: Any) -> None:
    inspector = inspect(database.engine)
    actual = set(inspector.get_table_names())
    present = _REMOVED_TABLES & actual
    assert not present, f"pre-1.0 tables should be removed: {sorted(present)}"


def test_documented_indexes_present(database: Any) -> None:
    inspector = inspect(database.engine)
    for table, expected in _EXPECTED_INDEXES.items():
        present = {ix["name"] for ix in inspector.get_indexes(table)}
        missing = expected - present
        assert not missing, f"{table} missing indexes: {sorted(missing)}"


def test_audit_history_index_is_descending(database: Any) -> None:
    """The owner history index orders created_at DESC (newest-first, Req 12.1)."""
    with database.engine.connect() as conn:
        definition = conn.execute(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE indexname = 'ix_audit_owner_created'"
            )
        ).scalar_one()
    assert "created_at DESC" in definition


def test_no_row_level_security_enabled(database: Any) -> None:
    """V1.0 enables no RLS; access control is application-layer (ADR 0003)."""
    with database.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT relname FROM pg_class "
                "WHERE relrowsecurity = true AND relkind = 'r'"
            )
        ).scalars()
        rls_enabled = set(rows)
    assert rls_enabled == set(), f"unexpected RLS-enabled tables: {sorted(rls_enabled)}"
