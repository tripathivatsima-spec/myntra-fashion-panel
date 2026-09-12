"""
models/products_master.py
-------------------------
ORM model for the products_master table.

One row per unique product family × platform combination.
This is the anchor table for the entire panel. Rows are never deleted.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    String, Date, SmallInteger, DateTime, Boolean, Enum as SAEnum,
    UniqueConstraint, Index, event
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from models.base import Base


class PlatformName(str, enum.Enum):
    MYNTRA = "myntra"
    AMAZON = "amazon"
    FLIPKART = "flipkart"


class GenderSegment(str, enum.Enum):
    WOMEN = "women"
    MEN = "men"
    KIDS = "kids"


class ProductCategory(str, enum.Enum):
    TSHIRTS = "tshirts"
    SHIRTS = "shirts"
    TROUSERS = "trousers"
    ETHNIC_DRESSES = "ethnic_dresses"


class PriceTier(str, enum.Enum):
    BUDGET = "budget"
    MID_RANGE = "mid_range"
    PREMIUM = "premium"


class ProductStatus(str, enum.Enum):
    ACTIVE = "active"
    DELISTED = "delisted"
    SUSPENDED = "suspended"   # Temporarily absent; may return


class ProductsMaster(Base):
    """
    Master product registry. One row per product family × platform.

    internal_product_id is the stable primary key, derived as:
        SHA-256(platform + '::' + platform_product_id)
    This makes it reproducible offline from raw data.
    """

    __tablename__ = "products_master"

    # -----------------------------------------------------------------------
    # Identifiers
    # -----------------------------------------------------------------------
    internal_product_id: Mapped[str] = mapped_column(
        String, primary_key=True,
        comment="SHA-256(platform || '::' || platform_product_id)"
    )
    platform: Mapped[PlatformName] = mapped_column(
        SAEnum(PlatformName, name="platform_name", create_type=False),
        nullable=False,
        index=True,
    )
    platform_product_id: Mapped[str] = mapped_column(
        String, nullable=False,
        comment="Style ID (Myntra) | Parent ASIN (Amazon) | Product ID (Flipkart)"
    )

    # -----------------------------------------------------------------------
    # Descriptive fields (as of first discovery)
    # -----------------------------------------------------------------------
    product_name: Mapped[str] = mapped_column(String, nullable=False)
    brand: Mapped[str | None] = mapped_column(String, nullable=True)

    gender_segment: Mapped[GenderSegment] = mapped_column(
        SAEnum(GenderSegment, name="gender_segment", create_type=False),
        nullable=False,
        index=True,
    )
    category: Mapped[ProductCategory] = mapped_column(
        SAEnum(ProductCategory, name="product_category", create_type=False),
        nullable=False,
        index=True,
    )
    price_tier: Mapped[PriceTier | None] = mapped_column(
        SAEnum(PriceTier, name="price_tier", create_type=False),
        nullable=True,
        index=True,
        comment="Classified at discovery; recomputed monthly by sampling engine"
    )

    # -----------------------------------------------------------------------
    # Panel lifecycle
    # -----------------------------------------------------------------------
    first_seen_date: Mapped[date] = mapped_column(Date, nullable=False)
    entry_month: Mapped[str] = mapped_column(
        String(7), nullable=False,
        comment="YYYY-MM format, e.g. '2026-01'"
    )
    cohort_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    last_seen_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    product_status: Mapped[ProductStatus] = mapped_column(
        SAEnum(ProductStatus, name="product_status", create_type=False),
        nullable=False,
        default=ProductStatus.ACTIVE,
        index=True,
    )

    # -----------------------------------------------------------------------
    # Sampling panel flags
    # -----------------------------------------------------------------------
    panel_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="fixed",
        comment="'fixed' (80%) or 'rotating' (20%)"
    )
    stratum_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Logical reference to stratum in sampling config"
    )

    # -----------------------------------------------------------------------
    # Reference (not used as identifier)
    # -----------------------------------------------------------------------
    product_url: Mapped[str | None] = mapped_column(
        String, nullable=True,
        comment="Stored for human reference only. Not used as identifier."
    )

    # -----------------------------------------------------------------------
    # Audit timestamps
    # -----------------------------------------------------------------------
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # -----------------------------------------------------------------------
    # Constraints & indexes
    # -----------------------------------------------------------------------
    __table_args__ = (
        UniqueConstraint("platform", "platform_product_id", name="uq_platform_product"),
        Index("idx_pm_category_gender", "category", "gender_segment"),
        Index("idx_pm_entry_month", "entry_month"),
    )

    def __repr__(self) -> str:
        return (
            f"<ProductsMaster "
            f"platform={self.platform.value} "
            f"id={self.platform_product_id!r} "
            f"status={self.product_status.value}>"
        )
