"""
migrations/env.py
------------------
Alembic environment configuration.

- Reads DATABASE_URL from the environment (never hardcoded).
- Uses SQLAlchemy metadata from models/ for autogenerate support.
- Runs in both "offline" (SQL output only) and "online" (live DB) modes.
- Sets compare_type=True so column type changes are detected in autogenerate.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Import all models so their metadata is registered on Base.
# New models must be imported here to appear in autogenerate.
from models.base import Base
import models.products_master        # noqa: F401
import models.weekly_snapshots        # noqa: F401
import models.product_variants       # noqa: F401
import models.delisted_products_log  # noqa: F401
import models.scraping_logs          # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise EnvironmentError(
            "DATABASE_URL environment variable is not set. "
            "Export it or add it to your .env file before running migrations."
        )
    return url


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    Generates SQL to stdout without connecting to a live database.
    Useful for reviewing migrations before applying them.

    Usage:
        DATABASE_URL=postgresql://... alembic upgrade head --sql
    """
    url = _get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode against a live database.

    Usage:
        DATABASE_URL=postgresql://... alembic upgrade head
    """
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _get_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,   # No pooling in migration context
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
