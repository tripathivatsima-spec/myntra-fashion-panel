"""
models/product_variants.py
--------------------------
ORM model for the product_variants table.

Variant-level metadata captured per snapshot.
Stored separately from monthly_snapshots to keep the time-series table clean
and to allow variant detail to be optional (not all platforms expose full variant data).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    String, Date, SmallInteger, DateTime, ForeignKey,
    UniqueConstraint, Index, BigInteger
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base


class ProductVariant(Base):
    """
    Variant-level snapshot for one product family, one month.

    available_sizes, available_colours, out_of_stock_variants are JSONB
    arrays — their structure may vary by platform but the column is consistent.

    Example values:
        available_sizes:        ["XS", "S", "M", "L", "XL", "XXL"]
        available_colours:      ["Navy Blue", "Black", "White"]
        out_of_stock_variants:  [{"size": "XS", "colour": "Black"}]
    """

    __tablename__ = "product_variants"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    internal_product_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("products_master.internal_product_id", ondelete="RESTRICT"),
        nullable=False,
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    scrape_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # JSONB arrays
    available_sizes: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    available_colours: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    out_of_stock_variants: Mapped[list | None] = mapped_column(
        JSONB, nullable=True,
        comment='e.g. [{"size": "XS", "colour": "Black"}]'
    )

    total_sku_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    scraper_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    parser_version: Mapped[str | None] = mapped_column(String(20), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "internal_product_id", "snapshot_date",
            name="uq_variant_snapshot"
        ),
        Index("idx_pv_snapshot_date", "snapshot_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<ProductVariant "
            f"product={self.internal_product_id[:12]}... "
            f"date={self.snapshot_date} "
            f"sizes={self.available_sizes}>"
        )
