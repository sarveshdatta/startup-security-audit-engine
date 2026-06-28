"""Severity classification for findings.

A :class:`Severity` is the single qualitative rating attached to every
:class:`~shared.schemas.finding.Finding`. The ordered ranking is used by
downstream deterministic logic (security scoring and prioritized remediation
ordering) and intentionally lives next to the enum so that ordering stays
consistent across the whole platform.

Requirements: 5.3 (each finding has exactly one severity from this set).
"""

from __future__ import annotations

from enum import Enum


class Severity(str, Enum):
    """The set of allowed finding severities.

    Inherits from :class:`str` so values serialize naturally to JSON and
    compare equal to their string form (e.g. ``Severity.HIGH == "High"``).
    """

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"

    @property
    def rank(self) -> int:
        """Return a numeric rank where a higher value means more severe.

        ``Critical`` is the most severe (rank 4) and ``Informational`` the
        least (rank 0). This ordering is the basis for severity-monotonic
        scoring and for ordering the prioritized remediation plan.
        """
        return _SEVERITY_RANKS[self]


# Higher number == more severe. Kept as a module-level table so the mapping is
# defined exactly once and is cheap to look up.
_SEVERITY_RANKS: dict[Severity, int] = {
    Severity.CRITICAL: 4,
    Severity.HIGH: 3,
    Severity.MEDIUM: 2,
    Severity.LOW: 1,
    Severity.INFORMATIONAL: 0,
}
