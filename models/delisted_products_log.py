"""
models/delisted_products_log.py
--------------------------------
ORM model for the delisted_products_log table.

Append-only. One row per delisting event.
A product that reappears after delisting gets a new row in products_master with
product_status set back to 'active', but the delisting event row is never deleted.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import String, Date, DateTime, ForeignKey, BigInteger, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from models.base import Base


DETECTION_METHODS = frozenset({
    "not_found_in_search",
    "404_on_product_page",
    "manual",
})


class DelistedProductsLog(Base):
    """
    Immutable record of a product delisting event.

    detection_method values:
        'not_found_in_search' — product absent from all search results this month
        '404_on_product_page' — direct page fetch returned 404 / equivalent
        'manual'              — researcher manually flagged as delisted
    """

    __tablename__ = "delisted_products_log"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    internal_product_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("products_master.internal_product_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    last_observed_date: Mapped[date] = mapped_column(
        Date, nullable=False,
        comment="Last date the product was confirmed present"
    )
    delisting_date: Mapped[date | None] = mapped_column(
        Date, nullable=True,
        comment="Date we confirmed the product is gone (may lag last_observed_date)"
    )
    delisting_month: Mapped[str | None] = mapped_column(
        String(7), nullable=True,
        comment="YYYY-MM of confirmed delisting",
        index=True,
    )
    detection_method: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="'not_found_in_search' | '404_on_product_page' | 'manual'"
    )
    notes: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<DelistedProductsLog "
            f"product={self.internal_product_id[:12]}... "
            f"last_seen={self.last_observed_date} "
            f"method={self.detection_method}>"
        )
