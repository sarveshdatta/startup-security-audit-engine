"""V1.0 baseline schema: user-owned audit tables and indexes.

Revision ID: 0001_v1_baseline
Revises:
Create Date: 2026-06-28

This is the single, fresh Version 1.0 baseline migration (see ADR 0003). It
creates every entity of the V1.0 design's ER diagram (Section 6) — ``user``,
``audit``, ``input_artifact``, ``finding``, ``compliance_mapping``, and
``remediation`` — together with the documented composite indexes.

V1.0 is a single-user MVP: there is no tenant, role, user_role, event_log, or
attack_path table, and no Row-Level Security. Ownership is enforced at the
application/repository layer via ``audit.owner_id``.

Table DDL is generated from ``Base.metadata`` so the schema can never drift
from the ORM models.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from app.db.base import Base
from app.models import orm  # noqa: F401  (import registers all tables on metadata)

# revision identifiers, used by Alembic.
revision: str = "0001_v1_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    # gen_random_uuid() is built into PostgreSQL 13+, but creating pgcrypto is
    # harmless and keeps the migration portable to older servers.
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # Create all tables and indexes from the ORM metadata (single source of
    # truth, so schema and models cannot diverge).
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
