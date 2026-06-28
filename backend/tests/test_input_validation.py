"""Unit tests for the input validators (Task 3.1).

Covers valid examples for every MVP input type, malformed content per type,
oversize inputs, bad/missing GitHub URLs, missing payloads, and the
input-identifying error reporting (Req 3.1, 3.3, 3.4, 3.5).
"""

from __future__ import annotations

import pytest

from app.models.enums import InputType
from app.models.schemas import UploadInput
from app.services.input_validation import (
    ValidationErrorCode,
    validate_input,
    validate_inputs,
)

_VALID_CONTENT: dict[InputType, str] = {
    InputType.TERRAFORM: ('resource "aws_s3_bucket" "b" {\n  bucket = "example"\n}\n'),
    InputType.CLOUDFORMATION: '{"Resources": {"Bucket": {"Type": "AWS::S3::Bucket"}}}',
    InputType.IAM: (
        '{"Version": "2012-10-17", "Statement": '
        '[{"Effect": "Allow", "Action": "s3:GetObject", "Resource": "*"}]}'
    ),
    InputType.SECURITY_GROUP: '{"GroupId": "sg-1", "IpPermissions": []}',
    InputType.VPC: '{"VpcId": "vpc-1", "CidrBlock": "10.0.0.0/16"}',
}


@pytest.mark.parametrize("input_type", list(_VALID_CONTENT))
def test_valid_content_per_type(input_type: InputType) -> None:
    result = validate_input(
        UploadInput(input_type=input_type, content=_VALID_CONTENT[input_type])
    )
    assert result.valid is True
    assert result.error_code is None
    assert result.reason is None


def test_valid_cloudformation_yaml() -> None:
    yaml_template = "Resources:\n  Bucket:\n    Type: AWS::S3::Bucket\n"
    result = validate_input(
        UploadInput(input_type=InputType.CLOUDFORMATION, content=yaml_template)
    )
    assert result.valid is True


def test_valid_terraform_json_form() -> None:
    result = validate_input(
        UploadInput(
            input_type=InputType.TERRAFORM,
            content='{"resource": {"aws_s3_bucket": {"b": {}}}}',
        )
    )
    assert result.valid is True


def test_valid_github_url() -> None:
    result = validate_input(
        UploadInput(
            input_type=InputType.GITHUB_URL,
            url="https://github.com/owner/repo",
        )
    )
    assert result.valid is True


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/repo",
        "https://github.com/owner/repo/",
        "https://github.com/owner/repo.git",
        "https://github.com/My-Org/my_repo.name",
    ],
)
def test_accepted_github_url_forms(url: str) -> None:
    assert validate_input(UploadInput(input_type=InputType.GITHUB_URL, url=url)).valid


@pytest.mark.parametrize(
    "url",
    [
        "https://gitlab.com/owner/repo",
        "https://github.com/owner",
        "ftp://github.com/owner/repo",
        "github.com/owner/repo",
        "not a url at all",
        "https://github.com/owner/repo/extra",
    ],
)
def test_rejected_github_url_forms(url: str) -> None:
    result = validate_input(UploadInput(input_type=InputType.GITHUB_URL, url=url))
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.INVALID_GITHUB_URL


def test_missing_github_url() -> None:
    result = validate_input(UploadInput(input_type=InputType.GITHUB_URL))
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.MISSING_URL


@pytest.mark.parametrize(
    ("input_type", "content"),
    [
        (InputType.TERRAFORM, "resource {{{ unbalanced"),
        (InputType.CLOUDFORMATION, "just some prose, no resources"),
        (InputType.CLOUDFORMATION, '{"NotResources": {}}'),
        (InputType.IAM, "not json"),
        (InputType.IAM, '{"Version": "2012-10-17"}'),  # missing Statement
        (InputType.SECURITY_GROUP, "not json"),
        (InputType.VPC, "}{ broken"),
    ],
)
def test_invalid_content_per_type(input_type: InputType, content: str) -> None:
    result = validate_input(UploadInput(input_type=input_type, content=content))
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.INVALID_SYNTAX
    assert result.reason


def test_missing_content() -> None:
    result = validate_input(UploadInput(input_type=InputType.IAM))
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.MISSING_CONTENT


def test_empty_content_is_rejected() -> None:
    result = validate_input(UploadInput(input_type=InputType.IAM, content="   \n  "))
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.INVALID_SYNTAX


def test_oversize_content_states_the_max() -> None:
    result = validate_input(
        UploadInput(input_type=InputType.VPC, content="x" * 200),
        max_size_bytes=100,
    )
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.SIZE_LIMIT_EXCEEDED
    # The error states the maximum allowed size (Req 3.4).
    assert "100" in result.reason  # type: ignore[operator]


def test_oversize_github_url() -> None:
    long_repo = "a" * 50
    result = validate_input(
        UploadInput(
            input_type=InputType.GITHUB_URL,
            url=f"https://github.com/owner/{long_repo}",
        ),
        max_size_bytes=20,
    )
    assert result.valid is False
    assert result.error_code is ValidationErrorCode.SIZE_LIMIT_EXCEEDED


def test_identifier_prefers_filename_then_url_then_index() -> None:
    by_filename = validate_input(
        UploadInput(input_type=InputType.IAM, filename="policy.json"),
        index=3,
    )
    assert by_filename.identifier == "policy.json"

    by_url = validate_input(
        UploadInput(input_type=InputType.GITHUB_URL, url="bad-url"),
        index=3,
    )
    assert by_url.identifier == "bad-url"

    by_index = validate_input(UploadInput(input_type=InputType.IAM), index=3)
    assert by_index.identifier == "input #3"


def test_message_identifies_input_and_reason() -> None:
    result = validate_input(
        UploadInput(input_type=InputType.IAM, content="not json", filename="p.json")
    )
    assert "p.json" in result.message
    assert result.reason in result.message  # type: ignore[operator]


def test_validate_inputs_reports_one_result_per_input_in_order() -> None:
    inputs = [
        UploadInput(input_type=InputType.GITHUB_URL, url="https://github.com/o/r"),
        UploadInput(input_type=InputType.IAM, content="not json"),
        UploadInput(input_type=InputType.VPC, content='{"VpcId": "vpc-1"}'),
    ]
    results = validate_inputs(inputs)
    assert [r.valid for r in results] == [True, False, True]
