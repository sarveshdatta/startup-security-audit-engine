"""Unit tests for the Cognito adapter helpers (no network).

Confirms Cognito URL construction and that the Cognito resolver is a thin
specialization of the provider-neutral JWKS resolver, demonstrating that JWT
validation is identity-provider-agnostic.
"""

from __future__ import annotations

from app.adapters.cognito import (
    CognitoJwksKeyResolver,
    cognito_issuer,
    cognito_jwks_uri,
)
from app.adapters.jwks import JwksKeyResolver


def test_cognito_issuer_url() -> None:
    assert (
        cognito_issuer("us-east-1", "us-east-1_abc")
        == "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_abc"
    )


def test_cognito_jwks_uri() -> None:
    assert cognito_jwks_uri("eu-west-2", "eu-west-2_xyz") == (
        "https://cognito-idp.eu-west-2.amazonaws.com/eu-west-2_xyz/.well-known/jwks.json"
    )


def test_cognito_resolver_is_generic_jwks_resolver() -> None:
    # Construction does not perform any network I/O (keys are fetched lazily).
    resolver = CognitoJwksKeyResolver.for_user_pool("us-east-1", "us-east-1_abc")
    assert isinstance(resolver, JwksKeyResolver)
