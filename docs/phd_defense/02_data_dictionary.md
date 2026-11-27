# 02 — Data Dictionary

All variables in the `weekly_snapshots` table (joined with `products_master`).  
**NULL vs 0 rule**: `NULL` = extraction did not happen or field not applicable. `0` = extraction confirmed zero value.

---

## A. Product Identity (from `products_master` — static, never changes)

| Variable | Type | Description | Never NULL? |
|----------|------|-------------|-------------|
| `internal_product_id` | string (SHA-256) | Stable cross-wave ID: `SHA-256(platform + '::' + style_id)`. Reproducible offline. | ✓ |
| `platform` | enum | `myntra` / `amazon` / `flipkart` | ✓ |
| `platform_product_id` | string | Myntra style ID (integer string, e.g. `43011321`) | ✓ |
| `product_name` | string | Product name as of first discovery | ✓ |
| `brand` | string | Brand name as of first discovery | ✓ |
| `gender_segment` | enum | `women` / `men` / `kids` | ✓ |
| `category` | enum | `tshirts` / `shirts` / `trousers` / `ethnic_dresses` | ✓ |
| `price_tier` | enum | `budget` / `mid_range` / `premium` — classified at first discovery | ✓ |
| `entry_month` | YYYY-MM | The wave month the product first entered the panel | ✓ |
| `cohort_year` | int | Year of entry (2026) | ✓ |
| `panel_type` | string | `fixed` (80%) or `rotating` (20%) | ✓ |
| `stratum_id` | string | `myntra__women__tshirts__budget` format | ✓ |
| `product_url` | string | Myntra product URL | ✓ |

---

## B. Versioning (from `weekly_snapshots` — set at scrape time)

| Variable | Type | Description |
|----------|------|-------------|
| `snapshot_date` | date | The Friday this scrape ran (e.g. `2026-11-21`) |
| `scrape_timestamp` | datetime (UTC) | Exact UTC time the product page was fetched |
| `scraper_version` | string | Pipeline code version (e.g. `0.1.0`) |
| `parser_version` | string | Parser version (e.g. `0.4.0`) — bump on any extraction change |

---

## C. Pricing

| Variable | Type | Description | NULL means |
|----------|------|-------------|------------|
| `original_price` | decimal | MRP / list price in INR | Not available on page |
| `discounted_price` | decimal | Actual selling price in INR | Not available on page |
| `discount_percentage` | decimal | `(MRP − selling) / MRP × 100` | Not calculable |
| `shipping_fee` | decimal | Delivery charge in INR | Always NULL — Myntra does not expose this in page JSON |

---

## D. Search Ranking

These fields are **NULL when the product was not found in any search result this week** (product is tracked via direct URL visit but was absent from search pages).

| Variable | Type | Description | NULL means |
|----------|------|-------------|------------|
| `ranking_position` | int | **Global rank** across all pages for the best-performing query. Formula: `(page_number − 1) × 50 + position_on_page`. Range: 1–500 from Wave 5. | Not in search results |
| `page_number` | int | Search results page number (1–10) for best-performing query | Not in search results |
| `position_on_page` | int | 1–50 slot on that page | Not in search results |
| `search_query` | string | The query that returned the best rank, e.g. `"women tshirts"` | Not in search results |
| `sort_order` | string | Sort order applied — always `"popularity"` for Myntra | Not in search results |
| `applied_filters` | JSONB | `{"gender": "women", "category": "tshirts"}` | Not in search results |
| `appeared_in_search` | bool | Explicit flag: True if found in any search result this week | — |

---

## E. Platform Promotion Signals

These are the **key independent variables** for the self-preferencing analysis.

| Variable | Type | Description | Coverage | Notes |
|----------|------|-------------|----------|-------|
| `pla_slot` | bool | True when product occupies a Myntra PLA (Product Listing Ad) slot — `productMetaData.plaSlot` in search JSON. ~16–32% of search results. Strongly associated with platform private labels. | Wave 3+ | FALSE in Waves 1–2 (backfill); live from Wave 3 |
| `sponsored_flag` | bool | True if product carries an explicit paid ad marker (`isPLA=True` or non-empty `adId`). Currently always FALSE on Myntra web — Myntra does not label sponsored listings in its web JSON. | All waves | Structural limitation |
| `bestseller_badge` | bool | Derived from `badge_text`: True if badge contains "bestseller" (case-insensitive) | Wave 5+ | Waves 1–4 used wrong API key; fixed in parser v0.4.0 |
| `badge_text` | string | Raw badge string from `styleTagEntry.tagGroups.selection.tagInfos[].name` — e.g. `"NEW"`, `"Trending"`, `"Bestseller"` | Wave 5+ | NULL in Waves 1–4 (mobile API key bug); fixed v0.4.0 |

---

## F. Consumer Engagement

| Variable | Type | Description | NULL means | 0 means |
|----------|------|-------------|------------|---------|
| `average_rating` | decimal (0–5) | Product star rating | Not yet rated | — |
| `rating_count` | int | Number of ratings submitted | Not extracted | — |
| `review_count` | int | Number of written reviews | Not extracted | Confirmed zero reviews |

---

## G. Seller & Fulfilment

| Variable | Type | Description | NULL means |
|----------|------|-------------|------------|
| `fulfilment_method` | enum | `platform_fulfilled` (Myntra Assured) / `seller_fulfilled` / `unknown` | — |
| `buy_box_seller` | string | Name of winning seller; `"Myntra"` for platform-fulfilled | Not extractable |
| `seller_partner_id` | int | Myntra internal seller ID | Not available |
| `seller_count` | int | Total sellers offering this product | Not extractable |

---

## H. Availability

| Variable | Type | Description | 0 means |
|----------|------|-------------|---------|
| `stock_status` | string | `in_stock` / `out_of_stock` / `limited` | — |
| `available_sizes_count` | int | Total sizes listed on product page | No sizes listed (e.g. one-size product) |
| `available_colours_count` | int | Colour variants available | Single-colour product |
| `out_of_stock_sizes_count` | int | How many listed sizes are OOS | All sizes in stock |

---

## I. Logistics

| Variable | Type | Description | Coverage |
|----------|------|-------------|----------|
| `delivery_time` | string | Raw delivery estimate from product page, e.g. `"2-3 days"` | Wave 5+ (parser v0.4.0) |
| `estimated_delivery_date` | date | Parsed from delivery_time | Wave 5+ |
| `return_policy` | string | Raw return policy string | Wave 5+ |

---

## J. Product Metadata

| Variable | Type | Description | Coverage |
|----------|------|-------------|----------|
| `image_count` | int | Number of product images | All waves |
| `country_of_origin` | string | e.g. `"India"` | All waves |
| `is_new_style` | bool | Platform flags the listing as new | All waves |
| `primary_colour` | string | Primary colour from search JSON | Wave 5+ (parser v0.4.0) |
| `catalogue_date` | date | Platform listing date from `catalogDate` in search JSON | Wave 5+ (parser v0.4.0) |
| `fabric_composition` | string | e.g. `"100% Cotton"` | ~2% coverage — rarely exposed |

---

## K. Research Classification (manual)

| Variable | Type | Description |
|----------|------|-------------|
| `brand_taxonomy_tier` | int (1–5) | Platform Brand Taxonomy tier — manually classified post-collection. T1 = platform-proprietary brand; T2 = platform-exclusive brand; T3 = national brand; T4 = regional/emerging brand; T5 = long-tail/unbranded. |

---

## Variable coverage by wave

| Variable group | Wave 1–2 (Jun–Jul) | Wave 3 (Aug) | Wave 4 (Sep) | Wave 5+ (Nov+) |
|---|---|---|---|---|
| Ranking position | Partial (pages 1–5, 20/page) | ✓ (pages 1–5) | ✓ (pages 1–5) | ✓ (pages 1–10) |
| `pla_slot` | ✗ (backfilled FALSE) | ✓ | ✓ | ✓ |
| `badge_text` | ✗ | ✗ | ✗ | ✓ |
| `delivery_time` / `return_policy` | ✗ | ✗ | ✗ | ✓ |
| `primary_colour` / `catalogue_date` | ✗ | ✗ | ✗ | ✓ |
| `review_count` (0 vs NULL) | ✗ (0 stored as NULL) | ✗ | ✗ | ✓ |
| `brand_taxonomy_tier` | Manual — post-collection | Manual | Manual | Manual |
