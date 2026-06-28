"""Unit tests for unauthenticated denial and session lifecycle (Task 2.1).

Covers:
- Bearer-token extraction.
- ``require_session`` denying anonymous/invalid requests (Requirement 1.3).
- ``sign_out`` terminating the active session (Requirement 1.4).

Validates: Requirements 1.3, 1.4.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.adapters.cognito import CognitoSessionTerminator
from app.core.security import (
    AuthConfig,
    AuthenticationError,
    JwtValidator,
    extract_bearer_token,
)
from app.services.auth_service import AuthService

ISSUER = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_example"
AUDIENCE = "client-app-123"
KID = "test-key-1"

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PRIVATE_PEM = _PRIVATE_KEY.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
).decode()
_PUBLIC_PEM = (
    _PRIVATE_KEY.public_key()
    .public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    .decode()
)


class _StaticKeyResolver:
    def get_key(self, kid: str) -> Any:
        if kid != KID:
            raise KeyError(kid)
        return _PUBLIC_PEM


def _valid_token() -> str:
    now = dt.datetime.now(tz=dt.UTC)
    return jwt.encode(
        {
            "sub": "user-1",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + dt.timedelta(seconds=3600),
            "email": "founder@example.com",
        },
        _PRIVATE_PEM,
        algorithm="RS256",
        headers={"kid": KID},
    )


def _service(terminator: Any = None) -> AuthService:
    validator = JwtValidator(
        _StaticKeyResolver(), AuthConfig(issuer=ISSUER, audience=AUDIENCE)
    )
    return AuthService(validator, session_terminator=terminator)


# --- Bearer extraction -------------------------------------------------------


def test_extract_bearer_token_variants() -> None:
    assert extract_bearer_token("Bearer abc.def.ghi") == "abc.def.ghi"
    assert extract_bearer_token("bearer abc") == "abc"  # case-insensitive scheme
    assert extract_bearer_token("Bearer    spaced") == "spaced"
    assert extract_bearer_token(None) is None
    assert extract_bearer_token("") is None
    assert extract_bearer_token("Basic Zm9v") is None
    assert extract_bearer_token("Bearer") is None
    assert extract_bearer_token("Bearer ") is None


# --- Unauthenticated denial (Requirement 1.4) --------------------------------


def test_require_session_denies_missing_header() -> None:
    with pytest.raises(AuthenticationError):
        _service().require_session(None)


def test_require_session_denies_empty_header() -> None:
    with pytest.raises(AuthenticationError):
        _service().require_session("")


def test_require_session_denies_non_bearer_scheme() -> None:
    with pytest.raises(AuthenticationError):
        _service().require_session("Basic dXNlcjpwYXNz")


def test_require_session_denies_invalid_token() -> None:
    with pytest.raises(AuthenticationError):
        _service().require_session("Bearer not-a-jwt")


def test_require_session_allows_valid_token() -> None:
    ctx = _service().require_session(f"Bearer {_valid_token()}")
    assert ctx.user_id == "user-1"
    assert ctx.email == "founder@example.com"


# --- Sign-out (Requirement 1.5) ----------------------------------------------


class _FakeTerminator:
    def __init__(self) -> None:
        self.terminated: list[str] = []

    def terminate(self, access_token: str) -> None:
        self.terminated.append(access_token)


def test_sign_out_terminates_session() -> None:
    terminator = _FakeTerminator()
    _service(terminator).sign_out("access-token-xyz")
    assert terminator.terminated == ["access-token-xyz"]


def test_sign_out_requires_access_token() -> None:
    with pytest.raises(AuthenticationError):
        _service(_FakeTerminator()).sign_out("")


def test_sign_out_without_terminator_raises() -> None:
    with pytest.raises(RuntimeError):
        _service().sign_out("access-token-xyz")


# --- Cognito session terminator adapter --------------------------------------


def test_cognito_session_terminator_calls_global_sign_out() -> None:
    class _FakeIdpClient:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def global_sign_out(self, **kwargs: Any) -> None:
            self.calls.append(kwargs)

    client = _FakeIdpClient()
    CognitoSessionTerminator(client).terminate("access-token-xyz")
    assert client.calls == [{"AccessToken": "access-token-xyz"}]
