"""Amazon Cognito adapter: Cognito-specific helpers over the generic auth core.

Provides Cognito issuer/JWKS URL helpers, a Cognito-flavored JWKS resolver
(a thin specialization of the provider-neutral
:class:`~app.adapters.jwks.JwksKeyResolver`), and a session terminator backed
by Cognito GlobalSignOut.

JWT *validation* itself is provider-agnostic (see
:class:`~app.core.security.JwtValidator`); only the JWKS URI, issuer, and claim
configuration are Cognito-specific. Supporting another identity provider means
supplying that provider's ``JwksKeyResolver`` and ``AuthConfig`` — no change to
the authentication API.
"""

from __future__ import annotations

from typing import Any

from app.adapters.jwks import JwksKeyResolver


def cognito_issuer(region: str, user_pool_id: str) -> str:
    """Return the Cognito issuer URL for a user pool."""
    return f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"


def cognito_jwks_uri(region: str, user_pool_id: str) -> str:
    """Return the JWKS document URL for a user pool."""
    return f"{cognito_issuer(region, user_pool_id)}/.well-known/jwks.json"


class CognitoJwksKeyResolver(JwksKeyResolver):
    """A :class:`JwksKeyResolver` with a convenience builder for Cognito pools.

    Inherits generic JWKS resolution/caching; adds only Cognito URI knowledge.
    """

    @classmethod
    def for_user_pool(
        cls,
        region: str,
        user_pool_id: str,
        *,
        cache_lifespan_seconds: int = 300,
    ) -> CognitoJwksKeyResolver:
        """Build a resolver for a specific Cognito region and user pool."""
        return cls(
            cognito_jwks_uri(region, user_pool_id),
            cache_lifespan_seconds=cache_lifespan_seconds,
        )


class CognitoSessionTerminator:
    """Terminates a Cognito session via the GlobalSignOut API.

    GlobalSignOut revokes the user's refresh tokens, so the session cannot be
    renewed. Already-issued access tokens remain valid until they expire, which
    is consistent with stateless JWT authentication.

    The Cognito Identity Provider client is injected (duck-typed) so this
    adapter carries no hard SDK dependency at this stage; the concrete boto3
    client is wired in when the infrastructure/adapters are provisioned.
    """

    def __init__(self, idp_client: Any) -> None:
        self._client = idp_client

    def terminate(self, access_token: str) -> None:
        """Revoke the session associated with ``access_token``."""
        self._client.global_sign_out(AccessToken=access_token)
