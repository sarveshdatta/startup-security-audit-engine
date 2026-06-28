"""Engine and session factory.

:class:`Database` is the persistence composition root: it owns the SQLAlchemy
:class:`~sqlalchemy.engine.Engine` and a configured ``sessionmaker``, and hands
out sessions. It is constructed once at application start-up and injected into
the service/repository layer, so nothing below it needs to know how the engine
was built (clean architecture / dependency inversion).

Access control
--------------
V1.0 is a single-user MVP (see ADR 0003): there is no tenant model and no
Row-Level Security. Ownership is enforced at the application layer — every
repository filters by the authenticated user's ``owner_id`` — so a plain,
unscoped :meth:`Database.session` is the only session type needed.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


class Database:
    """Owns the engine and session factory and yields sessions.

    Args:
        url: A SQLAlchemy database URL. For PostgreSQL via psycopg v3 use the
            ``postgresql+psycopg://`` scheme.
        echo: When ``True``, emit SQL to the logger (useful in development).
        engine: An already-constructed engine to use instead of building one
            from ``url``. Primarily a test seam.
    """

    def __init__(
        self,
        url: str | None = None,
        *,
        echo: bool = False,
        engine: Engine | None = None,
    ) -> None:
        if engine is not None:
            self._engine = engine
        elif url is not None:
            self._engine = create_engine(
                url, echo=echo, future=True, pool_pre_ping=True
            )
        else:  # pragma: no cover - defensive guard
            raise ValueError("Database requires either a url or an engine")
        self._session_factory = sessionmaker(
            bind=self._engine, expire_on_commit=False, future=True
        )

    @property
    def engine(self) -> Engine:
        """The underlying SQLAlchemy engine."""
        return self._engine

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a session, committing on success and rolling back on error.

        This is the session every owner-scoped repository operation runs within.
        On success the transaction commits; on error it rolls back; the session
        is always closed.
        """
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        """Dispose of the engine's connection pool."""
        self._engine.dispose()
