"""Unit tests for the Upload_Service (Task 3.3).

Exercises the service against a real PostgreSQL database (via the ``database``
fixture) with a fake S3 client: a valid upload creates one pending audit owned
by the user with its artifacts stored (Req 2.1, 3.2, 3.6); a mixed batch stores
the valid inputs and reports per-input errors for the invalid ones (Req 3.3);
get-or-create of the user is idempotent across uploads; and an all-invalid
batch creates no audit.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.adapters.s3 import S3ArtifactStorage, audit_prefix
from app.core.identity import AuthContext
from app.models.enums import ArtifactStatus, AuditState, InputType
from app.models.orm import User
from app.models.schemas import UploadInput
from app.repositories import AuditRepository
from app.services.upload_service import UploadService

_BUCKET = "sace-artifacts-test"


def _auth(sub: str = "cognito-sub-1", email: str = "user@example.test") -> AuthContext:
    return AuthContext(user_id=sub, email=email)


def _service(database: Any, fake_s3_client: Any) -> UploadService:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    return UploadService(database, storage)


def _valid_inputs() -> list[UploadInput]:
    return [
        UploadInput(
            input_type=InputType.IAM,
            content='{"Version": "2012-10-17", "Statement": []}',
            filename="policy.json",
        ),
        UploadInput(
            input_type=InputType.GITHUB_URL,
            url="https://github.com/owner/repo",
        ),
    ]


def test_valid_upload_creates_one_pending_owned_audit_with_artifacts(
    database: Any, reset_db: Any, fake_s3_client: Any
) -> None:
    reset_db()
    service = _service(database, fake_s3_client)
    auth = _auth()

    result = service.upload(auth, _valid_inputs())

    assert result.audit is not None
    assert result.audit.state is AuditState.PENDING
    assert result.errors == []
    assert len(result.artifacts) == 2

    # The audit is owned by the (get-or-created) user.
    with database.session() as session:
        owner_id = session.scalars(
            select(User.id).where(User.cognito_sub == auth.user_id)
        ).one()
        assert result.audit.owner_id == owner_id
        repo = AuditRepository(session, owner_id)
        assert [a.id for a in repo.list_audits()] == [result.audit.id]

    # Every artifact was stored to S3 under the audit's prefix and recorded with
    # its key and a pending status.
    prefix = audit_prefix(result.audit.id)
    stored_keys = {key for (_b, key) in fake_s3_client.objects}
    for artifact in result.artifacts:
        assert artifact.status is ArtifactStatus.PENDING
        assert artifact.s3_key is not None
        assert artifact.s3_key.startswith(prefix)
        assert artifact.s3_key in stored_keys


def test_github_url_artifact_body_is_the_url(
    database: Any, reset_db: Any, fake_s3_client: Any
) -> None:
    reset_db()
    service = _service(database, fake_s3_client)
    url = "https://github.com/owner/repo"

    result = service.upload(
        _auth(), [UploadInput(input_type=InputType.GITHUB_URL, url=url)]
    )

    assert result.audit is not None
    [artifact] = result.artifacts
    assert artifact.s3_key is not None
    body = fake_s3_client.objects[(_BUCKET, artifact.s3_key)]["Body"]
    assert body == url.encode("utf-8")


def test_mixed_batch_stores_valid_and_reports_errors(
    database: Any, reset_db: Any, fake_s3_client: Any
) -> None:
    reset_db()
    service = _service(database, fake_s3_client)
    inputs = [
        UploadInput(
            input_type=InputType.VPC,
            content='{"VpcId": "vpc-1"}',
            filename="vpc.json",
        ),
        UploadInput(input_type=InputType.IAM, content="not json", filename="bad.json"),
        UploadInput(input_type=InputType.GITHUB_URL, url="not-a-url"),
    ]

    result = service.upload(_auth(), inputs)

    assert result.audit is not None
    assert len(result.artifacts) == 1
    assert result.artifacts[0].input_type is InputType.VPC

    # Both invalid inputs are reported, each identifying the offending input.
    assert len(result.errors) == 2
    identifiers = {e.identifier for e in result.errors}
    assert identifiers == {"bad.json", "not-a-url"}
    assert all(e.reason for e in result.errors)


def test_get_or_create_user_is_idempotent(
    database: Any, reset_db: Any, fake_s3_client: Any
) -> None:
    reset_db()
    service = _service(database, fake_s3_client)
    auth = _auth(sub="repeat-sub")

    first = service.upload(auth, _valid_inputs())
    second = service.upload(auth, _valid_inputs())

    assert first.audit is not None
    assert second.audit is not None
    # Two audits, but exactly one user row, both owned by the same user.
    assert first.audit.owner_id == second.audit.owner_id
    with database.session() as session:
        user_count = session.scalars(
            select(func.count())
            .select_from(User)
            .where(User.cognito_sub == auth.user_id)
        ).one()
        assert user_count == 1
        repo = AuditRepository(session, first.audit.owner_id)
        assert len(repo.list_audits()) == 2


def test_all_invalid_creates_no_audit(
    database: Any, reset_db: Any, fake_s3_client: Any
) -> None:
    reset_db()
    service = _service(database, fake_s3_client)
    auth = _auth(sub="all-invalid-sub")
    inputs = [
        UploadInput(input_type=InputType.IAM, content="not json"),
        UploadInput(input_type=InputType.GITHUB_URL, url="nope"),
    ]

    result = service.upload(auth, inputs)

    assert result.audit is None
    assert result.artifacts == []
    assert len(result.errors) == 2

    # No user row is created when nothing is valid.
    with database.session() as session:
        user_count = session.scalars(
            select(func.count())
            .select_from(User)
            .where(User.cognito_sub == auth.user_id)
        ).one()
        assert user_count == 0
    # And nothing was written to S3.
    assert fake_s3_client.objects == {}
