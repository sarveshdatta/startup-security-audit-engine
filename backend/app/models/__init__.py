"""ORM and Pydantic models for the persistence layer.

Re-exports the SQLAlchemy ORM models (the relational system of record) and the
Pydantic DTO models (validation/serialization at service and API boundaries),
plus the persistence-level enums. Import the ORM models from here so that
``Base.metadata`` is fully populated for migrations and ``create_all``.
"""

from __future__ import annotations

from .enums import ArtifactStatus, AuditState, InputType
from .orm import (
    Audit,
    ComplianceMappingRow,
    Finding,
    InputArtifact,
    Remediation,
    User,
)
from .schemas import (
    AuditCreate,
    AuditModel,
    ComplianceMappingModel,
    FindingCreate,
    FindingModel,
    InputArtifactCreate,
    InputArtifactModel,
    RemediationModel,
    UploadInput,
    UserModel,
)

__all__ = [
    # Enums
    "ArtifactStatus",
    "AuditState",
    "InputType",
    # ORM
    "Audit",
    "ComplianceMappingRow",
    "Finding",
    "InputArtifact",
    "Remediation",
    "User",
    # Pydantic
    "AuditCreate",
    "AuditModel",
    "ComplianceMappingModel",
    "FindingCreate",
    "FindingModel",
    "InputArtifactCreate",
    "InputArtifactModel",
    "RemediationModel",
    "UploadInput",
    "UserModel",
]
