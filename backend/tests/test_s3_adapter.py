"""Unit tests for the S3 artifact storage adapter (Task 3.2).

Exercises the adapter against the in-memory ``fake_s3_client`` fixture: put/get
round-trip, the returned URI, server-side encryption requested on puts
(Req 13.1), key namespacing by audit id (Req 3.6), and object/prefix deletion
(Req 12.3).
"""

from __future__ import annotations

import uuid
from typing import Any

from app.adapters.s3 import (
    S3ArtifactStorage,
    audit_prefix,
    build_artifact_key,
)

_BUCKET = "sace-artifacts-test"


def test_put_returns_s3_uri_and_round_trips_content(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    key = "audits/x/artifacts/y"

    uri = storage.put_artifact(key, "hello world")

    assert uri == f"s3://{_BUCKET}/{key}"
    assert storage.get_artifact(key) == b"hello world"


def test_put_accepts_bytes(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    storage.put_artifact("k", b"\x01\x02\x03")
    assert storage.get_artifact("k") == b"\x01\x02\x03"


def test_put_requests_sse_by_default(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    storage.put_artifact("k", "data")
    assert fake_s3_client.objects[(_BUCKET, "k")]["ServerSideEncryption"] == "AES256"


def test_put_requests_kms_when_key_supplied(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET, kms_key_id="key-123")
    storage.put_artifact("k", "data")
    stored = fake_s3_client.objects[(_BUCKET, "k")]
    assert stored["ServerSideEncryption"] == "aws:kms"
    assert stored["SSEKMSKeyId"] == "key-123"


def test_build_artifact_key_namespaces_by_audit() -> None:
    audit_id = uuid.uuid4()
    artifact_id = uuid.uuid4()
    key = build_artifact_key(audit_id, artifact_id)
    assert key.startswith(audit_prefix(audit_id))
    assert key == f"audits/{audit_id}/artifacts/{artifact_id}"


def test_delete_objects_removes_only_named_keys(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    storage.put_artifact("a", "1")
    storage.put_artifact("b", "2")

    storage.delete_objects(["a"])

    assert (_BUCKET, "a") not in fake_s3_client.objects
    assert (_BUCKET, "b") in fake_s3_client.objects


def test_delete_objects_empty_is_noop(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    storage.put_artifact("a", "1")
    storage.delete_objects([])
    assert (_BUCKET, "a") in fake_s3_client.objects


def test_delete_prefix_removes_audit_objects_only(fake_s3_client: Any) -> None:
    storage = S3ArtifactStorage(fake_s3_client, _BUCKET)
    audit_a = uuid.uuid4()
    audit_b = uuid.uuid4()
    storage.put_artifact(build_artifact_key(audit_a, uuid.uuid4()), "1")
    storage.put_artifact(build_artifact_key(audit_a, uuid.uuid4()), "2")
    storage.put_artifact(build_artifact_key(audit_b, uuid.uuid4()), "3")

    storage.delete_prefix(audit_prefix(audit_a))

    remaining = {key for (_bucket, key) in fake_s3_client.objects}
    assert all(audit_prefix(audit_a) not in key for key in remaining)
    assert any(audit_prefix(audit_b) in key for key in remaining)
