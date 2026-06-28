"""Finding contract.

A :class:`Finding` is a single identified security issue. Findings are the
sole output of the deterministic rule-based security engine; the AI layer never
creates or mutates them. Each finding carries exactly one
:class:`~shared.schemas.severity.Severity` and is attributed to a
:class:`~shared.schemas.provider.Provider`.

Requirements: 5.2 (finding contents), 5.3 (exactly one severity),
21.3 (provider attribution).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .provider import Provider
from .severity import Severity


@dataclass(frozen=True)
class Finding:
    """A single security finding produced by the analysis engine.

    Attributes:
        id: Stable identifier for the finding.
        audit_id: The audit this finding belongs to.
        category: Finding category (e.g. ``"iam"``, ``"network"``,
            ``"secrets"``, ``"cloud-misconfiguration"``).
        severity: Exactly one severity rating (Requirement 5.3).
        resource_id: Identifier of the affected resource.
        provider: Cloud provider the finding is attributed to (Requirement
            21.3).
        evidence: Supporting evidence as a structured mapping. For secrets
            findings this MUST contain only redacted references, never raw
            secret values (Requirement 7.2).
        remediation_ref: Optional reference linking to the remediation
            recommendation for this finding (Requirement 5.2).
        resolved: Whether a user has marked the finding resolved (Requirement
            20.6).
    """

    id: str
    audit_id: str
    category: str
    severity: Severity
    resource_id: str
    provider: Provider
    evidence: Mapping[str, Any] = field(default_factory=dict)
    remediation_ref: str | None = None
    resolved: bool = False
