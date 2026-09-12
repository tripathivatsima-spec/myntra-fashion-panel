# Myntra Fashion Panel: June–July 2026 Data Audit and Backfill Report

**Date:** 2026-09-13  
**Auditor:** Claude Sonnet 4.6 (automated retrospective audit)  
**Working directory:** `scraping/`  
**Original files:** preserved, not modified

---

## 1. EXECUTIVE SUMMARY

A retrospective audit of the June (Wave 1, n=1,842) and July (Wave 2, n=1,896) panel CSVs found seven categories of problems. The most consequential: six product-detail variables were 100% missing from both waves because the tracking pipeline's data was not reflected in the exports. All six were **fully or near-fully recovered** by re-parsing the historical HTML archives (which exist for all June and July products). A systematic ranking-position calculation error (config says 20 products/page, Myntra delivers 50) was corrected deterministically for all affected observations. Sponsored-flag, bestseller-badge, and pla_slot cannot be recovered historically because no June or July search-page archives exist.

**What was recovered:**
- `average_rating`: 1,837/1,842 June; 1,861/1,896 July
- `rating_count`: same as above
- `stock_status`: 1,842/1,842 June; 1,895/1,896 July (100%)
- `available_sizes_count`: 100% June; 99.9% July
- `available_colours_count`: 100% June; 99.9% July (623 June single-colour products inferred from `baseColour`)
- `image_count`: 100% June; 99.9% July (corrected parser bug: albums counted not images)
- `fulfilment_method`: UNKNOWN → seller_fulfilled (all; no Myntra Assured flag found in pdpData)

**What was corrected:**
- `ranking_position`: undercounted by 60–120 for pages 2–5 (928 June obs; 930 July obs). Corrected value preserved in `ranking_position_corrected`; original preserved in `ranking_position_original`.
- `panel_type`: original 'fixed' preserved in `panel_type_original`; `panel_type_reconstructed='discovery_pool'` added (sampler was not executed; all products are discovery-pool entries)

**What remains missing:**
- `sponsored_flag`: technically False (isPLA always False on Myntra; cannot recover historically)
- `bestseller_badge`: False (hardcoded in discovery pipeline; no search archives)
- `pla_slot`: not in June/July schema; no search archives to recover from
- `is_new_style`: False for all July (cannot verify); absent from June
- 5 June / 35 July products: no ratings (genuinely new or unreviewed)
- 1 July product: archive missing (internal ID: product not found in 2026-07 archive)

---

## 2. COMPLETE FIELD-LEVEL AUDIT

### June CSV (panel_202606.csv): 1,842 rows × 31 columns

| Column | dtype | Missing | Miss% | Unique | Classification |
|--------|-------|---------|-------|--------|----------------|
| internal_product_id | str | 0 | 0% | 1842 | OK |
| platform | str | 0 | 0% | 1 | OK (constant=MYNTRA) |
| platform_product_id | int64 | 0 | 0% | 1842 | OK |
| product_name | str | 0 | 0% | 1605 | OK |
| brand | str | 0 | 0% | 369 | OK |
| gender_segment | str | 0 | 0% | 3 | OK |
| category | str | 0 | 0% | 4 | OK |
| price_tier | str | 0 | 0% | 3 | OK |
| entry_month | str | 0 | 0% | 1 | OK (constant=2026-06) |
| cohort_year | int64 | 0 | 0% | 1 | OK (constant=2026) |
| panel_type | str | 0 | 0% | 1 | SUSPICIOUS (all='fixed'; sampler not run) |
| stratum_id | str | 0 | 0% | 36 | OK |
| product_url | str | 0 | 0% | 1842 | OK |
| snapshot_date | str | 0 | 0% | 1 | OK (constant=2026-06-01) |
| original_price | float64 | 0 | 0% | 282 | OK |
| discounted_price | float64 | 0 | 0% | 772 | OK |
| discount_percentage | float64 | 0 | 0% | 812 | OK |
| ranking_position | int64 | 0 | 0% | 102 | KNOWN_CALCULATION_ERROR (20 not 50 ppp) |
| page_number | int64 | 0 | 0% | 3 | OK |
| position_on_page | int64 | 0 | 0% | 50 | OK (confirms 50 products/page) |
| search_query | str | 0 | 0% | 22 | OK |
| sort_order | str | 0 | 0% | 1 | OK (constant='popularity') |
| sponsored_flag | bool | 0 | 0% | 1 | DEFAULT_VALUE (all False; isPLA always False) |
| bestseller_badge | bool | 0 | 0% | 1 | DEFAULT_VALUE (all False; hardcoded in pipeline) |
| average_rating | float64 | 1842 | 100% | 0 | EMPTY (product page tracking not exported) |
| rating_count | float64 | 1842 | 100% | 0 | EMPTY (same) |
| fulfilment_method | str | 0 | 0% | 1 | DEFAULT_VALUE (all='UNKNOWN') |
| stock_status | float64 | 1842 | 100% | 0 | EMPTY (same) |
| available_sizes_count | float64 | 1842 | 100% | 0 | EMPTY (same) |
| available_colours_count | float64 | 1842 | 100% | 0 | EMPTY (same) |
| image_count | float64 | 1842 | 100% | 0 | EMPTY (same) |

### July CSV (panel_202607.csv): 1,896 rows × 29 columns

Same pattern. Notable difference: `image_count` and `search_query`/`sort_order` absent; `is_new_style` added (all False). `entry_month` has 2 values (2026-06 for carried-over Wave 1 products, 2026-07 for new Wave 2).

---

## 3. JUNE DATA RECOVERY

**Source:** `data/html_archive/myntra/2026-06/` — 3,185 gzip-compressed HTML files  
**Archive type:** Product-page responses containing `window.__myx.pdpData` JSON  
**Archive coverage:** 1,842/1,842 June CSV products have corresponding archives (100%)  
**Recovery method:** Re-parsed using parser v0.3.0 logic (pdpData JSON path)  
**Parser functions used:** `_extract_pdp_data()`, `_parse_pdp_json()` (corrected image_count)

| Field | Recovered | Null after | Null reason |
|-------|-----------|------------|-------------|
| average_rating | 1,837 | 5 | New/unreviewed listings (ratings=None in pdpData) |
| rating_count | 1,837 | 5 | Same |
| stock_status | 1,842 | 0 | — |
| available_sizes_count | 1,842 | 0 | — |
| available_colours_count | 1,842 | 0 | 623 single-colour inferred from baseColour |
| image_count | 1,842 | 0 | Uses sum(album.images) across media.albums |
| fulfilment_method | 1,842 | 0 | All = seller_fulfilled (no Assured flag in pdpData) |

**Colour count note:** 1,219 products have explicit `colours` list (confidence=high). 623 products have `colours=null` but `baseColour` set (single-colour items; confidence=medium — the value 1 is inferred, not directly stated).

---

## 4. JULY DATA RECOVERY

**Source:** `data/html_archive/myntra/2026-07/` — 3,185 gzip files  
**Archive coverage:** 1,895/1,896 July CSV products have archives (99.9%)  
**1 missing:** one product has no archive in 2026-07 (archive in 2026-06 only)

| Field | Recovered | Null after |
|-------|-----------|------------|
| average_rating | 1,861 | 35 |
| rating_count | 1,861 | 35 |
| stock_status | 1,895 | 1 |
| available_sizes_count | 1,895 | 1 |
| available_colours_count | 1,895 | 1 |
| image_count | 1,895 | 1 |
| fulfilment_method | 1,895 | 1 |

---

## 5. HISTORICAL EVIDENCE SOURCES

| Source | Location | Months | Product IDs | Content |
|--------|----------|--------|-------------|---------|
| HTML product archives | data/html_archive/myntra/2026-06/ | June 2026 | 3,185 files (covers 100% of panel) | window.__myx.pdpData with ratings, sizes, colours, media, sellers |
| HTML product archives | data/html_archive/myntra/2026-07/ | July 2026 | 3,185 files (covers 99.9% of panel) | Same structure |
| HTML product archives | data/html_archive/myntra/2026-08/ | Aug 2026 | 4,317 product + 117 search files | Full panel + search pages |
| Original CSVs | data/exports/panel_202606.csv | June | 1,842 rows | Discovery-phase fields only |
| Original CSVs | data/exports/panel_202607.csv | July | 1,896 rows | Discovery-phase fields only |
| August CSV | data/exports/panel_202608.csv | Aug | 4,317 rows | Full schema including parser/scraper versions |

**No SQLite or PostgreSQL database found.** The pipeline uses PostgreSQL (from DATABASE_URL env var), but no DB dump or export was available for audit.

**No search-page archives for June or July.** The connector archives search pages under `search__{slug}__{page}.html.gz`, but none exist in 2026-06/ or 2026-07/. This prevents historical recovery of pla_slot, sponsored_flag, bestseller_badge, and is_new_style from search-result JSON.

---

## 6. DATA EXTRACTION FAILURES

1. **Product-detail fields entirely absent from June/July CSVs.** Root cause: the discovery pipeline writes monthly_snapshots rows with search-derived fields only. The tracking pipeline (which fetches product pages and writes detail fields) ran and archived HTML, but its DB writes were not reflected in the CSV export. The CSV appears to have been exported after discovery but before tracking enrichment, or the export query excluded tracking-phase columns.

2. **Search-page archives missing for June and July.** The connector.py does call `archive.save_search()` during discovery, but no `search__*.html.gz` files exist in 2026-06/ or 2026-07/. Likely cause: `HtmlArchive` was initialized with a different base path during June/July runs, or discovery used a different archive instance.

3. **Ratings from search JSON.** The `_parse_myx_product` function does extract `rating` and `ratingCount` from search JSON, and `_build_ranking_snapshot_row` maps these to monthly_snapshots. But June/July have 100% null ratings. This confirms the CSS fallback parser ran during June discovery (before 2026-06-17 switch to JSON), and CSS `_parse_search_card` does not extract ratings.

4. **image_count parser bug.** The parser checks `media.get("images") or media.get("albums")`. In practice, `media.images` is always an empty list (`[]` evaluates truthy → bug: should check `if images`), causing fallback never to trigger. Actually, `[]` is falsy in Python, so `or` would trigger albums. The issue was counting `len(albums)` = 2 (two album objects) rather than summing images within albums. Corrected in recovery.

---

## 7. DATA CORRECTIONS

| Correction | Fields affected | Observations | Method |
|-----------|----------------|--------------|--------|
| Ranking position corrected | ranking_position | 928 June; 930 July | Recalculated with products_per_page=50 |
| Product-detail backfill | 7 fields | ~1,840 June; ~1,895 July | Re-parsed from HTML archives |
| Fulfilment default → actual | fulfilment_method | 1,842 June; 1,895 July | UNKNOWN → seller_fulfilled |
| Image count method fix | image_count | 1,842 June; 1,895 July | Count images within albums, not albums |
| Colour count for single-colour | available_colours_count | 623 June | Inferred from baseColour |
| panel_type label | panel_type_reconstructed | All | discovery_pool (reflects actual process) |

---

## 8. RANKING-POSITION CORRECTION

**Root cause:** `config/ranking.yaml` sets `products_per_page: 20` for Myntra. Myntra actually returns 50 products per page (confirmed by `position_on_page` max=50 in both waves).

**Formula in use:** `ranking_position = (page_number - 1) * 20 + position_on_page`  
**Correct formula:** `ranking_position_corrected = (page_number - 1) * 50 + position_on_page`

**Verification:** `(page_number - 1) * 20 + position_on_page` matches `ranking_position` exactly for all 3,738 rows across both waves (R²=1.0).

**Impact by wave:**

| Wave | Total obs | Page 1 (unaffected) | Pages 2+ (affected) | Max error | Corrected range |
|------|-----------|--------------------|--------------------|-----------|-----------------|
| June | 1,842 | 914 | 928 | 120 | 151–250 |
| July | 1,896 | 966 | 930 | 120 | 54–250 |

**Page distribution (June):** pages 1, 4, 5. Page 4 has only 2 observations (rank 61–68 original, 151–158 corrected). Page 5 has 926 observations (81–130 original, 201–250 corrected).

**Best-observed dedup note:** Discovery selects the lowest `ranking_position` per `style_id` across all queries. With the biased (×20) formula, page-5 products erroneously ranked 81–130 were correctly identified as lower-ranked than page-1 products (1–50). After correction, the true ranks are 201–250, reinforcing rather than reversing the best-observed ordering. The selection logic itself is unaffected; only the absolute position number is wrong.

**Preserved fields:** `ranking_position_original` (from CSV), `ranking_position_corrected` (corrected).

---

## 9. SPONSORED / PLA-SIGNAL INVESTIGATION

**sponsored_flag:** universally False in June and July. This is a hard constraint, not a data error. On Myntra:
- `isPLA` is always False even for promoted positions (confirmed from August search archives)
- `adId` is always `""` (empty string)
- The parser correctly checks `bool(p.get("isPLA")) or bool(ad_id)` — both always evaluate to False

**pla_slot (productMetaData.plaSlot):** Added in parser v0.3.0 (2026-09-13). This is a distinct signal from `sponsored_flag`. In August search archives, ~32–50% of products per page carry `pla_slot=True`, disproportionately Myntra private-label brands (Anouk, HERE&NOW, Roadster, Roadster). This captures algorithmic slot allocation, not paid status.

**Recovery status:** `pla_slot` cannot be recovered for June or July because no search-page archives exist for those months. The field is set to `NaN` in the backfilled CSVs.

**Analytical implication:** `sponsored_flag` is analytically useless in this dataset (all False). `pla_slot` is the correct measure of promotional positioning and is available only from August. Cross-wave comparisons using a promotional-position variable should note the June/July limitation explicitly.

**Distinction from Myntra Assured:** `pla_slot` marks products in search-result ad slots. `fulfilment_method` (platform_fulfilled = Myntra Assured) marks products fulfilled from Myntra's own warehouses. These are orthogonal: a Myntra private-label product may occupy a pla_slot without being Myntra Assured, and vice versa.

---

## 10. BESTSELLER_BADGE INVESTIGATION

`bestseller_badge` is hardcoded to `False` in `pipelines/discovery.py` (line 228: `"bestseller_badge": False, # Myntra has no bestseller badge`). This is a pipeline design decision, not a parser failure.

August search archives confirm: `badgeText` is present in search JSON but `None` for all products examined. Whether Myntra has bestseller badges is an open empirical question — the pipeline hardcodes No. Without June/July search archives, historical badge values cannot be verified.

**Classification:** DEFAULT_VALUE (by design). Leave as-is. Not recoverable for June/July.

---

## 11. PANEL_TYPE INVESTIGATION

All 1,842 June and all 1,896 July products have `panel_type='fixed'`. Stratum sizes range from 2 to 172, far exceeding the designed 10/stratum. This confirms the sampler (`sampling/sampler.py`, `select_panel_for_stratum()`) was **not executed**.

The value 'fixed' is hardcoded in `pipelines/discovery.py` line 185: `"panel_type": "fixed"`. This is the DB default for all Wave 1 products. The `panel_manager.py` file exists but was not invoked in production.

**Classification:** SUSPICIOUS but not wrong in a narrow sense — the pipeline author intended 'fixed' to mean "in the fixed panel." The misleading aspect is the stratum size distribution (2–172) which implies all scraped products entered the panel without size capping.

**Preserved in backfill:**
- `panel_type_original = 'fixed'` (from CSV, unchanged)
- `panel_type_reconstructed = 'discovery_pool'` (reflects actual process)

Analysts should use `panel_type_original='fixed'` for cross-wave linking but should not interpret it as implying a stratified random sample.

---

## 12. PARSER-VERSION INVESTIGATION

| Version | Date | Change | DB stamp |
|---------|------|--------|----------|
| 0.1.0 | 2026-06-17 | Initial; CSS selectors for search + product pages | '0.1.0' |
| 0.2.0 | 2026-06-17 | Switched to window.__myx JSON for both search and product pages | '0.1.0' (schema_version.yaml not updated) |
| 0.3.0 | 2026-09-13 | Added pla_slot; clarified sponsored_flag logic | '0.3.0' |

**Critical ambiguity:** v0.1.0 and v0.2.0 share the same date. If June discovery ran on 2026-06-17 before the switch, CSS selectors were used (explaining why ratings are null — CSS parser doesn't extract ratings from search cards). If it ran after, JSON was used but ratings still missing due to export failure.

**Evidence favoring CSS-at-discovery:** June HTML archives are product pages only (no search archives). Under v0.1.0, discovery would use CSS selectors for search but the connector would still call `save_search`. The missing search archives suggest either dry-run mode or a different archive path.

**Evidence favoring JSON-at-discovery:** The `_build_ranking_snapshot_row` does pass `average_rating` from search results. If JSON was active, ratings would appear in monthly_snapshots. Their absence in the CSV suggests the CSV was exported from a pre-enrichment DB state.

**Operational implication:** June and July product-page archives were created by v0.2.0 (window.__myx pdpData). Recovery using v0.3.0 parsing logic is valid — the JSON structure did not change between 0.2.0 and 0.3.0 for product pages.

---

## 13. UNRECOVERABLE HISTORICAL VARIABLES

| Field | Waves | Reason |
|-------|-------|--------|
| sponsored_flag (genuine PLA) | June, July | isPLA always False on Myntra; adId always empty |
| pla_slot | June, July | No search-page archives; added in v0.3.0 |
| bestseller_badge | June, July | Hardcoded False; no search archives |
| is_new_style | June | Column absent; no search archives |
| is_new_style | July | All False; cannot verify without search archives |
| seller_partner_id from search | June, July | Discoverable only from search JSON (buyButtonWinnerSellerPartnerId); no search archives |
| sort_order | July | Column absent from July CSV |
| search_query | July | Column absent from July CSV |
| 5 June / 34 July ratings | June, July | Products genuinely have no reviews |
| 1 July archive | July | One product missing from 2026-07 archive |

---

## 14. BEFORE/AFTER MISSINGNESS

| Variable | June missing before | June missing after | July missing before | July missing after | Recovery status |
|---------|--------------------|--------------------|--------------------|--------------------|-----------------|
| average_rating | 1,842 (100%) | 5 (0.3%) | 1,896 (100%) | 35 (1.8%) | RECOVERED |
| rating_count | 1,842 (100%) | 5 (0.3%) | 1,896 (100%) | 35 (1.8%) | RECOVERED |
| stock_status | 1,842 (100%) | 0 (0%) | 1,896 (100%) | 1 (0.1%) | RECOVERED |
| available_sizes_count | 1,842 (100%) | 0 (0%) | 1,896 (100%) | 1 (0.1%) | RECOVERED |
| available_colours_count | 1,842 (100%) | 0 (0%) | 1,896 (100%) | 1 (0.1%) | RECOVERED |
| image_count | 1,842 (100%) | 0 (0%) | n/a (not in schema) | 1 (0.1%) | RECOVERED |
| fulfilment_method | 0* (default UNKNOWN) | 0 | 0* (default UNKNOWN) | 1 | CORRECTED |
| sponsored_flag | 0 (all False) | 0 (all False) | 0 | 0 | UNCHANGED (not recoverable) |
| bestseller_badge | 0 (all False) | 0 (all False) | 0 | 0 | UNCHANGED (not recoverable) |
| ranking_position | 0 | 0 | 0 | 0 | CORRECTED (error fixed, not nulled) |

*`fulfilment_method` was not null (value='UNKNOWN') but was a default placeholder. After recovery: seller_fulfilled.

---

## 15. CROSS-WAVE COMPARABILITY IMPLICATIONS

1. **June vs July:** Now structurally comparable for average_rating, rating_count, stock_status, sizes, colours, image_count after backfill. Prior to backfill these were wholly incomparable (all null in June, null in July).

2. **June vs August:** June/July backfilled values use product-page pdpData (fetched during tracking phase). August values use both search-JSON (for ranking/pricing) and product-page pdpData. The underlying source is the same type; comparability is high.

3. **ranking_position:** After correction, June/July page-5 products (originally ranked 81–130) are correctly ranked 201–250. Longitudinal rank comparisons must use `ranking_position_corrected` for all waves, not the original value.

4. **sponsored_flag:** All-False in June/July (cannot distinguish). August also all-False (isPLA). Use `pla_slot` from August only.

5. **fulfilment_method:** June/July have all seller_fulfilled post-recovery. August also all SELLER_FULFILLED. Constant variable — provides no analytical variation for fulfilment regressions.

6. **is_new_style:** Available in July and August but all-False (July); structural question about August values. Not in June.

7. **Schema differences:**
   - June has `search_query`, `sort_order`, `image_count` — July lacks these
   - July has `is_new_style` — June lacks this
   - August has 38 columns including `style_id`, `scraper_version`, `parser_version`, `appeared_in_search`, `pla_slot` (if schema updated), `review_count`, `seller_partner_id`, `buy_box_seller`, `seller_count`, `country_of_origin`, `fabric_composition`

---

## 16. RECOMMENDED ANALYTICAL VARIABLES

**Safe to use:**
- `internal_product_id` — stable ID across waves
- `platform_product_id` — Myntra style_id
- `product_name`, `brand`, `gender_segment`, `category` — stable
- `original_price`, `discounted_price`, `discount_percentage` — fully populated, valid
- `ranking_position_corrected` — use this, not ranking_position_original
- `page_number`, `position_on_page` — OK
- `average_rating` (backfilled) — 99.7% June, 98.2% July
- `rating_count` (backfilled) — same coverage
- `stock_status` (backfilled) — 100% June, 99.9% July
- `available_sizes_count` (backfilled) — 100%/99.9%
- `available_colours_count` (backfilled) — 100%/99.9% (medium confidence for 623 single-colour June products)
- `image_count` (backfilled) — 100%/99.9%
- `stratum_id` — valid for grouping

**Use with caution:**
- `fulfilment_method` — constant (all seller_fulfilled); no analytical variation
- `panel_type_original` — all 'fixed'; use for cross-wave joining, not as a treatment variable
- `available_colours_count` for 623 June single-colour products — value=1 inferred, not directly extracted
- `is_new_style` — all-False; not informative

**Do not use for analysis:**
- `sponsored_flag` — all False, historically unverifiable
- `bestseller_badge` — all False, hardcoded
- `ranking_position_original` (original column) — systematically wrong for pages 2+; use `ranking_position_corrected`

---

## 17. RECOMMENDED FIXES BEFORE NEXT SCRAPE (OCTOBER 2026)

1. **Fix `products_per_page` in `config/ranking.yaml`:** Change from 20 to 50 for Myntra. This is the single most important fix.

2. **Archive search pages for June/July retrospectively:** If the connector can be run in replay mode against the existing search queries, archive search pages and extract pla_slot, is_new_style, and badge data.

3. **Export CSV after tracking, not after discovery:** The monthly export should run after `run_tracking()` completes. Current CSVs are pre-tracking snapshots with null detail fields.

4. **Fix image_count parser:** `media.get("images") or media.get("albums")` correctly triggers the albums fallback. But the downstream count should be `sum(len(a.get("images",[]) or []) for a in albums)`, not `len(albums)`. Already fixed in recovery parser.

5. **Add `pla_slot` to monthly_snapshots schema** (migration pending in 02_database_schema.sql — already has ALTER statement).

6. **Archive search pages by default:** The connector archives search pages but no June/July archives exist. Verify `ARCHIVE_BASE_PATH` is set correctly before next run.

7. **Update `schema_version.yaml` atomically with parser changes.** The 0.1.0→0.2.0 gap was never documented in the config file.

8. **Run panel_manager.py or remove `panel_type='fixed'` hardcode.** If stratified sampling is a design goal, execute the sampler. Otherwise, rename `panel_type='discovery_pool'` to accurately reflect the process.

9. **Fix sponsored_flag string serialization in August CSV** (stored as 'f' not False/False).

---

## 18. FULL LIMITATIONS AND DATA-PROVENANCE NOTES

**Recovery source provenance:** All recovered values come from product-page HTML archives (`data/html_archive/myntra/{2026-06,2026-07}/{internal_product_id}.html.gz`). These archives were created by the tracking pipeline during the original June and July data collection runs. They contain the actual page HTML as fetched from Myntra at that time (archive timestamps: June archives created ~2026-06-17 to 2026-08-02; July archives created ~2026-07-21).

**Time-varying fields:** `average_rating`, `rating_count`, `stock_status`, `available_sizes_count`, `available_colours_count`, `image_count` are time-varying and change with each product update on Myntra. The archived HTML captures their state at the time of the tracking-pipeline fetch, which is historically valid. These are NOT current values fetched today.

**Parser version used in recovery:** v0.3.0 logic applied to historical HTML. pdpData JSON structure is identical between v0.2.0 and v0.3.0 for all fields recovered here. The only v0.3.0 addition (`pla_slot`) is from search-page JSON and is not recovered.

**Database not audited:** No PostgreSQL dump was available. The audit is based entirely on the CSV exports and HTML archives. It is possible that monthly_snapshots contains richer data than the CSVs reflect, including tracking-phase values.

**pla_slot exclusion:** Setting `pla_slot = NaN` for June and July does not imply no products were in PLA slots — it reflects an absence of evidence. Based on August data (~32–50% of products per page), a substantial fraction of June/July products were likely in PLA slots. This variable cannot be analyzed longitudinally until evidence is available for earlier waves.

**Single-colour colour_count:** 623 June and ~686 July products have `available_colours_count = 1` derived from `baseColour` field rather than a `colours` list. This is physically plausible (many garments come in one colour) but the distinction between 1-colour (no list) and genuinely unknown colour count should be noted.

**Ranking correction scope:** The correction applies only to observations with `page_number > 1`. Page 1 observations (914 June, 966 July) are unaffected. The best-observed deduplication selected the lowest ranking_position per style_id, so some products have rank 1–50 from page 1 even if they also appeared on page 5 in another query. These page-1 observations are correctly ranked.

---

**Files produced by this audit:**
- `data/exports/panel_202606_backfilled.csv` — June with recovered fields + ranking correction
- `data/exports/panel_202607_backfilled.csv` — July with recovered fields + ranking correction
- `data/exports/panel_202606_backfill_provenance.csv` — 12,894 provenance rows for June
- `data/exports/panel_202607_backfill_provenance.csv` — 13,265 provenance rows for July
- `docs/june_july_field_recovery.csv` — field-level recovery classification (27 rows)
- `docs/june_july_backfill_audit.md` — this report

**Original files unchanged:**
- `data/exports/panel_202606.csv`
- `data/exports/panel_202607.csv`
- `data/exports/panel_202608.csv`
