"""Normalized input model.

Heterogeneous submitted artifacts (Terraform, CloudFormation, IAM JSON,
Security Group / VPC config, repository metadata) are parsed into this single
canonical, provider-neutral representation. All downstream analysis consumes
the normalized model rather than raw inputs.

The model is designed to round-trip: deserializing a stored normalized
representation and re-serializing it must yield an equivalent model
(Requirement 4.4).

Requirements: 4.1, 4.3, 4.4, 21.3.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .provider import Provider


@dataclass(frozen=True)
class NormalizedResource:
    """A single resource extracted from an input artifact."""

    resource_id: str
    resource_type: str
    provider: Provider
    config: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedIdentity:
    """An identity/permission construct (e.g. an IAM principal or policy)."""

    identity_id: str
    identity_type: str
    provider: Provider
    statements: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class NormalizedNetworkRule:
    """A network exposure rule (e.g. a security group ingress/egress rule)."""

    rule_id: str
    provider: Provider
    direction: str  # "ingress" | "egress"
    protocol: str
    port_range: str
    source: str
    config: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedModel:
    """Canonical representation of one analyzed environment.

    Attributes:
        provider: The provider this model describes (Requirement 21.3).
        resources: Cloud resources discovered in the inputs.
        identities: IAM / identity constructs discovered in the inputs.
        network_rules: Network exposure rules discovered in the inputs.
        metadata: Free-form provenance/context (source input ids, etc.).
    """

    provider: Provider
    resources: tuple[NormalizedResource, ...] = ()
    identities: tuple[NormalizedIdentity, ...] = ()
    network_rules: tuple[NormalizedNetworkRule, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
