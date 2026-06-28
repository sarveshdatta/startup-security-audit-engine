"""Amazon S3 artifact storage adapter (Task 3.2).

Stores uploaded artifacts (and, in later milestones, generated PDFs) in durable,
encrypted object storage (Req 3.6, 13.1) and supports their removal when an
audit is deleted (Req 12.3).

The S3 client is *injected* (duck-typed) rather than imported, exactly like the
Cognito adapter: production wires in a ``boto3`` S3 client, while tests inject a
small in-memory fake. This keeps the adapter free of a hard SDK dependency at
import time and makes the upload pipeline unit-testable without AWS credentials.

Server-side encryption is requested on every ``put`` (Req 13.1): ``AES256`` (S3
managed keys) by default, or ``aws:kms`` with a supplied key id. Object keys are
namespaced by audit id (see :func:`build_artifact_key`) so all of an audit's
objects share a prefix and can be removed together.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

__all__ = ["S3ArtifactStorage", "build_artifact_key", "audit_prefix"]


def audit_prefix(audit_id: uuid.UUID) -> str:
    """Return the shared key prefix for all of an audit's objects."""
    return f"audits/{audit_id}/"


def build_artifact_key(audit_id: uuid.UUID, artifact_id: uuid.UUID) -> str:
    """Return the S3 key for one artifact, namespaced under its audit.

    Namespacing by audit id (Req 3.6) means :meth:`S3ArtifactStorage.delete_prefix`
    can remove every object belonging to an audit in one operation (Req 12.3).
    """
    return f"{audit_prefix(audit_id)}artifacts/{artifact_id}"


class S3ArtifactStorage:
    """Stores and removes artifacts in an S3 bucket via an injected client.

    Args:
        client: An S3 client exposing the boto3 surface used here
            (``put_object``, ``get_object``, ``list_objects_v2``,
            ``delete_objects``). Duck-typed so a fake can be substituted.
        bucket: The destination bucket name.
        sse: Server-side encryption algorithm requested on puts when no KMS key
            is given. Defaults to ``"AES256"`` (S3-managed keys).
        kms_key_id: When provided, puts request ``aws:kms`` encryption with this
            key instead of ``sse``.
    """

    def __init__(
        self,
        client: Any,
        bucket: str,
        *,
        sse: str | None = "AES256",
        kms_key_id: str | None = None,
    ) -> None:
        self._client = client
        self._bucket = bucket
        self._sse = sse
        self._kms_key_id = kms_key_id

    @property
    def bucket(self) -> str:
        """The bucket this adapter writes to."""
        return self._bucket

    def put_artifact(self, key: str, content: str | bytes) -> str:
        """Store ``content`` at ``key`` with server-side encryption requested.

        Args:
            key: The destination object key (see :func:`build_artifact_key`).
            content: The artifact body; ``str`` is encoded as UTF-8.

        Returns:
            The ``s3://bucket/key`` URI of the stored object.
        """
        body = content.encode("utf-8") if isinstance(content, str) else content
        params: dict[str, Any] = {
            "Bucket": self._bucket,
            "Key": key,
            "Body": body,
        }
        if self._kms_key_id is not None:
            params["ServerSideEncryption"] = "aws:kms"
            params["SSEKMSKeyId"] = self._kms_key_id
        elif self._sse is not None:
            params["ServerSideEncryption"] = self._sse
        self._client.put_object(**params)
        return f"s3://{self._bucket}/{key}"

    def get_artifact(self, key: str) -> bytes:
        """Return the bytes stored at ``key``.

        Raises whatever the underlying client raises when the key is absent.
        """
        response = self._client.get_object(Bucket=self._bucket, Key=key)
        data = response["Body"].read()
        return data if isinstance(data, bytes) else bytes(data)

    def delete_objects(self, keys: Iterable[str]) -> None:
        """Delete the given object keys. A no-op when ``keys`` is empty."""
        key_list = list(keys)
        if not key_list:
            return
        self._client.delete_objects(
            Bucket=self._bucket,
            Delete={"Objects": [{"Key": key} for key in key_list]},
        )

    def delete_prefix(self, prefix: str) -> None:
        """Delete every object under ``prefix`` (e.g. all of an audit's objects).

        Lists objects under the prefix and deletes them. For the MVP's small
        per-audit object counts a single listing page suffices; pagination can
        be added if an audit ever exceeds the 1000-key page limit.
        """
        response = self._client.list_objects_v2(Bucket=self._bucket, Prefix=prefix)
        contents = response.get("Contents", [])
        self.delete_objects(obj["Key"] for obj in contents)
