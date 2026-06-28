"""Compliance framework identifiers and finding-to-control mappings.

These contracts describe how a finding maps onto controls within recognized
compliance frameworks. The mapping itself is produced deterministically by the
Compliance_Mapper from versioned mapping tables.

Requirements: 10.1-10.4.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ComplianceFramework(str, Enum):
    """Compliance frameworks the platform can map findings against.

    The first three are in scope for the MVP. The remainder are declared for
    forward compatibility and are enabled in Phase 2 (Requirement 10.2).
    """

    AWS_WELL_ARCHITECTED_SECURITY = "AWS Well-Architected Security Pillar"
    CIS_AWS_FOUNDATIONS = "CIS AWS Foundations"
    OWASP_TOP_10 = "OWASP Top 10"
    NIST_CSF = "NIST CSF"  # Phase 2
    MITRE_ATTACK = "MITRE ATT&CK"  # Phase 2
    ISO_27001 = "ISO 27001"  # Phase 2


@dataclass(frozen=True)
class ComplianceMapping:
    """A single mapping of a finding to a control within one framework.

    When no corresponding control exists in the framework for the finding,
    ``unmapped`` is ``True`` and ``control_id`` is ``None`` (Requirement 10.3).
    """

    finding_id: str
    framework: ComplianceFramework
    control_id: str | None = None
    unmapped: bool = False


@dataclass(frozen=True)
class ComplianceSummary:
    """Per-audit, per-framework rollup of covered and unmapped controls.

    Requirement 10.4.
    """

    audit_id: str
    framework: ComplianceFramework
    covered_control_ids: tuple[str, ...] = ()
    unmapped_finding_ids: tuple[str, ...] = ()
