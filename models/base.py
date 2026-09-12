"""
models/base.py
--------------
SQLAlchemy 2.0 declarative base and engine factory.

Usage:
    from models.base import Base, engine_factory
    engine = engine_factory()
    Base.metadata.create_all(engine)
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import DeclarativeBase, MappedColumn


class Base(DeclarativeBase):
    """Shared base for all ORM models."""
    pass


def engine_factory(database_url: str | None = None) -> Engine:
    """
    Create a SQLAlchemy engine.

    Args:
        database_url: PostgreSQL connection string. If None, reads from
                      DATABASE_URL environment variable.

    Returns:
        Configured Engine instance.

    Raises:
        EnvironmentError: If no connection string is available.
    """
    url = database_url or os.environ.get("DATABASE_URL")
    if not url:
        raise EnvironmentError(
            "No database URL provided. Set DATABASE_URL in your environment "
            "or pass it explicitly to engine_factory()."
        )

    return create_engine(
        url,
        # Conservative pool settings for a single-researcher workload
        pool_size=3,
        max_overflow=2,
        pool_pre_ping=True,       # Detect stale connections
        pool_recycle=3600,        # Recycle connections after 1 hour
        echo=False,               # Set to True for SQL debug logging
    )
