"""Base class for owner-scoped repositories.

Every repository is constructed with the SQLAlchemy :class:`~sqlalchemy.orm.Session`
it operates on and the ``owner_id`` of the authenticated caller (the owning
:class:`~app.models.orm.User`'s id). Carrying the owner on the repository —
rather than accepting it as an optional argument per call — makes it
structurally impossible to issue a query that forgets its owner scope: there is
no method that does not have an owner to filter by.

This application-level scoping is the sole isolation mechanism in V1.0 (Req 2.2,
2.3); there is no Row-Level Security (see ADR 0003).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session


def _coerce_owner_id(owner_id: uuid.UUID | str) -> uuid.UUID:
    """Coerce an owner id to :class:`uuid.UUID`, validating string input.

    Converting once at the repository boundary keeps the rest of the data layer
    strongly typed and rejects malformed identifiers early.

    Raises:
        ValueError: If ``owner_id`` is not a valid UUID.
    """
    if isinstance(owner_id, uuid.UUID):
        return owner_id
    return uuid.UUID(owner_id)


class OwnerScopedRepository:
    """Common base holding the session and the resolved owner id.

    Args:
        session: An open session.
        owner_id: The authenticated caller's user id.
    """

    def __init__(self, session: Session, owner_id: uuid.UUID | str) -> None:
        self._session = session
        self._owner_id: uuid.UUID = _coerce_owner_id(owner_id)

    @property
    def owner_id(self) -> uuid.UUID:
        """The owner every operation on this repository is scoped to."""
        return self._owner_id
