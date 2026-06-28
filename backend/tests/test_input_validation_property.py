"""Property-based test for invalid-input rejection (Task 3.4).

Feature: startup-security-audit-engine, Property 6: Invalid inputs are rejected
with a descriptive, input-identifying error.

For any input that fails type, size, or GitHub-URL validation, the validator
reports a rejection that identifies the specific input and gives a reason.

**Validates: Requirements 3.3, 3.4, 3.5**
"""

from __future__ import annotations

from typing import Any

from hypothesis import given
from testing.generators import invalid_upload_inputs

from app.models.schemas import UploadInput
from app.services.input_validation import validate_input

# A small limit so the oversize category stays cheap to generate while still
# exercising the size-limit rule (Req 3.4). The generator must use the same
# value so its oversize inputs are genuinely oversize.
_MAX_SIZE_BYTES = 1024


@given(spec=invalid_upload_inputs(max_size_bytes=_MAX_SIZE_BYTES))
def test_invalid_inputs_are_rejected_with_identifying_error(
    spec: dict[str, Any],
) -> None:
    an_input = UploadInput(**spec)
    index = 7  # an arbitrary position, used only for the fallback identifier

    result = validate_input(an_input, max_size_bytes=_MAX_SIZE_BYTES, index=index)

    # The input is rejected with a classified, non-empty reason.
    assert result.valid is False
    assert result.error_code is not None
    assert result.reason

    # The rejection identifies the specific input: by filename when supplied,
    # otherwise by URL (GitHub inputs), otherwise by position.
    if an_input.filename:
        assert result.identifier == an_input.filename
    elif an_input.url:
        assert result.identifier == an_input.url
    else:
        assert result.identifier == f"input #{index}"

    # The composed message carries both the identifier and the reason so the
    # caller can surface which input failed and why (Req 3.3).
    assert result.identifier in result.message
    assert result.reason in result.message
