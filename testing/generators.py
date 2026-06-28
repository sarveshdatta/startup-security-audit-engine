"""Shared Hypothesis strategies (generators) for property-based tests.

Centralizes reusable generators for the shared domain contracts so property
tests stay consistent and concise. Covers severities, providers, cost
indicators, frameworks, and structurally valid findings, plus seeding specs for
the V1.0 user-owned persistence layer and lightweight scaffolding for raw
inputs.

Example:
    >>> from hypothesis import given
    >>> from testing.generators import findings
    >>> @given(findings())
    ... def test_something(finding):
    ...     assert 0 <= finding.severity.rank <= 4
"""

from __future__ import annotations

from typing import Any

from hypothesis import strategies as st

from shared.schemas import (
    ComplianceFramework,
    CostIndicator,
    Finding,
    Provider,
    Severity,
)

# Categories the rule engine assigns to findings in the MVP (Requirement 5.2).
_FINDING_CATEGORIES = [
    "iam",
    "network",
    "secrets",
    "cloud-misconfiguration",
]

# MVP input types (Requirement 3.1, MVP scope).
_MVP_INPUT_TYPES = [
    "terraform",
    "cloudformation",
    "iam",
    "security_group",
    "vpc",
    "github_url",
]


# --- Primitive / identifier strategies ---------------------------------------
def identifiers() -> st.SearchStrategy[str]:
    """Non-empty, reasonably bounded identifier-like strings."""
    return st.text(min_size=1, max_size=64)


def severities() -> st.SearchStrategy[Severity]:
    """Any :class:`Severity` value."""
    return st.sampled_from(list(Severity))


def providers() -> st.SearchStrategy[Provider]:
    """Any :class:`Provider` value."""
    return st.sampled_from(list(Provider))


def cost_indicators() -> st.SearchStrategy[CostIndicator]:
    """Any :class:`CostIndicator` value."""
    return st.sampled_from(list(CostIndicator))


def frameworks() -> st.SearchStrategy[ComplianceFramework]:
    """Any :class:`ComplianceFramework` value."""
    return st.sampled_from(list(ComplianceFramework))


# --- Domain object strategies ------------------------------------------------
def findings(
    *,
    provider: Provider | None = None,
    severity: Severity | None = None,
) -> st.SearchStrategy[Finding]:
    """Generate a structurally valid :class:`Finding`.

    Pin ``provider`` and/or ``severity`` to constrain those fields for targeted
    tests; leave them as ``None`` to draw freely.
    """
    evidence: st.SearchStrategy[dict[str, Any]] = st.dictionaries(
        keys=st.text(max_size=16),
        values=st.text(max_size=64),
        max_size=5,
    )
    return st.builds(
        Finding,
        id=identifiers(),
        audit_id=identifiers(),
        category=st.sampled_from(_FINDING_CATEGORIES),
        severity=st.just(severity) if severity is not None else severities(),
        resource_id=identifiers(),
        provider=st.just(provider) if provider is not None else providers(),
        evidence=evidence,
        remediation_ref=st.none() | identifiers(),
        resolved=st.booleans(),
    )


# --- Scaffolding for contracts that arrive in later milestones ---------------
def raw_inputs() -> st.SearchStrategy[dict[str, Any]]:
    """Raw submitted-input scaffold.

    The full normalized input contract arrives with the parser milestone; this
    produces minimally shaped input descriptors for earlier tests.
    """
    return st.fixed_dictionaries(
        {
            "type": st.sampled_from(_MVP_INPUT_TYPES),
            "provider": providers().map(lambda p: p.value),
            "content": st.text(max_size=128),
        }
    )


# --- Invalid-upload-input specs (Property 6: invalid-input rejection) --------
# These produce provider-neutral *specifications* of inputs that are guaranteed
# to fail upload validation (Req 3.3/3.4/3.5). Backend tests construct an
# ``UploadInput`` from each dict and assert it is rejected with an
# input-identifying reason, without coupling this shared module to the backend
# DTO. Each subgenerator guarantees invalidity by construction for the supplied
# ``max_size_bytes``.

# Content types are every MVP input type except the GitHub URL form.
_CONTENT_INPUT_TYPES = [t for t in _MVP_INPUT_TYPES if t != "github_url"]


def _filenames() -> st.SearchStrategy[str | None]:
    """Optional client-supplied filename used to identify an input."""
    return st.none() | st.text(
        alphabet=st.characters(min_codepoint=97, max_codepoint=122),
        min_size=1,
        max_size=20,
    )


def _oversize_inputs(max_size_bytes: int) -> st.SearchStrategy[dict[str, Any]]:
    """Content-type inputs whose body exceeds ``max_size_bytes`` (Req 3.4)."""
    # ASCII letters are one byte each, so a string longer than the byte limit is
    # guaranteed oversize regardless of its (otherwise irrelevant) syntax.
    oversize_text = st.text(
        alphabet=st.characters(min_codepoint=97, max_codepoint=122),
        min_size=max_size_bytes + 1,
        max_size=max_size_bytes + 32,
    )
    return st.fixed_dictionaries(
        {
            "input_type": st.sampled_from(_CONTENT_INPUT_TYPES),
            "content": oversize_text,
            "url": st.none(),
            "filename": _filenames(),
        }
    )


def _broken_syntax_inputs() -> st.SearchStrategy[dict[str, Any]]:
    """Content-type inputs whose body is unloadable for their type (Req 3.3)."""
    # A leading "{{{" makes the body invalid JSON (so IAM/Security Group/VPC and
    # JSON CloudFormation all fail) and leaves braces unbalanced (so Terraform
    # fails); restricting the suffix to lowercase letters avoids introducing a
    # closing brace, a top-level "Resources:" key, or any digits.
    broken = st.text(
        alphabet=st.characters(min_codepoint=97, max_codepoint=122),
        max_size=32,
    ).map(lambda suffix: "{{{" + suffix)
    return st.fixed_dictionaries(
        {
            "input_type": st.sampled_from(_CONTENT_INPUT_TYPES),
            "content": broken,
            "url": st.none(),
            "filename": _filenames(),
        }
    )


def _missing_content_inputs() -> st.SearchStrategy[dict[str, Any]]:
    """Content-type inputs with no body supplied."""
    return st.fixed_dictionaries(
        {
            "input_type": st.sampled_from(_CONTENT_INPUT_TYPES),
            "content": st.none(),
            "url": st.none(),
            "filename": _filenames(),
        }
    )


def _bad_github_url_inputs() -> st.SearchStrategy[dict[str, Any]]:
    """GitHub-URL inputs whose URL is missing or not a supported repo URL."""
    bad_url = st.one_of(
        st.none(),
        st.just("https://gitlab.com/owner/repo"),
        st.just("https://github.com/owner"),  # missing repo segment
        st.just("ftp://github.com/owner/repo"),
        st.just("github.com/owner/repo"),  # missing scheme
        st.text(
            alphabet=st.characters(min_codepoint=97, max_codepoint=122),
            min_size=1,
            max_size=24,
        ),  # arbitrary non-URL text
    )
    return st.fixed_dictionaries(
        {
            "input_type": st.just("github_url"),
            "content": st.none(),
            "url": bad_url,
            "filename": _filenames(),
        }
    )


def invalid_upload_inputs(
    *,
    max_size_bytes: int = 1024,
) -> st.SearchStrategy[dict[str, Any]]:
    """A specification of one upload input guaranteed to fail validation.

    Draws from four guaranteed-invalid categories — oversize content, unloadable
    content, missing payload, and bad/missing GitHub URL — covering the
    type/size/URL validation rules (Req 3.3, 3.4, 3.5). Each element is a dict
    ``{"input_type", "content", "url", "filename"}`` that a backend test maps
    onto an ``UploadInput`` and asserts is rejected with an input-identifying
    reason. The ``max_size_bytes`` must match the limit the test validates with
    so the oversize category is genuinely oversize.
    """
    return st.one_of(
        _oversize_inputs(max_size_bytes),
        _broken_syntax_inputs(),
        _missing_content_inputs(),
        _bad_github_url_inputs(),
    )


# --- Persistence-layer seeding specs (V1.0 user-owned model) -----------------
# These produce provider-neutral, dependency-free *specifications* of a
# multi-user data set. Backend tests map them onto the owner-scoped
# repositories to exercise owner isolation (Property 1) and deletion
# unretrievability (Property 7) against a real database, without coupling this
# shared module to any backend ORM type.
def audit_specs(
    *,
    max_findings: int = 4,
    max_artifacts: int = 3,
) -> st.SearchStrategy[dict[str, Any]]:
    """A specification for one audit: child findings and artifacts.

    ``finding_severities`` is a list of :class:`Severity` values (one finding
    each) and ``artifact_types`` is a list of MVP input-type strings.
    """
    return st.fixed_dictionaries(
        {
            "finding_severities": st.lists(severities(), max_size=max_findings),
            "artifact_types": st.lists(
                st.sampled_from(_MVP_INPUT_TYPES), max_size=max_artifacts
            ),
        }
    )


def owner_specs(
    *,
    min_owners: int = 1,
    max_owners: int = 3,
    max_audits: int = 3,
) -> st.SearchStrategy[list[dict[str, Any]]]:
    """A specification for several users (owners), each owning some audits.

    Each element is ``{"email": str, "audits": [audit_spec, ...]}``. Sizes are
    deliberately bounded so property tests that materialize the data set in a
    real database stay fast.
    """
    return st.lists(
        st.fixed_dictionaries(
            {
                "email": _emails(),
                "audits": st.lists(audit_specs(), max_size=max_audits),
            }
        ),
        min_size=min_owners,
        max_size=max_owners,
    )


def _emails() -> st.SearchStrategy[str]:
    """Email-like strings constrained to text PostgreSQL can store.

    PostgreSQL ``text``/``varchar`` columns cannot contain the NUL byte
    (``\\x00``); restricting to printable ASCII keeps generated values valid
    for persistence while still exercising a broad range.
    """
    local = st.text(
        alphabet=st.characters(min_codepoint=97, max_codepoint=122),
        min_size=1,
        max_size=16,
    )
    return local.map(lambda s: f"{s}@example.test")
