-- =============================================================================
-- Fashion E-Commerce Longitudinal Panel — PostgreSQL Database Schema
-- Version: 0.1.0
-- Notes:
--   • All tables use TIMESTAMPTZ (timezone-aware). Store in UTC, display in IST.
--   • internal_product_id = SHA-256(platform || platform_product_id), stored as TEXT.
--     This makes it portable (no int sequence dependency) and reproducible offline.
--   • Prices stored as NUMERIC(12,2) — avoids float rounding errors.
--   • Percentages stored as NUMERIC(5,2) — e.g. 33.50 for 33.5%.
--   • Arrays (sizes, colours) stored as JSONB for flexibility without a join table.
--   • JSONB used for error_details and variant fields — structure evolves per platform.
--   • "Never delete" policy enforced: no DELETE triggers, soft-status only.
-- =============================================================================


-- ---------------------------------------------------------------------------
-- ENUM TYPES
-- ---------------------------------------------------------------------------

CREATE TYPE platform_name AS ENUM (
    'myntra',
    'amazon',
    'flipkart'
    -- extend here as new connectors are added
);

CREATE TYPE gender_segment AS ENUM (
    'women',
    'men',
    'kids'
);

CREATE TYPE product_category AS ENUM (
    'tshirts',
    'shirts',
    'trousers',
    'ethnic_dresses'
);

CREATE TYPE price_tier AS ENUM (
    'budget',
    'mid_range',
    'premium'
);

CREATE TYPE product_status AS ENUM (
    'active',
    'delisted',
    'suspended'   -- temporarily absent (e.g. out-of-season); may return
);

CREATE TYPE workflow_type AS ENUM (
    'discovery',
    'tracking'
);

CREATE TYPE fulfilment_method AS ENUM (
    'platform_fulfilled',   -- e.g. Fulfilled by Amazon / Myntra Assured
    'seller_fulfilled',
    'unknown'
);


-- ---------------------------------------------------------------------------
-- 1. products_master
--    One row per unique product family × platform combination.
--    Never updated in-place for historical fields; status + last_seen are the
--    only mutable columns after initial insert.
-- ---------------------------------------------------------------------------

CREATE TABLE products_master (
    -- Identifiers
    internal_product_id     TEXT            PRIMARY KEY,
                            -- SHA-256(platform || '::' || platform_product_id)
    platform                platform_name   NOT NULL,
    platform_product_id     TEXT            NOT NULL,
                            -- Myntra: Style ID | Amazon: Parent ASIN | Flipkart: Product ID

    -- Descriptive (as of first discovery; update only if structural change)
    product_name            TEXT            NOT NULL,
    brand                   TEXT,
    gender_segment          gender_segment  NOT NULL,
    category                product_category NOT NULL,
    price_tier              price_tier,     -- classified at discovery; recalculated monthly

    -- Panel lifecycle
    first_seen_date         DATE            NOT NULL,
    entry_month             TEXT            NOT NULL,   -- YYYY-MM, e.g. '2026-01'
    cohort_year             SMALLINT        NOT NULL,   -- e.g. 2026
    last_seen_date          DATE,
    product_status          product_status  NOT NULL DEFAULT 'active',

    -- Sampling panel flags
    panel_type              TEXT            NOT NULL DEFAULT 'fixed',
                            -- 'fixed' | 'rotating'
    stratum_id              TEXT,           -- FK-like reference to sampling config

    -- Metadata
    product_url             TEXT,           -- stored for reference ONLY, not as identifier
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),

    -- Constraints
    CONSTRAINT uq_platform_product UNIQUE (platform, platform_product_id)
);

CREATE INDEX idx_pm_platform         ON products_master (platform);
CREATE INDEX idx_pm_status           ON products_master (product_status);
CREATE INDEX idx_pm_category_gender  ON products_master (category, gender_segment);
CREATE INDEX idx_pm_entry_month      ON products_master (entry_month);
CREATE INDEX idx_pm_price_tier       ON products_master (price_tier);


-- ---------------------------------------------------------------------------
-- 2. monthly_snapshots
--    One row per product family × snapshot month.
--    All time-varying attributes live here.
--    Composite PK: (internal_product_id, snapshot_date) ensures idempotent upserts.
-- ---------------------------------------------------------------------------

CREATE TABLE monthly_snapshots (
    -- Identity
    internal_product_id     TEXT            NOT NULL
                            REFERENCES products_master(internal_product_id)
                            ON DELETE RESTRICT,
    snapshot_date           DATE            NOT NULL,   -- First day of observation month
    scrape_timestamp        TIMESTAMPTZ     NOT NULL,   -- Exact time of data fetch

    -- Versioning (must match schema_version.yaml at time of collection)
    scraper_version         TEXT            NOT NULL,
    parser_version          TEXT            NOT NULL,

    -- Pricing
    original_price          NUMERIC(12,2),
    discounted_price        NUMERIC(12,2),
    discount_percentage     NUMERIC(5,2),
    shipping_fee            NUMERIC(8,2),

    -- Search ranking (populated only when captured via search workflow)
    ranking_position        SMALLINT,       -- 1-indexed absolute position across pages
    page_number             SMALLINT,
    position_on_page        SMALLINT,
    search_query            TEXT,
    sort_order              TEXT,
    applied_filters         JSONB,          -- e.g. {"gender": "men", "category": "tshirts"}
    sponsored_flag          BOOLEAN         DEFAULT FALSE,
                            -- True only for genuine paid PLAs (isPLA=true in window.__myx JSON).
                            -- NOTE: As of 2026-09, isPLA is consistently false on Myntra search pages;
                            -- adId is always empty. sponsored_flag is kept for future paid PLAs.
    pla_slot                BOOLEAN         DEFAULT FALSE,
                            -- True when the product occupies a Myntra "PLA slot" (productMetaData.plaSlot).
                            -- ~32% of products per page are in PLA slots, frequently Myntra private labels.
                            -- Distinct from sponsored_flag: captures slot allocation, not paid status.
    bestseller_badge        BOOLEAN         DEFAULT FALSE,
    badge_text              TEXT,           -- Raw badge string: "Trending", "Bestseller", "New", etc.

    -- Consumer engagement
    average_rating          NUMERIC(3,2),   -- 0.00–5.00
    rating_count            INTEGER,
    review_count            INTEGER,

    -- Seller & fulfilment
    buy_box_seller          TEXT,
    seller_count            SMALLINT,
    fulfilment_method       fulfilment_method DEFAULT 'unknown',

    -- Availability
    stock_status            TEXT,           -- 'in_stock' | 'out_of_stock' | 'limited'
    available_sizes_count   SMALLINT,
    available_colours_count SMALLINT,
    out_of_stock_sizes_count SMALLINT,      -- how many sizes are OOS (from product page)

    -- Logistics
    delivery_time           TEXT,           -- Raw string as shown on page, e.g. "2-3 days"
    estimated_delivery_date DATE,
    return_policy           TEXT,

    -- Product detail metadata
    image_count             SMALLINT,
    fabric_composition      TEXT,
    country_of_origin       TEXT,
    primary_colour          TEXT,           -- Primary colour from search results
    catalogue_date          TEXT,           -- Listing date as returned by platform (YYYY-MM-DD)
    is_new_style            BOOLEAN         DEFAULT FALSE,

    -- Research classification (populated post-scrape by taxonomy engine)
    brand_taxonomy_tier     SMALLINT,       -- 1–5; Platform Brand Taxonomy (PBT) tier

    -- Primary key
    PRIMARY KEY (internal_product_id, snapshot_date)
);

CREATE INDEX idx_ms_snapshot_date    ON monthly_snapshots (snapshot_date);
CREATE INDEX idx_ms_platform_date    ON monthly_snapshots (snapshot_date, internal_product_id);
CREATE INDEX idx_ms_ranking          ON monthly_snapshots (ranking_position) WHERE ranking_position IS NOT NULL;
CREATE INDEX idx_ms_price            ON monthly_snapshots (discounted_price);


-- ---------------------------------------------------------------------------
-- 3. product_variants
--    Variant-level metadata captured per snapshot.
--    Stored separately to keep monthly_snapshots clean for time-series analysis.
-- ---------------------------------------------------------------------------

CREATE TABLE product_variants (
    id                      BIGSERIAL       PRIMARY KEY,
    internal_product_id     TEXT            NOT NULL
                            REFERENCES products_master(internal_product_id)
                            ON DELETE RESTRICT,
    snapshot_date           DATE            NOT NULL,
    scrape_timestamp        TIMESTAMPTZ     NOT NULL,

    -- Variant detail (JSONB arrays for flexibility)
    available_sizes         JSONB,          -- e.g. ["S", "M", "L", "XL"]
    available_colours       JSONB,          -- e.g. ["Navy Blue", "Black"]
    out_of_stock_variants   JSONB,          -- e.g. [{"size": "XS", "colour": "Black"}]

    -- Raw variant count cross-check
    total_sku_count         SMALLINT,

    scraper_version         TEXT,
    parser_version          TEXT,

    CONSTRAINT uq_variant_snapshot UNIQUE (internal_product_id, snapshot_date)
);

CREATE INDEX idx_pv_snapshot_date ON product_variants (snapshot_date);


-- ---------------------------------------------------------------------------
-- 4. delisted_products_log
--    Append-only. One row per delisting event.
--    A product that reappears gets a new row with a null delisting_date.
-- ---------------------------------------------------------------------------

CREATE TABLE delisted_products_log (
    id                      BIGSERIAL       PRIMARY KEY,
    internal_product_id     TEXT            NOT NULL
                            REFERENCES products_master(internal_product_id)
                            ON DELETE RESTRICT,

    last_observed_date      DATE            NOT NULL,
    delisting_date          DATE,           -- Date we confirmed the product is gone
    delisting_month         TEXT,           -- YYYY-MM
    detection_method        TEXT,           -- 'not_found_in_search' | '404_on_product_page' | 'manual'
    notes                   TEXT,

    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_dl_product     ON delisted_products_log (internal_product_id);
CREATE INDEX idx_dl_month       ON delisted_products_log (delisting_month);


-- ---------------------------------------------------------------------------
-- 5. scraping_logs
--    One row per workflow run per platform.
--    Provides the audit trail required for reproducibility and compliance review.
-- ---------------------------------------------------------------------------

CREATE TABLE scraping_logs (
    id                      BIGSERIAL       PRIMARY KEY,
    run_id                  UUID            NOT NULL DEFAULT gen_random_uuid(),
                            -- Stable identifier for a single workflow execution

    scrape_timestamp        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    platform                platform_name   NOT NULL,
    workflow_type           workflow_type   NOT NULL,

    -- Versioning
    scraper_version         TEXT            NOT NULL,
    parser_version          TEXT            NOT NULL,

    -- Volume
    request_count           INTEGER         NOT NULL DEFAULT 0,
    products_attempted      INTEGER         NOT NULL DEFAULT 0,
    products_succeeded      INTEGER         NOT NULL DEFAULT 0,
    success_rate            NUMERIC(5,2),   -- derived: products_succeeded / products_attempted * 100

    -- Outcome
    run_status              TEXT            NOT NULL DEFAULT 'running',
                            -- 'running' | 'completed' | 'partial' | 'failed'
    duration_seconds        INTEGER,
    error_details           JSONB,          -- structured error list, null if clean run

    -- Config snapshot (records exact config used — for reproducibility)
    config_snapshot         JSONB,          -- serialised subset of YAML config at run time

    completed_at            TIMESTAMPTZ
);

CREATE INDEX idx_sl_platform_timestamp ON scraping_logs (platform, scrape_timestamp DESC);
CREATE INDEX idx_sl_run_status         ON scraping_logs (run_status);
CREATE INDEX idx_sl_run_id             ON scraping_logs (run_id);


-- ---------------------------------------------------------------------------
-- TRIGGERS
-- ---------------------------------------------------------------------------

-- Auto-update updated_at on products_master
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_products_master_updated_at
    BEFORE UPDATE ON products_master
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();


-- ---------------------------------------------------------------------------
-- VIEWS (convenience for analysis)
-- ---------------------------------------------------------------------------

-- Latest snapshot per product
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
ORDER BY internal_product_id, snapshot_date DESC;


-- Active panel summary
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
ORDER BY platform, gender_segment, category;


-- ---------------------------------------------------------------------------
-- MIGRATION: v0.1.0 → v0.2.0
-- Run these ALTER statements on an existing database (do NOT re-run CREATE TABLE).
-- ---------------------------------------------------------------------------

-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS badge_text              TEXT;
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS out_of_stock_sizes_count SMALLINT;
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS primary_colour          TEXT;
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS catalogue_date          TEXT;
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS is_new_style            BOOLEAN DEFAULT FALSE;
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS brand_taxonomy_tier     SMALLINT;

-- CREATE INDEX IF NOT EXISTS idx_ms_badge      ON monthly_snapshots (badge_text) WHERE badge_text IS NOT NULL;
-- CREATE INDEX IF NOT EXISTS idx_ms_tier       ON monthly_snapshots (brand_taxonomy_tier) WHERE brand_taxonomy_tier IS NOT NULL;
-- CREATE INDEX IF NOT EXISTS idx_ms_colour     ON monthly_snapshots (primary_colour) WHERE primary_colour IS NOT NULL;

-- ---------------------------------------------------------------------------
-- MIGRATION: v0.2.0 → v0.3.0  (parser_version bump 2026-09-13)
-- ---------------------------------------------------------------------------
-- ALTER TABLE monthly_snapshots ADD COLUMN IF NOT EXISTS pla_slot BOOLEAN DEFAULT FALSE;
-- COMMENT ON COLUMN monthly_snapshots.pla_slot IS
--   'True when product occupies a Myntra PLA slot (productMetaData.plaSlot). '
--   '~32% of products per page. Distinct from sponsored_flag (paid PLAs).';
-- CREATE INDEX IF NOT EXISTS idx_ms_pla_slot ON monthly_snapshots (pla_slot) WHERE pla_slot = TRUE;


-- ---------------------------------------------------------------------------
-- NOTES ON SCHEMA DECISIONS
-- ---------------------------------------------------------------------------
--
-- Q: Why TEXT for internal_product_id, not UUID or BIGINT?
-- A: The ID is a deterministic hash of (platform, platform_product_id). This
--    makes it reproducible offline without a database round-trip, and allows
--    the same ID to be reconstructed from raw data if the DB is lost.
--
-- Q: Why JSONB for applied_filters and error_details?
-- A: These fields vary by platform and evolve over time. JSONB avoids
--    premature schema lock-in while remaining queryable.
--
-- Q: Why store search_query / sort_order in monthly_snapshots rather than
--    a separate ranking_observations table?
-- A: Keeps the time-series join simple for the primary use case (one
--    observation per product per month). If multi-query tracking is needed
--    later, a separate ranking_observations table can be added without
--    breaking the existing schema.
--
-- Q: Why not use CASCADE on foreign keys?
-- A: ON DELETE RESTRICT enforces the "never delete" policy at the DB level.
--    Accidental parent deletion is blocked.
