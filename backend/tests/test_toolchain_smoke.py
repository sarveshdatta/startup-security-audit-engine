"""Toolchain smoke test for the backend package.

Verifies that:
- pytest collects and runs the suite,
- the Hypothesis profile executes (>=100 examples per property),
- the shared domain contracts import cleanly from the backend package.

The strategy draws from a large input space (free-form text fields) so the
configured >=100-example profile is genuinely exercised.
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st
from shared.schemas import Finding, Provider, Severity


@given(
    finding_id=st.text(),
    audit_id=st.text(),
    category=st.text(),
    severity=st.sampled_from(list(Severity)),
    resource_id=st.text(),
    provider=st.sampled_from(list(Provider)),
)
def test_finding_preserves_severity_and_rank(
    finding_id: str,
    audit_id: str,
    category: str,
    severity: Severity,
    resource_id: str,
    provider: Provider,
) -> None:
    """A constructed Finding preserves its severity, whose rank is in 0-4."""
    finding = Finding(
        id=finding_id,
        audit_id=audit_id,
        category=category,
        severity=severity,
        resource_id=resource_id,
        provider=provider,
    )
    assert finding.severity is severity
    assert 0 <= finding.severity.rank <= 4
