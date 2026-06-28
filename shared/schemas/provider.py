"""Cloud provider identifiers.

Every submitted input and every finding is tagged with a :class:`Provider`
identifier so the platform can route analysis to the correct provider plugin
and so findings remain attributable to their source cloud. This is the
foundation of the multi-cloud plugin architecture.

Requirements: 21.3 (associate each input and finding with a provider id).

Note: Only ``AWS`` is in scope for the MVP. ``AZURE`` and ``GCP`` are declared
here as reserved, forward-compatible identifiers so the contract does not need
to change when their analysis plugins are added later (Requirement 21).
Whether a provider is actually supported at runtime is determined by plugin
registration, not by membership in this enum.
"""

from __future__ import annotations

from enum import Enum


class Provider(str, Enum):
    """Recognized cloud provider identifiers."""

    AWS = "aws"
    AZURE = "azure"  # reserved for future support (Requirement 21)
    GCP = "gcp"  # reserved for future support (Requirement 21)
