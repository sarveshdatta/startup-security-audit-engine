"""Generic OIDC JWKS signing-key resolver.

Provider-agnostic resolution of JWT signing keys from any JWKS endpoint, with
in-process caching. The :class:`~app.core.security.JwtValidator` uses this
regardless of identity provider; provider-specific adapters (e.g. Cognito) only
need to supply the JWKS URI and a matching ``AuthConfig`` (issuer, audience,
claim names, algorithms).

This is what lets the platform support additional identity providers — OIDC,
Azure AD, Okta — without changing the authentication API: construct a
``JwksKeyResolver`` for the provider's JWKS endpoint and pair it with an
``AuthConfig`` for that provider.
"""

from __future__ import annotations

from typing import Any

import jwt


class JwksKeyResolver:
    """Resolve JWT signing keys from any OIDC JWKS endpoint, with caching.

    Implements the :class:`~app.core.security.SigningKeyResolver` protocol.
    """

    def __init__(
        self,
        jwks_uri: str,
        *,
        cache_lifespan_seconds: int = 300,
        max_cached_keys: int = 16,
    ) -> None:
        self._client = jwt.PyJWKClient(
            jwks_uri,
            cache_keys=True,
            max_cached_keys=max_cached_keys,
            lifespan=cache_lifespan_seconds,
        )

    def get_key(self, kid: str) -> Any:
        """Return the verification key for ``kid`` from the (cached) JWKS."""
        return self._client.get_signing_key(kid).key
