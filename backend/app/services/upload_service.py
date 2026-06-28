"""Upload_Service: validate inputs and create a user-owned audit (Task 3.3).

Implements the upload step of the synchronous pipeline (design Section 4): it
validates every submitted input (Req 3.1/3.3/3.4/3.5 via
:mod:`app.services.input_validation`), and when at least one input is valid it
resolves the owning user, creates a ``pending`` :class:`~app.models.orm.Audit`
owned by that user (Req 2.1, 3.2), stores each valid artifact to S3 (Req 3.6),
and records an :class:`~app.models.orm.InputArtifact` row per stored artifact.
Invalid inputs are collected and reported without aborting the valid ones
(Req 3.3).

This service deliberately does **not** run analysis; the parse → analyze →
score → map → explain pipeline runs separately (Milestone 7). Its
collaborators — the :class:`~app.db.session.Database` (session/repository
factory) and the :class:`~app.adapters.s3.S3ArtifactStorage` — are injected so
the service is unit-testable with a real database and a fake S3 client.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..adapters.s3 import S3ArtifactStorage, build_artifact_key
from ..core.identity import AuthContext
from ..db.session import Database
from ..models.enums import ArtifactStatus, InputType
from ..models.orm import User
from ..models.schemas import (
    AuditModel,
    InputArtifactCreate,
    InputArtifactModel,
    UploadInput,
)
from ..repositories import AuditRepository
from .input_validation import (
    DEFAULT_MAX_INPUT_SIZE_BYTES,
    ValidationResult,
    validate_inputs,
)

__all__ = ["UploadResult", "UploadService"]


@dataclass(frozen=True)
class UploadResult:
    """The outcome of an upload.

    Attributes:
        audit: The created audit when at least one input was valid; ``None``
            when every input failed validation (so no audit is created).
        artifacts: The artifact rows created for the valid inputs.
        errors: One :class:`ValidationResult` per rejected input, identifying
            the input and the reason (Req 3.3).
    """

    audit: AuditModel | None
    artifacts: list[InputArtifactModel] = field(default_factory=list)
    errors: list[ValidationResult] = field(default_factory=list)


class UploadService:
    """Validates inputs and creates a user-owned audit with stored artifacts."""

    def __init__(
        self,
        database: Database,
        storage: S3ArtifactStorage,
        *,
        max_size_bytes: int = DEFAULT_MAX_INPUT_SIZE_BYTES,
    ) -> None:
        self._database = database
        self._storage = storage
        self._max_size_bytes = max_size_bytes

    def upload(self, auth: AuthContext, inputs: Sequence[UploadInput]) -> UploadResult:
        """Validate inputs and, if any are valid, create the owned audit.

        Args:
            auth: The authenticated caller; its ``user_id`` (Cognito subject)
                identifies the owning user.
            inputs: The submitted inputs to validate and store.

        Returns:
            An :class:`UploadResult` carrying the created audit (or ``None`` if
            no input was valid), the stored artifact rows, and a per-input
            rejection for every invalid input.
        """
        results = validate_inputs(inputs, max_size_bytes=self._max_size_bytes)
        valid = [
            an_input
            for an_input, result in zip(inputs, results, strict=True)
            if result.valid
        ]
        errors = [result for result in results if not result.valid]

        if not valid:
            return UploadResult(audit=None, artifacts=[], errors=errors)

        with self._database.session() as session:
            owner_id = self._get_or_create_user(session, auth)
            repo = AuditRepository(session, owner_id)
            audit = repo.create()

            artifact_models: list[InputArtifactModel] = []
            for an_input in valid:
                artifact = repo.add_artifact(
                    audit.id,
                    InputArtifactCreate(
                        input_type=an_input.input_type,
                        status=ArtifactStatus.PENDING,
                    ),
                )
                # ``audit`` was just created for this owner, so add_artifact
                # always succeeds here.
                assert artifact is not None
                payload = _payload_for(an_input)
                key = build_artifact_key(audit.id, artifact.id)
                self._storage.put_artifact(key, payload)
                artifact.s3_key = key
                session.flush()
                artifact_models.append(InputArtifactModel.model_validate(artifact))

            audit_model = AuditModel.model_validate(audit)

        return UploadResult(audit=audit_model, artifacts=artifact_models, errors=errors)

    def _get_or_create_user(self, session: Session, auth: AuthContext) -> uuid.UUID:
        """Return the PK of the user for ``auth``, creating the row if needed.

        Idempotent: a user is uniquely identified by ``cognito_sub`` (=
        ``auth.user_id``); repeated uploads by the same principal reuse the same
        row rather than creating duplicates.
        """
        existing = session.scalars(
            select(User).where(User.cognito_sub == auth.user_id)
        ).one_or_none()
        if existing is not None:
            return existing.id
        user = User(cognito_sub=auth.user_id, email=auth.email or "")
        session.add(user)
        session.flush()
        return user.id


def _payload_for(an_input: UploadInput) -> str:
    """Return the artifact body to persist for a validated input.

    For a GitHub URL the stored body is the URL itself; for the file-based
    types it is the inline content. Validation guarantees the relevant field is
    present, so the fallback empty string is never reached in practice.
    """
    if an_input.input_type is InputType.GITHUB_URL:
        return an_input.url or ""
    return an_input.content or ""
