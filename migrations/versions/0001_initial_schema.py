"""Initial schema — all tables, enums, indexes, triggers, and views.

Revision ID: 0001
Revises:
Create Date: 2026-06-17

Mirrors 02_database_schema.sql exactly.
To verify consistency:
    alembic upgrade head --sql | diff - 02_database_schema.sql

Downgrade drops all tables and enum types in dependency order.
Views and triggers are not tracked by SQLAlchemy autogenerate;
they are created and dropped explicitly here.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # ENUM TYPES
    # Must be created before the tables that reference them.
    # ------------------------------------------------------------------
    op.execute("""
        CREATE TYPE platform_name AS ENUM (
            'myntra',
            'amazon',
            'flipkart'
        )
    """)
    op.execute("""
        CREATE TYPE gender_segment AS ENUM (
            'women',
            'men',
            'kids'
        )
    """)
    op.execute("""
        CREATE TYPE product_category AS ENUM (
            'tshirts',
            'shirts',
            'trousers',
            'ethnic_dresses'
        )
    """)
    op.execute("""
        CREATE TYPE price_tier AS ENUM (
            'budget',
            'mid_range',
            'premium'
        )
    """)
    op.execute("""
        CREATE TYPE product_status AS ENUM (
            'active',
            'delisted',
            'suspended'
        )
    """)
    op.execute("""
        CREATE TYPE workflow_type AS ENUM (
            'discovery',
            'tracking'
        )
    """)
    op.execute("""
        CREATE TYPE fulfilment_method AS ENUM (
            'platform_fulfilled',
            'seller_fulfilled',
            'unknown'
        )
    """)

    # ------------------------------------------------------------------
    # 1. products_master
    # ------------------------------------------------------------------
    op.create_table(
        "products_master",
        sa.Column(
            "internal_product_id", sa.Text(), nullable=False,
            comment="SHA-256(platform || '::' || platform_product_id)",
        ),
        sa.Column(
            "platform",
            sa.Enum("myntra", "amazon", "flipkart", name="platform_name", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "platform_product_id", sa.Text(), nullable=False,
            comment="Style ID (Myntra) | Parent ASIN (Amazon) | Product ID (Flipkart)",
        ),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column("brand", sa.Text(), nullable=True),
        sa.Column(
            "gender_segment",
            sa.Enum("women", "men", "kids", name="gender_segment", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "category",
            sa.Enum("tshirts", "shirts", "trousers", "ethnic_dresses", name="product_category", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "price_tier",
            sa.Enum("budget", "mid_range", "premium", name="price_tier", create_type=False),
            nullable=True,
            comment="Classified at discovery; recomputed monthly by sampling engine",
        ),
        sa.Column("first_seen_date", sa.Date(), nullable=False),
        sa.Column("entry_month", sa.String(7), nullable=False, comment="YYYY-MM, e.g. '2026-01'"),
        sa.Column("cohort_year", sa.SmallInteger(), nullable=False),
        sa.Column("last_seen_date", sa.Date(), nullable=True),
        sa.Column(
            "product_status",
            sa.Enum("active", "delisted", "suspended", name="product_status", create_type=False),
            nullable=False,
            server_default="active",
        ),
        sa.Column("panel_type", sa.String(20), nullable=False, server_default="fixed"),
        sa.Column("stratum_id", sa.String(100), nullable=True),
        sa.Column("product_url", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.PrimaryKeyConstraint("internal_product_id"),
        sa.UniqueConstraint("platform", "platform_product_id", name="uq_platform_product"),
    )
    op.create_index("idx_pm_platform",        "products_master", ["platform"])
    op.create_index("idx_pm_status",          "products_master", ["product_status"])
    op.create_index("idx_pm_category_gender", "products_master", ["category", "gender_segment"])
    op.create_index("idx_pm_entry_month",     "products_master", ["entry_month"])
    op.create_index("idx_pm_price_tier",      "products_master", ["price_tier"])

    # Trigger: auto-update updated_at
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_products_master_updated_at
            BEFORE UPDATE ON products_master
            FOR EACH ROW EXECUTE FUNCTION update_updated_at()
    """)

    # ------------------------------------------------------------------
    # 2. monthly_snapshots
    # ------------------------------------------------------------------
    op.create_table(
        "monthly_snapshots",
        # Identity & versioning
        sa.Column("internal_product_id", sa.Text(), nullable=False),
        sa.Column(
            "snapshot_date", sa.Date(), nullable=False,
            comment="First day of observation month",
        ),
        sa.Column("scrape_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scraper_version", sa.String(20), nullable=False),
        sa.Column("parser_version",  sa.String(20), nullable=False),
        # Pricing
        sa.Column("original_price",      sa.Numeric(12, 2), nullable=True),
        sa.Column("discounted_price",    sa.Numeric(12, 2), nullable=True),
        sa.Column("discount_percentage", sa.Numeric(5, 2),  nullable=True),
        sa.Column("shipping_fee",        sa.Numeric(8, 2),  nullable=True),
        # Search ranking
        sa.Column("ranking_position",   sa.SmallInteger(), nullable=True,
                  comment="1-indexed absolute position across pages"),
        sa.Column("page_number",        sa.SmallInteger(), nullable=True),
        sa.Column("position_on_page",   sa.SmallInteger(), nullable=True),
        sa.Column("search_query",       sa.Text(), nullable=True),
        sa.Column("sort_order",         sa.String(100), nullable=True),
        sa.Column("applied_filters",    postgresql.JSONB(), nullable=True),
        sa.Column("sponsored_flag",     sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("bestseller_badge",   sa.Boolean(), nullable=False, server_default="false"),
        # Consumer engagement
        sa.Column("average_rating", sa.Numeric(3, 2), nullable=True),
        sa.Column("rating_count",   sa.Integer(),     nullable=True),
        sa.Column("review_count",   sa.Integer(),     nullable=True),
        # Seller & fulfilment
        sa.Column("buy_box_seller", sa.Text(), nullable=True),
        sa.Column("seller_count",   sa.SmallInteger(), nullable=True),
        sa.Column(
            "fulfilment_method",
            sa.Enum(
                "platform_fulfilled", "seller_fulfilled", "unknown",
                name="fulfilment_method", create_type=False,
            ),
            nullable=False,
            server_default="unknown",
        ),
        # Availability
        sa.Column("stock_status",            sa.String(30), nullable=True),
        sa.Column("available_sizes_count",   sa.SmallInteger(), nullable=True),
        sa.Column("available_colours_count", sa.SmallInteger(), nullable=True),
        # Logistics
        sa.Column("delivery_time",           sa.String(100), nullable=True),
        sa.Column("estimated_delivery_date", sa.Date(),      nullable=True),
        sa.Column("return_policy",           sa.Text(),      nullable=True),
        # Product detail metadata
        sa.Column("image_count",        sa.SmallInteger(), nullable=True),
        sa.Column("fabric_composition", sa.Text(), nullable=True),
        sa.Column("country_of_origin",  sa.String(100), nullable=True),
        # Constraints
        sa.PrimaryKeyConstraint("internal_product_id", "snapshot_date"),
        sa.ForeignKeyConstraint(
            ["internal_product_id"],
            ["products_master.internal_product_id"],
            ondelete="RESTRICT",
        ),
    )
    op.create_index("idx_ms_snapshot_date", "monthly_snapshots", ["snapshot_date"])
    op.create_index(
        "idx_ms_ranking", "monthly_snapshots", ["ranking_position"],
        postgresql_where=sa.text("ranking_position IS NOT NULL"),
    )
    op.create_index("idx_ms_price", "monthly_snapshots", ["discounted_price"])

    # ------------------------------------------------------------------
    # 3. product_variants
    # ------------------------------------------------------------------
    op.create_table(
        "product_variants",
        sa.Column("id", sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column("internal_product_id", sa.Text(), nullable=False),
        sa.Column("snapshot_date",    sa.Date(),               nullable=False),
        sa.Column("scrape_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_sizes",       postgresql.JSONB(), nullable=True),
        sa.Column("available_colours",     postgresql.JSONB(), nullable=True),
        sa.Column("out_of_stock_variants", postgresql.JSONB(), nullable=True),
        sa.Column("total_sku_count",  sa.SmallInteger(), nullable=True),
        sa.Column("scraper_version",  sa.String(20), nullable=True),
        sa.Column("parser_version",   sa.String(20), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("internal_product_id", "snapshot_date", name="uq_variant_snapshot"),
        sa.ForeignKeyConstraint(
            ["internal_product_id"],
            ["products_master.internal_product_id"],
            ondelete="RESTRICT",
        ),
    )
    op.create_index("idx_pv_snapshot_date", "product_variants", ["snapshot_date"])

    # ------------------------------------------------------------------
    # 4. delisted_products_log
    # ------------------------------------------------------------------
    op.create_table(
        "delisted_products_log",
        sa.Column("id", sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column("internal_product_id", sa.Text(), nullable=False),
        sa.Column("last_observed_date", sa.Date(), nullable=False),
        sa.Column("delisting_date",     sa.Date(), nullable=True),
        sa.Column("delisting_month",    sa.String(7), nullable=True),
        sa.Column("detection_method",   sa.Text(), nullable=True),
        sa.Column("notes",              sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.text("NOW()"),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["internal_product_id"],
            ["products_master.internal_product_id"],
            ondelete="RESTRICT",
        ),
    )
    op.create_index("idx_dl_product", "delisted_products_log", ["internal_product_id"])
    op.create_index("idx_dl_month",   "delisted_products_log", ["delisting_month"])

    # ------------------------------------------------------------------
    # 5. scraping_logs
    # ------------------------------------------------------------------
    op.create_table(
        "scraping_logs",
        sa.Column("id",  sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column(
            "run_id", postgresql.UUID(as_uuid=False),
            nullable=False, server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "scrape_timestamp", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "platform",
            sa.Enum("myntra", "amazon", "flipkart", name="platform_name", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "workflow_type",
            sa.Enum("discovery", "tracking", name="workflow_type", create_type=False),
            nullable=False,
        ),
        sa.Column("scraper_version", sa.String(20), nullable=False),
        sa.Column("parser_version",  sa.String(20), nullable=False),
        sa.Column("request_count",       sa.Integer(), nullable=False, server_default="0"),
        sa.Column("products_attempted",  sa.Integer(), nullable=False, server_default="0"),
        sa.Column("products_succeeded",  sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_rate",        sa.Numeric(5, 2), nullable=True),
        sa.Column("run_status",          sa.String(20), nullable=False, server_default="running"),
        sa.Column("duration_seconds",    sa.Integer(), nullable=True),
        sa.Column("error_details",       postgresql.JSONB(), nullable=True),
        sa.Column("config_snapshot",     postgresql.JSONB(), nullable=True),
        sa.Column("completed_at",        sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_sl_platform_timestamp", "scraping_logs",
        ["platform", sa.text("scrape_timestamp DESC")],
    )
    op.create_index("idx_sl_run_status", "scraping_logs", ["run_status"])
    op.create_index("idx_sl_run_id",     "scraping_logs", ["run_id"])

    # ------------------------------------------------------------------
    # VIEWS
    # ------------------------------------------------------------------
    op.execute("""
        CREATE VIEW v_latest_snapshots AS
        SELECT DISTINCT ON (internal_product_id)
            ms.*,
            pm.platform,
            pm.brand,
            pm.category,
            pm.gender_segment,
            pm.price_tier,
            pm.product_status
        FROM monthly_snapshots ms
        JOIN products_master pm USING (internal_product_id)
        ORDER BY internal_product_id, snapshot_date DESC
    """)

    op.execute("""
        CREATE VIEW v_panel_summary AS
        SELECT
            platform,
            gender_segment,
            category,
            price_tier,
            panel_type,
            COUNT(*) AS product_count
        FROM products_master
        WHERE product_status = 'active'
        GROUP BY platform, gender_segment, category, price_tier, panel_type
        ORDER BY platform, gender_segment, category
    """)


def downgrade() -> None:
    # Drop views
    op.execute("DROP VIEW IF EXISTS v_panel_summary")
    op.execute("DROP VIEW IF EXISTS v_latest_snapshots")

    # Drop trigger and function
    op.execute("DROP TRIGGER IF EXISTS trg_products_master_updated_at ON products_master")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at")

    # Drop tables in reverse dependency order
    op.drop_table("scraping_logs")
    op.drop_table("delisted_products_log")
    op.drop_table("product_variants")
    op.drop_table("monthly_snapshots")
    op.drop_table("products_master")

    # Drop enum types
    for enum_name in [
        "fulfilment_method",
        "workflow_type",
        "product_status",
        "price_tier",
        "product_category",
        "gender_segment",
        "platform_name",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
