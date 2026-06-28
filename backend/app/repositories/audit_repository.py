"""Owner-scoped data access for audit records and their owned children.

Implements the audit-side operations: creation, owner-filtered single-record
fetch, newest-first history listing (Req 12.1), artifact listing and creation,
and transactional cascade deletion of an audit and all its child rows
(Req 12.3).

Every read and write is filtered by ``self.owner_id``: a record belonging to
another user is never created, returned, or deleted through this repository, so
cross-owner access yields nothing (Req 2.2, 2.3).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select

from ..models.orm import Audit, InputArtifact
from ..models.schemas import AuditCreate, InputArtifactCreate
from .base import OwnerScopedRepository


class AuditRepository(OwnerScopedRepository):
    """Owner-scoped repository for :class:`~app.models.orm.Audit`."""

    def create(self, data: AuditCreate | None = None) -> Audit:
        """Create a pending audit owned by this repository's owner.

        The ``owner_id`` is taken from the repository (never from the caller's
        payload), so an audit can only ever be created for the authenticated
        user.
        """
        audit = Audit(owner_id=self._owner_id)
        self._session.add(audit)
        self._session.flush()
        return audit

    def get(self, audit_id: uuid.UUID) -> Audit | None:
        """Return the audit if it exists *and* is owned by this user, else None.

        Cross-owner lookups return ``None`` (the API maps this to ``404`` to
        avoid leaking the existence of other users' records).
        """
        stmt = select(Audit).where(
            Audit.id == audit_id,
            Audit.owner_id == self._owner_id,
        )
        return self._session.scalars(stmt).one_or_none()

    def list_audits(self) -> list[Audit]:
        """Return this owner's audits ordered by creation time descending.

        The secondary ``id`` ordering gives a deterministic total order when
        two records share a ``created_at`` timestamp (Req 12.1).
        """
        stmt = (
            select(Audit)
            .where(Audit.owner_id == self._owner_id)
            .order_by(Audit.created_at.desc(), Audit.id.desc())
        )
        return list(self._session.scalars(stmt).all())

    def list_artifacts(self, audit_id: uuid.UUID) -> list[InputArtifact]:
        """Return the artifacts of an owned audit, or empty if not owned.

        Joins to :class:`~app.models.orm.Audit` so artifacts of another user's
        audit are never returned even though the artifact table has no
        ``owner_id`` column of its own.
        """
        stmt = (
            select(InputArtifact)
            .join(Audit, InputArtifact.audit_id == Audit.id)
            .where(
                InputArtifact.audit_id == audit_id,
                Audit.owner_id == self._owner_id,
            )
            .order_by(InputArtifact.created_at.asc(), InputArtifact.id.asc())
        )
        return list(self._session.scalars(stmt).all())

    def add_artifact(
        self, audit_id: uuid.UUID, data: InputArtifactCreate
    ) -> InputArtifact | None:
        """Attach an artifact to an owned audit.

        Returns the created artifact, or ``None`` if the audit does not exist
        for this owner (so artifacts cannot be grafted onto another user's
        audit).
        """
        audit = self.get(audit_id)
        if audit is None:
            return None
        artifact = InputArtifact(
            audit_id=audit.id,
            input_type=data.input_type,
            s3_key=data.s3_key,
            normalized_s3_key=data.normalized_s3_key,
            status=data.status,
            parse_error=data.parse_error,
        )
        self._session.add(artifact)
        self._session.flush()
        return artifact

    def delete(self, audit_id: uuid.UUID) -> bool:
        """Delete an owned audit and all its child rows transactionally.

        Removes the audit together with its input artifacts, findings (and each
        finding's compliance mappings and remediations), via the configured
        ``ON DELETE CASCADE`` / ORM cascade. The deletion runs within the
        session's transaction, so it is all-or-nothing.

        Returns:
            ``True`` if an audit was found and deleted for this owner;
            ``False`` if no such audit exists for this owner (including
            cross-owner ids), in which case nothing is changed.
        """
        audit = self.get(audit_id)
        if audit is None:
            return False
        self._session.delete(audit)
        self._session.flush()
        return True
