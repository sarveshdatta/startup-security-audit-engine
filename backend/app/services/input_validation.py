"""Input validation for uploaded AWS configuration artifacts (Task 3.1).

Validates a submitted :class:`~app.models.schemas.UploadInput` against its
declared :class:`~app.models.enums.InputType`: that file-based content is
syntactically loadable for its type (pragmatic, format-appropriate checks for
Terraform/CloudFormation/IAM/Security Group/VPC) and that a GitHub repository
URL matches a supported repository URL format. A configurable maximum size is
enforced, and every rejection is reported as a descriptive, input-identifying
:class:`ValidationResult` (Req 3.3, 3.4, 3.5).

Design notes
------------
- Validation never raises for ordinary "this input is invalid" outcomes; it
  returns a typed :class:`ValidationResult` so the Upload_Service can collect
  per-input errors and still proceed with the valid inputs (Req 3.3). This
  mirrors the repository layer's "return ``None`` rather than raise" style for
  expected, caller-handled outcomes.
- Type-specific checks are intentionally pragmatic minimal "is this loadable?"
  checks rather than full parsers; full normalization arrives with the Parser
  milestone (Req 4). The goal here is to reject obviously-wrong inputs early
  with a clear reason.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from ..models.enums import InputType
from ..models.schemas import UploadInput

__all__ = [
    "DEFAULT_MAX_INPUT_SIZE_BYTES",
    "ValidationErrorCode",
    "ValidationResult",
    "validate_input",
    "validate_inputs",
]

# Default maximum accepted input size. Callers may override per invocation, so
# the limit is configurable (Req 3.4) without code changes.
DEFAULT_MAX_INPUT_SIZE_BYTES = 5 * 1024 * 1024  # 5 MiB

# A supported GitHub repository URL: https://github.com/<owner>/<repo> with an
# optional trailing slash and optional ``.git`` suffix on the repo segment
# (Req 3.5). Exactly two path segments; anything else is rejected.
_GITHUB_URL_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$")

# A top-level ``Resources:`` mapping key, the one section every CloudFormation
# template must declare. Used for the YAML branch of the CloudFormation check.
_CFN_RESOURCES_YAML_RE = re.compile(r"(?m)^Resources\s*:")


class ValidationErrorCode(str, Enum):
    """Machine-readable classification of why an input was rejected."""

    MISSING_CONTENT = "missing_content"
    MISSING_URL = "missing_url"
    SIZE_LIMIT_EXCEEDED = "size_limit_exceeded"
    INVALID_SYNTAX = "invalid_syntax"
    INVALID_GITHUB_URL = "invalid_github_url"
    UNSUPPORTED_TYPE = "unsupported_type"


@dataclass(frozen=True)
class ValidationResult:
    """The outcome of validating one input.

    Attributes:
        input_type: The declared type that was validated against.
        identifier: A human-meaningful handle for the input (its filename, the
            URL, or a positional ``input #N`` fallback) so an error points at a
            specific input (Req 3.3).
        valid: ``True`` when the input passed all checks.
        error_code: The classification of the failure, or ``None`` when valid.
        reason: A descriptive human-readable reason for rejection, or ``None``
            when valid.
    """

    input_type: InputType
    identifier: str
    valid: bool
    error_code: ValidationErrorCode | None = None
    reason: str | None = None

    @property
    def message(self) -> str:
        """A descriptive, input-identifying message for a rejected input.

        Combines the input identifier and the reason so callers and clients can
        surface exactly which input failed and why (Req 3.3). For a valid
        result this simply states the input is valid.
        """
        if self.valid:
            return f"Input '{self.identifier}' ({self.input_type.value}): valid"
        return (
            f"Input '{self.identifier}' ({self.input_type.value}): "
            f"{self.reason or 'invalid'}"
        )


def describe_input(an_input: UploadInput, index: int | None = None) -> str:
    """Return a human-meaningful identifier for an input.

    Prefers a client-supplied ``filename``, then a ``url``, then a positional
    ``input #N`` fallback so every error can name the input it concerns.
    """
    if an_input.filename:
        return an_input.filename
    if an_input.url:
        return an_input.url
    if index is not None:
        return f"input #{index}"
    return f"{an_input.input_type.value} input"


def validate_input(
    an_input: UploadInput,
    *,
    max_size_bytes: int = DEFAULT_MAX_INPUT_SIZE_BYTES,
    index: int | None = None,
) -> ValidationResult:
    """Validate one uploaded input against its declared type and size limit.

    Order of checks: payload presence, size limit, then type-specific syntax.
    A failing check short-circuits with the most relevant reason.

    Args:
        an_input: The input to validate.
        max_size_bytes: The maximum accepted payload size in bytes (Req 3.4).
        index: Optional position used to identify the input when it has no
            filename or URL.

    Returns:
        A :class:`ValidationResult` describing the outcome; never raises for an
        invalid input.
    """
    identifier = describe_input(an_input, index)

    def reject(code: ValidationErrorCode, reason: str) -> ValidationResult:
        return ValidationResult(
            input_type=an_input.input_type,
            identifier=identifier,
            valid=False,
            error_code=code,
            reason=reason,
        )

    def accept() -> ValidationResult:
        return ValidationResult(
            input_type=an_input.input_type, identifier=identifier, valid=True
        )

    if an_input.input_type is InputType.GITHUB_URL:
        url = an_input.url
        if url is None:
            return reject(
                ValidationErrorCode.MISSING_URL,
                "no repository URL supplied for a github_url input",
            )
        oversize = _size_error(url, max_size_bytes)
        if oversize is not None:
            return reject(ValidationErrorCode.SIZE_LIMIT_EXCEEDED, oversize)
        if _GITHUB_URL_RE.match(url) is None:
            return reject(
                ValidationErrorCode.INVALID_GITHUB_URL,
                "not a supported GitHub repository URL "
                "(expected https://github.com/<owner>/<repo>)",
            )
        return accept()

    content = an_input.content
    if content is None:
        return reject(
            ValidationErrorCode.MISSING_CONTENT,
            f"no content supplied for a {an_input.input_type.value} input",
        )

    oversize = _size_error(content, max_size_bytes)
    if oversize is not None:
        return reject(ValidationErrorCode.SIZE_LIMIT_EXCEEDED, oversize)

    syntax_error = _check_content_syntax(an_input.input_type, content)
    if syntax_error is not None:
        return reject(ValidationErrorCode.INVALID_SYNTAX, syntax_error)

    return accept()


def validate_inputs(
    inputs: Sequence[UploadInput],
    *,
    max_size_bytes: int = DEFAULT_MAX_INPUT_SIZE_BYTES,
) -> list[ValidationResult]:
    """Validate a batch of inputs, returning one result per input in order.

    Each input is validated independently so one invalid input never prevents
    the others from being assessed (Req 3.3).
    """
    return [
        validate_input(an_input, max_size_bytes=max_size_bytes, index=index)
        for index, an_input in enumerate(inputs)
    ]


# --- Type-specific syntax checks ---------------------------------------------
def _size_error(payload: str, max_size_bytes: int) -> str | None:
    """Return a size-limit reason when ``payload`` exceeds the max, else None.

    The reason states the maximum allowed size as required by Req 3.4.
    """
    size = len(payload.encode("utf-8"))
    if size > max_size_bytes:
        return (
            f"size {size} bytes exceeds the maximum allowed size of "
            f"{max_size_bytes} bytes"
        )
    return None


def _check_content_syntax(input_type: InputType, content: str) -> str | None:
    """Return a rejection reason for malformed content, or ``None`` if loadable.

    Pragmatic, format-appropriate checks per type (Req 3.1) — not full parsers.
    """
    if not content.strip():
        return "content is empty"

    if input_type is InputType.TERRAFORM:
        return _check_terraform(content)
    if input_type is InputType.CLOUDFORMATION:
        return _check_cloudformation(content)
    if input_type is InputType.IAM:
        return _check_iam(content)
    if input_type in (InputType.SECURITY_GROUP, InputType.VPC):
        return _check_json_document(content)
    # Should be unreachable for MVP types; defensive.
    return f"unsupported input type '{input_type.value}'"  # pragma: no cover


def _check_terraform(content: str) -> str | None:
    """Minimal HCL-ish check: balanced braces and a block or assignment.

    Terraform may also be expressed as JSON (``.tf.json``); a balanced-JSON
    document satisfies the brace check, so both forms are accepted.
    """
    if content.count("{") != content.count("}"):
        return "unbalanced braces; not loadable as Terraform/HCL"
    if "{" not in content and "=" not in content:
        return "no block or assignment found; not loadable as Terraform/HCL"
    return None


def _check_cloudformation(content: str) -> str | None:
    """Accept JSON or YAML CloudFormation that declares a ``Resources`` section."""
    stripped = content.lstrip()
    if stripped.startswith("{"):
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            return f"not valid JSON: {exc.msg}"
        if not isinstance(parsed, dict):
            return "JSON template must be an object"
        if "Resources" not in parsed:
            return "missing required 'Resources' section"
        return None
    # YAML form: require a top-level ``Resources:`` key without taking on a YAML
    # parser dependency (kept pragmatic for the MVP).
    if _CFN_RESOURCES_YAML_RE.search(content) is None:
        return "not valid JSON and missing a top-level 'Resources:' section"
    return None


def _check_iam(content: str) -> str | None:
    """Require a JSON policy document containing a ``Statement`` element."""
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        return f"not a valid IAM policy document (invalid JSON: {exc.msg})"
    if not isinstance(parsed, dict):
        return "IAM policy document must be a JSON object"
    if "Statement" not in parsed:
        return "IAM policy document missing required 'Statement' element"
    return None


def _check_json_document(content: str) -> str | None:
    """Require the content to be a loadable JSON object or array."""
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        return f"not valid JSON: {exc.msg}"
    if not isinstance(parsed, (dict, list)):
        return "expected a JSON object or array"
    return None
