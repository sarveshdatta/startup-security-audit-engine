"""Persistence-level enumerations.

These enums describe lifecycle/classification values that live only in the
relational layer and therefore are *not* part of the cross-package contracts in
:mod:`shared.schemas`. Provider-neutral domain enums (Severity, Provider,
ComplianceFramework, CostIndicator) are reused directly from ``shared.schemas``
and are intentionally not redefined here.

All members follow the project's ``(str, Enum)`` convention so they serialize
naturally to JSON and persist as their string value.
"""

from __future__ import annotations

from enum import Enum


class AuditState(str, Enum):
    """Lifecycle state of an :class:`~app.models.orm.AuditRecord`.

    Requirements: 3.2 (pending on creation), 5.4 (completed), 5.5/15.5
    (failed), 15.2/15.3 (analyzing with progress).
    """

    PENDING = "pending"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


class ArtifactStatus(str, Enum):
    """Processing status of a submitted :class:`~app.models.orm.InputArtifact`.

    ``UNPROCESSABLE`` records a per-input parse failure without aborting the
    rest of the batch (Req 4.2).
    """

    PENDING = "pending"
    NORMALIZED = "normalized"
    UNPROCESSABLE = "unprocessable"


class InputType(str, Enum):
    """Declared type of a submitted input (MVP scope, Req 3.1).

    Only the AWS-only MVP input types are enumerated; deferred types
    (Kubernetes, Docker Compose, CI/CD, domain, API endpoint) are added when
    their parsers land in Phase 2.
    """

    TERRAFORM = "terraform"
    CLOUDFORMATION = "cloudformation"
    IAM = "iam"
    SECURITY_GROUP = "security_group"
    VPC = "vpc"
    GITHUB_URL = "github_url"
