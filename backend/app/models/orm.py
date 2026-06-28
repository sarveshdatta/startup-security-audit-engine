"""SQLAlchemy 2.x typed ORM models for the relational system of record.

These models implement the entities of the V1.0 design's ER diagram (design
Section 6): User, Audit, InputArtifact, Finding, ComplianceMapping, and
Remediation. Columns, foreign keys, and the documented composite indexes are
declared here; the migration in ``backend/migrations`` creates the
corresponding schema.

V1.0 is a single-user MVP (see ADR 0003): there is no tenant, role, or
event-log model and no Row-Level Security. Every audit carries an ``owner_id``
referencing the owning :class:`User`, and access control is enforced at the
application/repository layer by filtering on that owner.

Design choices:

- Primary keys are server-generated UUIDs (``gen_random_uuid``), via
  :func:`app.db.base.uuid_pk`.
- Provider-neutral classifications reuse the ``shared.schemas`` enums
  (Severity, ComplianceFramework, CostIndicator) so there is a single source of
  truth across packages; they are stored as their string value with a ``CHECK``
  constraint (``native_enum=False``) for portability.
- Child rows are removed with their parent via database ``ON DELETE CASCADE``
  combined with ORM ``cascade="all, delete-orphan"`` and ``passive_deletes`` so
  deletion is complete and transactional (Req 12.3).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum as PyEnum
from typing import Any

from shared.schemas import (
    ComplianceFramework,
    CostIndicator,
    Severity,
)
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base, created_at_column, uuid_pk
from .enums import ArtifactStatus, AuditState, InputType


def _str_enum(enum_cls: type[PyEnum]) -> Enum:
    """Build a non-native string ``Enum`` column type for a ``(str, Enum)``.

    ``native_enum=False`` stores the value as ``VARCHAR`` guarded by a ``CHECK``
    constraint (portable, easy to evolve additively), and ``values_callable``
    persists each member's ``.value`` rather than its name.
    """
    return Enum(
        enum_cls,
        native_enum=False,
        length=64,
        values_callable=lambda e: [str(m.value) for m in e],
    )


class User(Base):
    """An authenticated person who owns audits.

    Identified by their Cognito subject (``cognito_sub``). Each audit is owned
    by exactly one user (Req 2.1); deleting a user cascades to their audits.
    """

    __tablename__ = "user"

    id: Mapped[uuid.UUID] = uuid_pk()
    cognito_sub: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    created_at: Mapped[datetime] = created_at_column()

    audits: Mapped[list[Audit]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )


class Audit(Base):
    """A single audit run and its lifecycle metadata, owned by a user."""

    __tablename__ = "audit"

    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    state: Mapped[AuditState] = mapped_column(
        _str_enum(AuditState),
        nullable=False,
        server_default=text(f"'{AuditState.PENDING.value}'"),
    )
    security_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at_column()

    owner: Mapped[User] = relationship(back_populates="audits")
    artifacts: Mapped[list[InputArtifact]] = relationship(
        back_populates="audit", cascade="all, delete-orphan", passive_deletes=True
    )
    findings: Mapped[list[Finding]] = relationship(
        back_populates="audit", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        # History listing newest-first for an owner (Req 12.1). The descending
        # order on created_at is encoded directly in the index.
        Index(
            "ix_audit_owner_created",
            text("owner_id"),
            text("created_at DESC"),
        ),
        # Owner-scoped record lookup (Req 2.2).
        Index("ix_audit_owner_id", "owner_id", "id"),
        CheckConstraint(
            "security_score IS NULL OR (security_score >= 0 AND security_score <= 100)",
            name="ck_audit_score_range",
        ),
    )


class InputArtifact(Base):
    """A submitted input associated with an audit and its normalization status."""

    __tablename__ = "input_artifact"

    id: Mapped[uuid.UUID] = uuid_pk()
    audit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("audit.id", ondelete="CASCADE"), nullable=False
    )
    input_type: Mapped[InputType] = mapped_column(_str_enum(InputType), nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    normalized_s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    status: Mapped[ArtifactStatus] = mapped_column(
        _str_enum(ArtifactStatus),
        nullable=False,
        server_default=text(f"'{ArtifactStatus.PENDING.value}'"),
    )
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at_column()

    audit: Mapped[Audit] = relationship(back_populates="artifacts")

    __table_args__ = (Index("ix_input_artifact_audit_id", "audit_id"),)


class Finding(Base):
    """A single identified security issue produced by the analysis engine."""

    __tablename__ = "finding"

    id: Mapped[uuid.UUID] = uuid_pk()
    audit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("audit.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[Severity] = mapped_column(_str_enum(Severity), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(512), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    resolved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = created_at_column()

    audit: Mapped[Audit] = relationship(back_populates="findings")
    compliance_mappings: Mapped[list[ComplianceMappingRow]] = relationship(
        back_populates="finding", cascade="all, delete-orphan", passive_deletes=True
    )
    remediations: Mapped[list[Remediation]] = relationship(
        back_populates="finding", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        # Risk distribution / prioritized ordering by severity (Req 9.2).
        Index("ix_finding_audit_severity", "audit_id", "severity"),
        # Remediation progress (Req 9.5).
        Index("ix_finding_audit_resolved", "audit_id", "resolved"),
    )


class ComplianceMappingRow(Base):
    """A finding-to-control mapping within one compliance framework."""

    __tablename__ = "compliance_mapping"

    id: Mapped[uuid.UUID] = uuid_pk()
    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("finding.id", ondelete="CASCADE"), nullable=False
    )
    framework: Mapped[ComplianceFramework] = mapped_column(
        _str_enum(ComplianceFramework), nullable=False
    )
    control_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    unmapped: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    finding: Mapped[Finding] = relationship(back_populates="compliance_mappings")

    __table_args__ = (
        # Compliance summary per framework (Req 6.4).
        Index("ix_compliance_mapping_finding_framework", "finding_id", "framework"),
    )


class Remediation(Base):
    """A remediation recommendation attached to a finding."""

    __tablename__ = "remediation"

    id: Mapped[uuid.UUID] = uuid_pk()
    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("finding.id", ondelete="CASCADE"), nullable=False
    )
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    aws_service: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cost_indicator: Mapped[CostIndicator] = mapped_column(
        _str_enum(CostIndicator), nullable=False
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Set when the AI explainer was unavailable for the finding; the
    # deterministic finding is retained and the explanation marked unavailable
    # rather than failing the audit (Req 8.5).
    ai_unavailable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    finding: Mapped[Finding] = relationship(back_populates="remediations")

    __table_args__ = (Index("ix_remediation_finding_id", "finding_id"),)
