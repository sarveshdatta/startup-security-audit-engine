"""Provider-neutral domain schemas for the Startup Security Audit Engine.

This module is the single source of truth for the cross-package contracts
shared by the backend, workers, and ai packages. Importers should depend on
these types rather than redefining their own.

The contracts are intentionally implemented with only the Python standard
library (``dataclasses`` and ``enum``) so this package has zero third-party
runtime dependencies and can be imported from any package. They depend on no
web framework, ORM, validation library, or cloud SDK, which is what allows the
backend, workers, ai package, and future provider plugins to share them freely.

Serialization & naming convention
----------------------------------
These dataclasses are *in-memory domain models* and use ``snake_case`` field
names per PEP 8. The platform's *JSON wire format* (HTTP API and persisted
JSON) is ``camelCase``, as defined by the API design (design Section 7) and
mirrored by the TypeScript contracts in ``frontend/lib/schemas``. Conversion
between the two happens at the API serialization boundary (added in later
milestones), never inside these contracts.

To keep serialization stable across future API versions:

- Evolve contracts *additively*: add new fields with defaults so existing
  payloads remain valid; never repurpose or remove an existing field's meaning.
- Add new enum members rather than renaming values; consumers should tolerate
  unknown values gracefully.
- Field values are restricted to JSON-friendly primitives (``str``, ``int``,
  ``bool``, mappings, and sequences). Timestamps and other persistence-only
  attributes deliberately live in the backend ORM models, not in these shared
  contracts, so the wire shape stays minimal and format-stable.

Example:
    >>> from shared.schemas import Finding, Severity, Provider
    >>> f = Finding(
    ...     id="f1",
    ...     audit_id="a1",
    ...     category="network",
    ...     severity=Severity.HIGH,
    ...     resource_id="sg-123",
    ...     provider=Provider.AWS,
    ... )
    >>> f.severity.rank
    3
"""

from __future__ import annotations

from .compliance import (
    ComplianceFramework,
    ComplianceMapping,
    ComplianceSummary,
)
from .finding import Finding
from .normalized import (
    NormalizedIdentity,
    NormalizedModel,
    NormalizedNetworkRule,
    NormalizedResource,
)
from .provider import Provider
from .remediation import CostIndicator, RemediationRecommendation
from .report import DEFENSIVE_ONLY_DISCLOSURE, Report
from .severity import Severity

__all__ = [
    "Severity",
    "Provider",
    "Finding",
    "NormalizedModel",
    "NormalizedResource",
    "NormalizedIdentity",
    "NormalizedNetworkRule",
    "ComplianceFramework",
    "ComplianceMapping",
    "ComplianceSummary",
    "CostIndicator",
    "RemediationRecommendation",
    "Report",
    "DEFENSIVE_ONLY_DISCLOSURE",
]
