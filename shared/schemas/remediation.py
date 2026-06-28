"""Remediation recommendation contract.

A remediation recommendation is AI-generated guidance grounded in a
deterministic finding. It prefers AWS-native services where applicable and
always carries a relative cost indicator.

Requirements: 12.2, 12.3, 12.4, 12.5.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CostIndicator(str, Enum):
    """Relative cost of applying a remediation (Requirement 12.4)."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


@dataclass(frozen=True)
class RemediationRecommendation:
    """Guidance for resolving a single finding.

    ``aws_service`` names the recommended AWS-native service when one applies
    (Requirement 12.3); it is ``None`` when no AWS-native remediation is
    relevant. ``business_impact`` is populated for Critical/High findings
    (Requirement 12.5) and may be ``None`` otherwise.
    """

    finding_id: str
    recommendation: str
    cost_indicator: CostIndicator
    aws_service: str | None = None
    business_impact: str | None = None
