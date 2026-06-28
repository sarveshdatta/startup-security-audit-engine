"""Authentication primitives: JWT validation and authenticated context.

This module is the trust boundary for all protected operations. It validates
Amazon Cognito-issued JSON Web Tokens (RS256, verified against the Cognito
JWKS) and resolves them into an :class:`AuthContext` carrying the user's
identity (Cognito ``sub`` and email).

Design references:
- Requirement 1.1: a valid token establishes an authenticated session.
- Requirement 1.2: an invalid, expired, or malformed token is rejected with an
  authentication error.

In V1.0 there is no tenant or role model (see ADR 0003); the resolved context
carries only the user identity used for owner-scoped access.

Signing keys are resolved through the :class:`SigningKeyResolver` protocol so
the JWKS source (and its cache) is pluggable: the production resolver
(``app.adapters.cognito``) caches keys in-process, and an alternative resolver
can be substituted later without changing this validator.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import jwt

# AuthContext lives in the neutral identity module so the identity contract
# stays independent of the token-validation machinery. Re-exported here for
# callers that import it alongside the authentication primitives.
from app.core.identity import AuthContext

__all__ = [
    "AuthContext",
    "AuthConfig",
    "AuthenticationError",
    "SigningKeyResolver",
    "SessionTerminator",
    "JwtValidator",
    "extract_bearer_token",
]


class AuthenticationError(Exception):
    """Raised when a token cannot be authenticated.

    Maps to HTTP 401. The message is intentionally generic so it can be
    surfaced to clients without leaking token internals.
    """

    status_code: int = 401

    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class AuthConfig:
    """Configuration for validating Cognito JWTs.

    Attributes:
        issuer: Expected ``iss`` claim (the Cognito user pool issuer URL).
        audience: Expected ``aud`` claim (the Cognito app client id). When
            ``None``, audience verification is skipped.
        algorithms: Permitted signing algorithms. Cognito uses RS256.
        email_claim: Claim name holding the user's email.
    """

    issuer: str
    audience: str | None = None
    algorithms: tuple[str, ...] = ("RS256",)
    email_claim: str = "email"

    def __post_init__(self) -> None:
        # Defense in depth against algorithm-confusion / "alg=none" attacks:
        # refuse to construct a config that permits no algorithms or the
        # unsigned "none" algorithm, regardless of how callers wire it up.
        if not self.algorithms:
            raise ValueError("AuthConfig.algorithms must list at least one algorithm")
        for alg in self.algorithms:
            if alg.strip().lower() == "none":
                raise ValueError("The 'none' algorithm is not permitted")


class SigningKeyResolver(Protocol):
    """Resolves a JWT ``kid`` to a verification key.

    Implementations are responsible for fetching and caching JWKS keys.
    """

    def get_key(self, kid: str) -> Any:
        """Return a key usable by :func:`jwt.decode` for the given key id.

        Raises:
            Exception: if the key id is unknown or cannot be retrieved.
        """
        ...


class SessionTerminator(Protocol):
    """Terminates an authenticated session.

    Implemented by the Cognito adapter (GlobalSignOut). Abstracted as a protocol
    so the session-termination backend is pluggable and testable.
    """

    def terminate(self, access_token: str) -> None:
        """Terminate the session associated with ``access_token``."""
        ...


def extract_bearer_token(authorization_header: str | None) -> str | None:
    """Extract the token from an HTTP ``Authorization: Bearer <token>`` header.

    Returns ``None`` when the header is absent, not a Bearer credential, or
    carries no token. The ``Bearer`` scheme match is case-insensitive per
    RFC 6750.
    """
    if not authorization_header:
        return None
    parts = authorization_header.split(" ", 1)
    if len(parts) != 2:
        return None
    scheme, token = parts
    if scheme.lower() != "bearer":
        return None
    token = token.strip()
    return token or None


class JwtValidator:
    """Validates Cognito JWTs and resolves them to an :class:`AuthContext`."""

    def __init__(self, key_resolver: SigningKeyResolver, config: AuthConfig) -> None:
        self._key_resolver = key_resolver
        self._config = config

    def validate(self, token: str) -> AuthContext:
        """Validate ``token`` and return the resolved :class:`AuthContext`.

        Verifies the signature against the JWKS-resolved key, plus the
        ``exp``/``iat`` lifetimes, ``iss``, and (when configured) ``aud``.

        Raises:
            AuthenticationError: if the token is malformed, has an unknown
                signing key, fails signature/claim verification, or is missing
                required claims.
        """
        if not token or not isinstance(token, str):
            raise AuthenticationError("Missing authentication token")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Malformed authentication token") from exc

        kid = header.get("kid")
        if not kid:
            raise AuthenticationError("Authentication token missing key id")

        try:
            key = self._key_resolver.get_key(kid)
        except Exception as exc:  # unknown kid or JWKS retrieval failure
            raise AuthenticationError("Unable to resolve token signing key") from exc

        # Defense in depth: never hand a missing key to the decoder, which
        # could otherwise be coerced into skipping signature verification.
        if key is None:
            raise AuthenticationError("Unable to resolve token signing key")

        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                key=key,
                algorithms=list(self._config.algorithms),
                audience=self._config.audience,
                issuer=self._config.issuer,
                options={
                    "require": ["exp", "iat", "sub"],
                    "verify_aud": self._config.audience is not None,
                },
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid authentication token") from exc

        return self._build_context(claims)

    def _build_context(self, claims: Mapping[str, Any]) -> AuthContext:
        sub = claims.get("sub")
        if not sub:
            raise AuthenticationError("Authentication token missing subject")

        email_value = claims.get(self._config.email_claim)

        return AuthContext(
            user_id=str(sub),
            email=str(email_value) if email_value else None,
        )
