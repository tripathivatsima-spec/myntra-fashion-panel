# 03 — Pipeline Architecture

## Overview

```
Myntra.com (public search + product pages)
        │
        │  Playwright headless Chromium
        ▼
  connectors/myntra/
  ├── connector.py     — navigates pages, waits for JS render, archives HTML
  ├── parser.py        — extracts from window.__myx / window.__pdpData JSON
  └── robots_check.py  — verifies robots.txt before every run
        │
        ├── Discovery pipeline          ├── Tracking pipeline
        │   pipelines/discovery.py      │   pipelines/tracking.py
        │   • 24 queries × 10 pages     │   • full panel visit
        │   • upsert_ranking_snapshot() │   • upsert_detail_snapshot()
        │                               │
        └───────────────┬───────────────┘
                        │
                 storage/db.py
                 PostgreSQL
                 ├── products_master      (1 row per product, static identity)
                 └── weekly_snapshots     (1 row per product × Friday)
                        │
                 scripts/run_export.py
                        │
                 data/exports/panel_YYYYMMDD.csv
```

---

## Two-table database design

### `products_master`
- **Purpose**: The panel register. One row per product, never updated except lifecycle flags.
- **Primary key**: `internal_product_id` (SHA-256 of `platform::style_id`)
- **Key fields**: `brand`, `gender_segment`, `category`, `price_tier`, `entry_month`, `panel_type`, `product_status`
- **Lifecycle**: `product_status` moves `active → suspended → delisted`; never deleted

### `weekly_snapshots`
- **Purpose**: All time-varying observations. One row per product per scrape week.
- **Primary key**: `(internal_product_id, snapshot_date)` — composite, idempotent
- **Idempotency**: Re-running the scraper for the same date overwrites, never duplicates
- **Two upsert paths**:
  - `upsert_ranking_snapshot()` — called by discovery; writes ranking + search fields freely
  - `upsert_detail_snapshot()` — called by tracking; writes only fields in `_TRACKING_SNAPSHOT_FIELDS` frozenset, never overwrites ranking fields

---

## Why the two-upsert design matters

Discovery runs first and writes `ranking_position`, `search_query`, `pla_slot` etc.  
Tracking runs second on the same `(product, date)` row and adds `available_sizes`, `review_count`, `delivery_time` etc.

If tracking used an unrestricted upsert, it would overwrite the ranking fields with NULL (tracking doesn't know the search position). The `_TRACKING_SNAPSHOT_FIELDS` frozenset in `storage/db.py` is the guard that prevents this.

---

## Reproducibility

- **Raw HTML archived**: Every page fetched is saved to `data/html_archive/` with a filename encoding platform, date, query, and page number. This allows re-parsing historical data with a new parser version.
- **Parser version stamped on every row**: `parser_version` field in `weekly_snapshots` lets you filter to rows collected with a specific parser.
- **`scraping_logs` table**: Every run (discovery + tracking) has a log row recording start time, end time, products attempted/succeeded, success rate, and any errors.
- **Commit history**: Every schema change, parser fix, and pipeline change is committed with a descriptive message.

---

## Internal product ID

```python
import hashlib
internal_id = hashlib.sha256(f"myntra::{style_id}".encode()).hexdigest()
```

This is computed offline from two public values (platform name + Myntra style ID). It is:
- Stable across all waves (same product always gets same ID)
- Not dependent on DB state (can be computed from a CSV)
- Collision-resistant (SHA-256 on a ~20-character input)
- Cross-platform ready (the platform prefix ensures uniqueness if Amazon/Flipkart are added)
