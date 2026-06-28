"""Unit tests for Cognito JWT validation and AuthContext resolution (Task 2.1).

Covers the Definition of Done: a valid token yields an AuthContext, while
invalid, expired, and malformed tokens raise AuthenticationError (401). In V1.0
the resolved context carries only the user identity (user_id, email); there is
no tenant or role model.

Validates: Requirements 1.1, 1.2.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.security import (
    AuthConfig,
    AuthContext,
    AuthenticationError,
    JwtValidator,
)
from app.services.auth_service import AuthService

ISSUER = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_example"
AUDIENCE = "client-app-123"
KID = "test-key-1"

# Generate one RSA keypair for the whole module (signing is expensive).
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

# A second, unrelated key used to forge an invalid signature.
_OTHER_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER_PRIVATE_PEM = _OTHER_PRIVATE_KEY.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
).decode()


class _StaticKeyResolver:
    """Test resolver that returns the known public key for the known kid."""

    def __init__(self, kid: str, public_pem: str) -> None:
        self._kid = kid
        self._public_pem = public_pem

    def get_key(self, kid: str) -> Any:
        if kid != self._kid:
            raise KeyError(f"unknown kid: {kid}")
        return self._public_pem


def _make_token(
    *,
    claims: dict[str, Any] | None = None,
    headers: dict[str, Any] | None = None,
    exp_delta_seconds: int = 3600,
    signing_pem: str = _PRIVATE_PEM,
) -> str:
    now = dt.datetime.now(tz=dt.UTC)
    payload: dict[str, Any] = {
        "sub": "user-1",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + dt.timedelta(seconds=exp_delta_seconds),
        "email": "founder@example.com",
    }
    if claims:
        payload.update(claims)
    return jwt.encode(
        payload,
        signing_pem,
        algorithm="RS256",
        headers={"kid": KID, **(headers or {})},
    )


def _service() -> AuthService:
    config = AuthConfig(issuer=ISSUER, audience=AUDIENCE)
    validator = JwtValidator(_StaticKeyResolver(KID, _PUBLIC_PEM), config)
    return AuthService(validator)


def test_valid_token_resolves_auth_context() -> None:
    ctx = _service().authenticate(_make_token())
    assert isinstance(ctx, AuthContext)
    assert ctx.user_id == "user-1"
    assert ctx.email == "founder@example.com"


def test_token_without_email_resolves_context_with_none_email() -> None:
    ctx = _service().authenticate(_make_token(claims={"email": None}))
    assert ctx.user_id == "user-1"
    assert ctx.email is None


def test_expired_token_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(exp_delta_seconds=-10))


def test_malformed_token_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate("not-a-valid-jwt")


def test_empty_token_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate("")


def test_wrong_issuer_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(claims={"iss": "https://evil.example"}))


def test_wrong_audience_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(claims={"aud": "some-other-client"}))


def test_unknown_kid_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(headers={"kid": "unknown-kid"}))


def test_tampered_signature_raises() -> None:
    # Signed with a different private key than the resolver's public key.
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(signing_pem=_OTHER_PRIVATE_PEM))


def test_missing_subject_claim_raises() -> None:
    with pytest.raises(AuthenticationError):
        _service().authenticate(_make_token(claims={"sub": None}))


def test_missing_kid_header_raises() -> None:
    # Encode without a kid header.
    now = dt.datetime.now(tz=dt.UTC)
    token = jwt.encode(
        {
            "sub": "user-1",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + dt.timedelta(seconds=3600),
        },
        _PRIVATE_PEM,
        algorithm="RS256",
    )
    with pytest.raises(AuthenticationError):
        _service().authenticate(token)


# --- Security hardening tests (security review of Task 2.1) ------------------


def test_hs256_token_rejected_algorithm_confusion() -> None:
    # Forge an HS256 token (a symmetric-algorithm token). A validator
    # restricted to RS256 must reject it on the algorithm alone, defeating the
    # classic RS256->HS256 algorithm-confusion attack.
    now = dt.datetime.now(tz=dt.UTC)
    forged = jwt.encode(
        {
            "sub": "user-1",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + dt.timedelta(seconds=3600),
        },
        "attacker-chosen-secret-padding-0123456789",
        algorithm="HS256",
        headers={"kid": KID},
    )
    with pytest.raises(AuthenticationError):
        _service().authenticate(forged)


def test_none_algorithm_config_is_rejected() -> None:
    with pytest.raises(ValueError):
        AuthConfig(issuer=ISSUER, algorithms=("none",))
    with pytest.raises(ValueError):
        AuthConfig(issuer=ISSUER, algorithms=("RS256", "None"))


def test_empty_algorithms_config_is_rejected() -> None:
    with pytest.raises(ValueError):
        AuthConfig(issuer=ISSUER, algorithms=())


def test_none_signing_key_is_rejected() -> None:
    class _NoneResolver:
        def get_key(self, kid: str) -> Any:
            return None

    validator = JwtValidator(
        _NoneResolver(), AuthConfig(issuer=ISSUER, audience=AUDIENCE)
    )
    with pytest.raises(AuthenticationError):
        validator.validate(_make_token())
