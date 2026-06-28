"""Report contract.

A :class:`Report` is the assembled, shareable result of a completed audit. It
combines deterministic results (security score, findings, compliance) with
validated AI-generated narrative sections (executive summary, attack surface,
architecture analysis). Every report includes the defensive-only disclosure.

Requirements: 13.1 (report contents), 13.4 (defensive-only disclosure),
11.1 (security score range).
"""

from __future__ import annotations

from dataclasses import dataclass

from .compliance import ComplianceSummary
from .finding import Finding
from .remediation import RemediationRecommendation

# Standard disclosure included in every generated report (Requirement 13.4).
DEFENSIVE_ONLY_DISCLOSURE: str = (
    "This report is provided for defensive security purposes only. It analyzes "
    "configuration, identifies risks, explains potential attack paths "
    "conceptually, and recommends remediation. It does not contain exploit "
    "code, attack payloads, or offensive tooling. Findings and guidance are "
    "informational and should be validated by qualified personnel."
)


@dataclass(frozen=True)
class Report:
    """Assembled audit report.

    Attributes:
        audit_id: The audit this report describes.
        executive_summary: High-level, non-technical summary.
        security_score: Overall posture score in the inclusive range 0-100
            (Requirement 11.1).
        architecture_analysis: Narrative architecture analysis.
        attack_surface_analysis: Narrative attack-surface analysis.
        findings: All findings generated for the audit.
        compliance: Per-framework compliance summaries.
        remediations: Prioritized remediation recommendations.
        defensive_only_disclosure: Mandatory defensive-only disclosure text
            (Requirement 13.4).
    """

    audit_id: str
    executive_summary: str
    security_score: int
    architecture_analysis: str = ""
    attack_surface_analysis: str = ""
    findings: tuple[Finding, ...] = ()
    compliance: tuple[ComplianceSummary, ...] = ()
    remediations: tuple[RemediationRecommendation, ...] = ()
    defensive_only_disclosure: str = DEFENSIVE_ONLY_DISCLOSURE
