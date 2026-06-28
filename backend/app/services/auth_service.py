"""Authentication service.

Service layer over the authentication primitives in
:mod:`app.core.security`. Provides:

- ``authenticate`` / ``require_session``: establish an authenticated session
  from a bearer token, denying anonymous or invalid requests (Requirements
  1.1, 1.2, 1.3).
- ``sign_out``: terminate the active session (Requirement 1.4).

In V1.0 there is no authorization layer (no roles) and no MFA policy (see
ADR 0003); authentication resolves the user's identity and access control is
enforced by owner-scoping at the repository layer.
"""

from __future__ import annotations

from app.core.security import (
    AuthContext,
    AuthenticationError,
    JwtValidator,
    SessionTerminator,
    extract_bearer_token,
)


class AuthService:
    """Resolves bearer tokens into authenticated contexts and ends sessions."""

    def __init__(
        self,
        validator: JwtValidator,
        session_terminator: SessionTerminator | None = None,
    ) -> None:
        self._validator = validator
        self._session_terminator = session_terminator

    def authenticate(self, token: str) -> AuthContext:
        """Validate ``token`` and establish the authenticated session.

        Validates the token into an :class:`AuthContext` carrying the user's
        identity (Requirement 1.1).

        Raises:
            AuthenticationError: if the token is missing, malformed, expired,
                or otherwise fails verification.
        """
        return self._validator.validate(token)

    def require_session(self, authorization_header: str | None) -> AuthContext:
        """Resolve the authenticated session from an Authorization header.

        Denies anonymous or invalid requests by raising
        :class:`AuthenticationError` (surfaced as HTTP 401), which is how
        protected audit-data access is refused while unauthenticated
        (Requirement 1.3).

        Raises:
            AuthenticationError: if no bearer token is present or the token is
                invalid.
        """
        token = extract_bearer_token(authorization_header)
        if token is None:
            raise AuthenticationError("Authentication required")
        return self.authenticate(token)

    def sign_out(self, access_token: str) -> None:
        """Terminate the active session (Requirement 1.4).

        Delegates to the configured :class:`SessionTerminator` (Cognito
        GlobalSignOut), which revokes the user's refresh tokens so the session
        cannot be renewed.

        Raises:
            AuthenticationError: if no access token is supplied.
            RuntimeError: if no session terminator was configured.
        """
        if not access_token:
            raise AuthenticationError("Missing access token for sign-out")
        if self._session_terminator is None:
            raise RuntimeError("No session terminator configured for sign-out")
        self._session_terminator.terminate(access_token)
