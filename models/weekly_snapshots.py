"""
models/weekly_snapshots.py
--------------------------
ORM model for the weekly_snapshots table.

One row per product × scrape week (snapshot_date = the Friday the scrape ran).
Composite PK (internal_product_id, snapshot_date) ensures idempotent upserts:
re-running discovery or tracking for the same week overwrites rather than duplicates.

All time-varying attributes live here. The scraper_version and parser_version fields
are mandatory for every row — they are the reproducibility anchors.
"""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    String, Date, SmallInteger, Integer, Boolean, Numeric,
    ForeignKey, DateTime, Enum as SAEnum, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base


class FulfilmentMethod(str, enum.Enum):
    PLATFORM_FULFILLED = "platform_fulfilled"  # Myntra Assured / Fulfilled by Amazon
    SELLER_FULFILLED = "seller_fulfilled"
    UNKNOWN = "unknown"


class WeeklySnapshot(Base):
    """
    Time-varying product attributes, captured once per week per product.

    Scraping runs every Friday. snapshot_date is the Friday of that week.
    ranking_position and search_* fields are populated only when the product
    was observed via the discovery/search workflow. They may be NULL for
    products that were in the panel but not found in any search results page
    that week.
    """

    __tablename__ = "weekly_snapshots"

    # -----------------------------------------------------------------------
    # Identity & versioning
    # -----------------------------------------------------------------------
    internal_product_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("products_master.internal_product_id", ondelete="RESTRICT"),
        primary_key=True,
        nullable=False,
    )
    snapshot_date: Mapped[date] = mapped_column(
        Date, primary_key=True, nullable=False,
        comment="The Friday the scrape ran, e.g. 2026-11-21"
    )
    scrape_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        comment="Exact UTC timestamp when the product page was fetched"
    )
    scraper_version: Mapped[str] = mapped_column(
        String(20), nullable=False,
        comment="Must match schema_version.yaml at time of collection"
    )
    parser_version: Mapped[str] = mapped_column(
        String(20), nullable=False,
        comment="Must match schema_version.yaml at time of collection"
    )

    # -----------------------------------------------------------------------
    # Pricing
    # -----------------------------------------------------------------------
    original_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    discounted_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    discount_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    shipping_fee: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)

    # -----------------------------------------------------------------------
    # Search ranking (NULL if not observed via search that month)
    # -----------------------------------------------------------------------
    ranking_position: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True,
        comment="1-indexed absolute position across all pages"
    )
    page_number: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    position_on_page: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    search_query: Mapped[str | None] = mapped_column(String, nullable=True)
    sort_order: Mapped[str | None] = mapped_column(String(100), nullable=True)
    applied_filters: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="e.g. {\"gender\": \"men\", \"category\": \"tshirts\"}"
    )
    sponsored_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pla_slot: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        comment="True when product occupies a Myntra PLA slot (productMetaData.plaSlot)"
    )
    bestseller_badge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    badge_text: Mapped[str | None] = mapped_column(
        String, nullable=True,
        comment="Raw badge from platform: 'Trending', 'Bestseller', 'New', etc."
    )

    # -----------------------------------------------------------------------
    # Consumer engagement
    # -----------------------------------------------------------------------
    average_rating: Mapped[float | None] = mapped_column(
        Numeric(3, 2), nullable=True,
        comment="0.00–5.00"
    )
    rating_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    review_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # -----------------------------------------------------------------------
    # Seller & fulfilment
    # -----------------------------------------------------------------------
    buy_box_seller: Mapped[str | None] = mapped_column(String, nullable=True)
    seller_partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    seller_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    fulfilment_method: Mapped[FulfilmentMethod] = mapped_column(
        SAEnum(FulfilmentMethod, name="fulfilment_method", create_type=False),
        nullable=False,
        default=FulfilmentMethod.UNKNOWN,
    )

    # -----------------------------------------------------------------------
    # Availability
    # -----------------------------------------------------------------------
    stock_status: Mapped[str | None] = mapped_column(
        String(30), nullable=True,
        comment="'in_stock' | 'out_of_stock' | 'limited'"
    )
    available_sizes_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    available_colours_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    out_of_stock_sizes_count: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True,
        comment="Count of OOS sizes; from product page variant data"
    )

    # -----------------------------------------------------------------------
    # Logistics
    # -----------------------------------------------------------------------
    delivery_time: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Raw string as shown on page, e.g. '2-3 days'"
    )
    estimated_delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    return_policy: Mapped[str | None] = mapped_column(String, nullable=True)

    # -----------------------------------------------------------------------
    # Product detail metadata
    # -----------------------------------------------------------------------
    image_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    fabric_composition: Mapped[str | None] = mapped_column(String, nullable=True)
    country_of_origin: Mapped[str | None] = mapped_column(String(100), nullable=True)
    primary_colour: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Primary colour from search results JSON"
    )
    catalogue_date: Mapped[str | None] = mapped_column(
        String(20), nullable=True,
        comment="Platform listing date (YYYY-MM-DD) from window.__myx catalogDate"
    )
    is_new_style: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        comment="True when platform flags the product as a new listing"
    )

    # -----------------------------------------------------------------------
    # Research classification
    # -----------------------------------------------------------------------
    brand_taxonomy_tier: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True,
        comment="Platform Brand Taxonomy tier 1–5 (T1=platform-proprietary … T5=long-tail)"
    )

    # -----------------------------------------------------------------------
    # Indexes
    # -----------------------------------------------------------------------
    __table_args__ = (
        Index("idx_ws_snapshot_date", "snapshot_date"),
        Index("idx_ws_ranking", "ranking_position", postgresql_where="ranking_position IS NOT NULL"),
        Index("idx_ws_price", "discounted_price"),
    )

    def __repr__(self) -> str:
        return (
            f"<WeeklySnapshot "
            f"product={self.internal_product_id[:12]}... "
            f"date={self.snapshot_date} "
            f"rank={self.ranking_position}>"
        )
