"""Database infrastructure: declarative base, engine, and session management.

This package holds the persistence plumbing that the ORM models
(:mod:`app.models`) and the owner-scoped repositories
(:mod:`app.repositories`) build on. It is deliberately separated from the
models and repositories so the composition root (:class:`app.db.session.Database`)
can be wired independently and injected, keeping data access testable and free
of import cycles.
"""

from __future__ import annotations

from .base import Base
from .session import Database

__all__ = ["Base", "Database"]
