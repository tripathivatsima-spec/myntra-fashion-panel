# 05 — Wave Log

Authoritative record of every scrape wave. Update this file after each Friday run completes.

---

## Pilot phase (Waves 1–4)

| Wave | Snapshot date | Products in search | Panel total | Parser | Pages | Known issues |
|------|--------------|-------------------|-------------|--------|-------|--------------|
| 1 | 2026-06-01 | 1,842 | 1,842 | — (backfill) | 5 | No pla_slot, no badge_text, ranking_position undercounted (20/page not 50) |
| 2 | 2026-07-01 | 1,896 | 1,896 | — (backfill) | 5 | Same as Wave 1 |
| 3 | 2026-08-01 | 1,844 | 4,317 | 0.1.0 / 0.1.0 | 5 | No badge_text (mobile key), pla_slot backfilled FALSE for Aug |
| 4 | 2026-09-01 | 1,931 | 5,905 | 0.1.0 / 0.3.0 | 5 | badge_text NULL (mobile key), delivery_time NULL (tracking partial) |

**Authoritative files for Waves 1–2**: `data/exports/panel_202606_backfilled.csv` and `panel_202607_backfilled.csv`  
**Waves 3–4 exported from DB**: `data/exports/panel_202608.csv`, `data/exports/panel_202609.csv`

---

## Data collection phase (Wave 5 onward)

| Wave | Snapshot date | Products in search | New to panel | Panel total | Parser | Pages | Export file | Notes |
|------|--------------|-------------------|-------------|-------------|--------|-------|-------------|-------|
| 5 | 2026-11-21 | 6,727 | 5,227 | 11,580 | 0.1.0 / 0.4.1 | 10 | panel_20261121.csv | First weekly wave; badge_text live; 10 pages/query; return_policy backfilled from archive |
| 6 | 2026-11-28 | — | — | — | — | 10 | panel_20261128.csv | — |
| 7 | 2026-12-05 | — | — | — | — | 10 | panel_20261205.csv | — |
| 8 | 2026-12-12 | — | — | — | — | 10 | panel_20261212.csv | — |

*Add rows here after each Friday scrape completes.*

---

## Parser version changelog

| Version | Introduced | Key changes |
|---------|-----------|-------------|
| 0.1.0 | Wave 3 (Aug 2026) | Initial DB-backed scraper |
| 0.3.0 | Wave 4 (Sep 2026) | Added pla_slot, out_of_stock_sizes_count passthrough |
| 0.4.0 | Wave 5 (Nov 2026) | badge_text from web API (styleTagEntry); zero-vs-NULL fix for review_count / size counts; primary_colour and catalogue_date passthrough |
| 0.4.1 | Wave 5 backfill (Nov 2026) | return_policy from serviceability.descriptors; delivery_time confirmed permanently NULL (Myntra pincode-dynamic, not in static JSON) |

---

## Structural breaks summary

| Break | Affects | Waves before | Waves after |
|-------|---------|-------------|-------------|
| `products_per_page` 20→50 | `ranking_position` accuracy for pages 2–5 | 1–3 | 4+ |
| `pages_to_capture` 5→10 | Coverage of ranks 251–500 | 1–4 | 5+ |
| `badge_text` extraction fixed | `badge_text`, `bestseller_badge` | 1–4 (all NULL) | 5+ (live) |
| Monthly → weekly cadence | Observation frequency | 1–4 (1×/month) | 5+ (4×/month) |
| `delivery_time` / `return_policy` | Logistics fields | 1–4 (NULL) | 5+ (live) |
