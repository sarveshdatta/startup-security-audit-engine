"""Smoke test for the shared generators scaffold.

Confirms the generator module imports cleanly and that a representative
generator (``findings``) produces structurally valid domain objects. This is
the validation required by spec Task 1.5.
"""

from __future__ import annotations

from hypothesis import given

from shared.schemas import Finding, Provider, Severity
from testing.generators import findings


@given(findings())
def test_generated_finding_is_structurally_valid(finding: Finding) -> None:
    """A generated finding has a valid severity (rank 0-4) and provider."""
    assert isinstance(finding, Finding)
    assert finding.severity in list(Severity)
    assert 0 <= finding.severity.rank <= 4
    assert finding.provider in list(Provider)


@given(findings(provider=Provider.AWS, severity=Severity.CRITICAL))
def test_generated_finding_honors_pinned_fields(finding: Finding) -> None:
    """Pinned provider/severity are respected by the generator."""
    assert finding.provider is Provider.AWS
    assert finding.severity is Severity.CRITICAL
