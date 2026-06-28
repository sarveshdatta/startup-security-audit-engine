"""Identity contract produced by authentication.

:class:`AuthContext` is the neutral identity model of an authenticated
principal. Authentication *produces* it from a validated token, and the rest of
the application *consumes* it to scope data access to the owning user. Placing
it here, rather than in the JWT-specific ``security`` module, keeps the identity
contract independent of the token-validation machinery.

In V1.0 (single-user MVP) the context carries only the user's identity — the
Cognito subject and email. There is no tenant or role model (see ADR 0003);
access control is "the authenticated user may only access audits they own",
enforced at the repository layer via ``owner_id``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthContext:
    """An authenticated principal resolved from a validated token.

    Attributes:
        user_id: The subject identifying the user (Cognito ``sub``). This is the
            value used as an audit's ``owner_id`` for owner-scoped access.
        email: The user's email, if present in the token claims.
    """

    user_id: str
    email: str | None = None
