# 04 — Sampling Design

## Overview

The panel combines two sampling logics:

- **Fixed panel (80%)**: Products discovered early in the study that are tracked continuously — the core longitudinal spine.
- **Rotating panel (20%)**: New products added each wave via fresh discovery runs — captures market entrants and prevents panel staleness.

The split ensures the dataset supports both fixed-effects within-product analysis (using the fixed panel) and cross-sectional comparisons (using the rotating sample to benchmark against market entrants).

---

## Stratification dimensions

Products are stratified along three axes:

| Dimension | Values | Rationale |
|-----------|--------|-----------|
| **Category** | Women tops, Women bottoms, Men shirts, Men trousers, Women ethnic, Men ethnic, Kids | Captures variation in platform private-label density across categories |
| **Brand tier** | Platform-proprietary (T1), Platform-exclusive (T2), National brand (T3), Regional/emerging (T4), Long-tail/unbranded (T5) | Key independent variable for self-preferencing analysis |
| **Price tier** | Budget, Mid-range, Premium | Controls for price-based algorithmic sorting |

Stratification is recorded at entry (`stratum_id` field in `products_master`). Brand tier (`brand_taxonomy_tier`) is manually classified post-collection.

---

## Search query design

24 queries cover all strata:

| Category group | Gender | Query string |
|---|---|---|
| Tops (tshirts, shirts) | Women, Men | `"women tshirts"`, `"men shirts"` ... |
| Bottoms (trousers, jeans) | Women, Men | `"women trousers"`, `"men jeans"` ... |
| Ethnic wear (kurtas, dresses) | Women, Men | `"women ethnic dresses"`, `"men kurtas"` ... |
| Kids | — | `"kids tshirts"`, `"kids ethnic"` ... |

Each query runs with `sort_order: popularity` — Myntra's default sort, which is what a typical consumer sees. Popularity sort maximises ecological validity: it reflects what Myntra's algorithm actually privileges.

---

## Coverage per wave

With 10 pages × 50 products/page × 24 queries:
- **Theoretical maximum**: 12,000 slots per wave
- **After deduplication** (a product appearing in multiple queries counted once): ~6,000–7,000 unique products found in search
- **Full panel size** (including tracked products not in search): growing from ~11,580 at Wave 5

Products absent from search results in a given wave still receive tracking visits. Their absence is coded as `appeared_in_search = FALSE` with `ranking_position = NULL`.

---

## Panel entry and exit rules

### Entry
A product enters `products_master` on first discovery. It is never removed.

### Exit / lifecycle
`product_status` tracks lifecycle:
- `active` — product page exists and is accessible
- `suspended` — product page returns a redirect or soft 404 (may return)
- `delisted` — confirmed removed (hard 404 from Myntra); stops receiving tracking visits

Delisted products are never deleted — their historical rows in `weekly_snapshots` are preserved for censored-panel analysis.

### Cohort definition
`entry_month` records the YYYY-MM of first discovery. Because discovery expanded from 5 to 10 pages at Wave 5, products discovered from Wave 5 onward may have entered search at ranks 251–500 (a range not covered in earlier waves). The `entry_month` field allows cohort-based analysis that controls for this.

---

## Fixed vs. rotating panel logic

| Attribute | Fixed (80%) | Rotating (20%) |
|---|---|---|
| `panel_type` value | `fixed` | `rotating` |
| Discovery scope | All waves — always visited | Only their entry wave onward |
| Analysis use | FE panel regressions, within-product change | Cross-sectional benchmarking, cohort entry analysis |

In practice, the distinction is enforced at the analysis stage, not the scraping stage — all products receive tracking visits regardless of panel type.

---

## Defensibility notes

1. **Why popularity sort?** It is Myntra's default consumer-facing sort and the one most susceptible to algorithmic manipulation. Alternative sorts (price, new arrivals) are less ecologically valid for studying consumer exposure.

2. **Why 10 pages?** Covers ranks 1–500 per query. Beyond page 10, products have negligible consumer exposure (Myntra search shows ~50 products per page; empirical click-through data suggests steep drop-off after page 3–4). 10 pages is a defensible upper bound that captures the meaningful distribution.

3. **Why 24 queries?** Coverage across major apparel categories and both major gender segments. The query list was fixed before Wave 5 and will not change mid-study to avoid contamination.

4. **Why weekly?** Weekly cadence (4 waves/month) allows detection of within-month ranking variation, promotional cycles, and sale events (e.g. Big Fashion Festival). Monthly would miss these dynamics entirely.
