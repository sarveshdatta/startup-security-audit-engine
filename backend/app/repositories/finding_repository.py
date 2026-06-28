"""Owner-scoped data access for findings.

Implements finding reads: owner-filtered single-finding fetch and listing the
findings of an audit with optional filters by severity and by resolved state
(used for risk distribution and remediation progress, Req 9.2/9.5). A small
``add`` helper supports building audit state through the repository layer.

Findings have no ``owner_id`` column of their own; every query joins to
:class:`~app.models.orm.Audit` and filters on its ``owner_id`` so a finding
belonging to another user's audit is never returned (Req 2.2, 2.3).
"""

from __future__ import annotations

import uuid

from shared.schemas import Severity
from sqlalchemy import select

from ..models.orm import Audit, Finding
from ..models.schemas import FindingCreate
from .base import OwnerScopedRepository


class FindingRepository(OwnerScopedRepository):
    """Owner-scoped repository for :class:`~app.models.orm.Finding`."""

    def get(self, finding_id: uuid.UUID) -> Finding | None:
        """Return the finding if it belongs to this owner's audit, else None."""
        stmt = (
            select(Finding)
            .join(Audit, Finding.audit_id == Audit.id)
            .where(
                Finding.id == finding_id,
                Audit.owner_id == self._owner_id,
            )
        )
        return self._session.scalars(stmt).one_or_none()

    def list_for_audit(
        self,
        audit_id: uuid.UUID,
        *,
        severity: Severity | None = None,
        resolved: bool | None = None,
    ) -> list[Finding]:
        """Return findings of an owned audit, optionally filtered.

        Args:
            audit_id: The audit whose findings to return.
            severity: If given, restrict to findings of this severity.
            resolved: If given, restrict to findings with this resolved state.

        Returns an empty list when the audit is not owned by this user, so no
        cross-owner findings can leak. Results are ordered by creation time for
        a stable listing.
        """
        stmt = (
            select(Finding)
            .join(Audit, Finding.audit_id == Audit.id)
            .where(
                Finding.audit_id == audit_id,
                Audit.owner_id == self._owner_id,
            )
        )
        if severity is not None:
            stmt = stmt.where(Finding.severity == severity)
        if resolved is not None:
            stmt = stmt.where(Finding.resolved == resolved)
        stmt = stmt.order_by(Finding.created_at.asc(), Finding.id.asc())
        return list(self._session.scalars(stmt).all())

    def add(self, audit_id: uuid.UUID, data: FindingCreate) -> Finding | None:
        """Create a finding on an owned audit.

        Returns the created finding, or ``None`` if the audit does not exist
        for this owner (so findings cannot be attached to another user's audit).
        """
        owns = self._session.scalars(
            select(Audit.id).where(
                Audit.id == audit_id,
                Audit.owner_id == self._owner_id,
            )
        ).one_or_none()
        if owns is None:
            return None
        finding = Finding(
            audit_id=audit_id,
            category=data.category,
            severity=data.severity,
            resource_id=data.resource_id,
            evidence=dict(data.evidence),
            resolved=data.resolved,
        )
        self._session.add(finding)
        self._session.flush()
        return finding
