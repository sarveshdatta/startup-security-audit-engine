"""Alembic migration environment.

Resolves the target database URL at run time (never from source control) and
exposes ``Base.metadata`` as the autogenerate target. The URL is taken, in
order of precedence, from:

1. the ``sqlalchemy.url`` main option set programmatically on the Alembic
   ``Config`` (used by the test suite to point at an ephemeral container), then
2. the ``DATABASE_URL`` environment variable.

The package paths for ``app`` (the backend package) and ``shared`` (the
repo-root contracts) are added to ``sys.path`` so the models import cleanly
regardless of the working directory Alembic is invoked from.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent
for _path in (str(_BACKEND_DIR), str(_REPO_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from app.db.base import Base  # noqa: E402
from app.models import orm  # noqa: E402,F401  (import registers all tables)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_url() -> str:
    """Return the database URL from the Alembic config or the environment."""
    url = config.get_main_option("sqlalchemy.url")
    if url:
        return url
    env_url = os.environ.get("DATABASE_URL")
    if env_url:
        return env_url
    raise RuntimeError(
        "No database URL configured. Set sqlalchemy.url on the Alembic Config "
        "or the DATABASE_URL environment variable."
    )


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without a DB-API connection)."""
    context.configure(
        url=_resolve_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against a live database connection."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _resolve_url()
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
