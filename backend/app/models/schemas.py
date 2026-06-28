"""Pydantic DTO models mirroring the ORM entities.

These are the validation/serialization models used at the service and API
boundaries. They are deliberately separate from the SQLAlchemy ORM models
(:mod:`app.models.orm`): the ORM models own persistence concerns while these
DTOs own validation and the API contract. Read models set
``from_attributes=True`` so they can be constructed directly from ORM
instances (``Model.model_validate(orm_obj)``).

Field names use ``snake_case`` (the in-process convention); conversion to the
``camelCase`` wire format happens at the API serialization boundary, consistent
with ``shared.schemas``.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from shared.schemas import (
    ComplianceFramework,
    CostIndicator,
    Severity,
)

from .enums import ArtifactStatus, AuditState, InputType

_ORM_CONFIG = ConfigDict(from_attributes=True)


class UserModel(BaseModel):
    """Read model for a user."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    cognito_sub: str
    email: str
    created_at: datetime


class UploadInput(BaseModel):
    """A single submitted input to the upload endpoint.

    Carries a declared :class:`~app.models.enums.InputType` plus the payload:
    inline ``content`` for the file-based types (Terraform, CloudFormation,
    IAM, Security Group, VPC) or a ``url`` for a GitHub repository. ``filename``
    is optional client-supplied metadata used to identify the input in
    validation errors (Req 3.3).
    """

    input_type: InputType
    content: str | None = None
    url: str | None = None
    filename: str | None = None


class AuditCreate(BaseModel):
    """Input model for creating an audit record."""

    owner_id: uuid.UUID | None = None


class AuditModel(BaseModel):
    """Read model for an audit record."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    owner_id: uuid.UUID
    state: AuditState
    security_score: int | None = Field(default=None, ge=0, le=100)
    failure_reason: str | None = None
    created_at: datetime


class InputArtifactCreate(BaseModel):
    """Input model for associating an artifact with an audit."""

    input_type: InputType
    s3_key: str | None = None
    normalized_s3_key: str | None = None
    status: ArtifactStatus = ArtifactStatus.PENDING
    parse_error: str | None = None


class InputArtifactModel(BaseModel):
    """Read model for a submitted input artifact."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    audit_id: uuid.UUID
    input_type: InputType
    s3_key: str | None = None
    normalized_s3_key: str | None = None
    status: ArtifactStatus
    parse_error: str | None = None
    created_at: datetime


class FindingCreate(BaseModel):
    """Input model for creating a finding."""

    category: str
    severity: Severity
    resource_id: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    resolved: bool = False


class FindingModel(BaseModel):
    """Read model for a finding."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    audit_id: uuid.UUID
    category: str
    severity: Severity
    resource_id: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    resolved: bool
    created_at: datetime


class ComplianceMappingModel(BaseModel):
    """Read model for a compliance mapping row."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    finding_id: uuid.UUID
    framework: ComplianceFramework
    control_id: str | None = None
    unmapped: bool


class RemediationModel(BaseModel):
    """Read model for a remediation recommendation."""

    model_config = _ORM_CONFIG

    id: uuid.UUID
    finding_id: uuid.UUID
    recommendation: str
    aws_service: str | None = None
    cost_indicator: CostIndicator
    explanation: str | None = None
    ai_unavailable: bool
