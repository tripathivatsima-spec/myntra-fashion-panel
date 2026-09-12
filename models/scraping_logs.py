"""
models/scraping_logs.py
-----------------------
ORM model for the scraping_logs table.

One row per workflow run per platform.
This is the audit trail required for reproducibility and compliance review.
Written at the end of every run (whether successful or not).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    String, Integer, Numeric, DateTime, BigInteger, Index,
    Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from models.base import Base


class WorkflowType(str, enum.Enum):
    DISCOVERY = "discovery"
    TRACKING = "tracking"


class RunStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"    # Some products failed; others succeeded
    FAILED = "failed"      # Entire run failed


class ScrapingLog(Base):
    """
    Per-run audit record.

    run_id is a UUID generated at workflow start and stamped on every row
    written to monthly_snapshots during that run. This allows retrospective
    identification of all data produced by a specific run.

    config_snapshot stores the serialised config state at run time — this is
    what makes individual observations reproducible even if config later changes.
    """

    __tablename__ = "scraping_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    run_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        nullable=False,
        server_default=func.gen_random_uuid(),
        index=True,
        comment="Stable UUID for this workflow execution; stamped on all rows it produces"
    )

    scrape_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    platform: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )
    workflow_type: Mapped[WorkflowType] = mapped_column(
        SAEnum(WorkflowType, name="workflow_type", create_type=False),
        nullable=False,
    )

    # -----------------------------------------------------------------------
    # Versioning — must match schema_version.yaml
    # -----------------------------------------------------------------------
    scraper_version: Mapped[str] = mapped_column(String(20), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(20), nullable=False)

    # -----------------------------------------------------------------------
    # Volume metrics
    # -----------------------------------------------------------------------
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    products_attempted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    products_succeeded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_rate: Mapped[float | None] = mapped_column(
        Numeric(5, 2), nullable=True,
        comment="products_succeeded / products_attempted * 100"
    )

    # -----------------------------------------------------------------------
    # Outcome
    # -----------------------------------------------------------------------
    run_status: Mapped[RunStatus] = mapped_column(
        SAEnum(RunStatus, name="run_status", create_type=False),
        nullable=False,
        default=RunStatus.RUNNING,
        index=True,
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_details: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Structured error list; null if clean run"
    )

    # -----------------------------------------------------------------------
    # Reproducibility — config at run time
    # -----------------------------------------------------------------------
    config_snapshot: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Serialised relevant config subset at run time"
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # -----------------------------------------------------------------------
    # Indexes
    # -----------------------------------------------------------------------
    __table_args__ = (
        Index("idx_sl_platform_timestamp", "platform", "scrape_timestamp"),
    )

    def __repr__(self) -> str:
        return (
            f"<ScrapingLog "
            f"platform={self.platform} "
            f"workflow={self.workflow_type.value} "
            f"status={self.run_status.value} "
            f"success_rate={self.success_rate}%>"
        )
