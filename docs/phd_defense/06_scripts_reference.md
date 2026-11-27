# 06 — Scripts Reference

All commands run from the project root: `/Users/vatsima/Claude/Projects/Ecommerce scraping/scraping/`

The `DATABASE_URL` is in `~/Documents/fashion-ecommerce-data-pipeline/scraping/.env`.  
Use this pattern to pass it without exposing it: `--database-url "$(grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-)"`

---

## Weekly scrape sequence (run every Friday)

### Step 1 — Discovery

```bash
python3 scripts/run_discovery.py \
  --platform myntra \
  --snapshot-date YYYY-MM-DD \
  --database-url "$(grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-)" \
  --log-level INFO
```

- Runs all 24 search queries × 10 pages
- Writes new products to `products_master`
- Writes ranking rows to `weekly_snapshots`
- Takes ~40 minutes

### Step 2 — Tracking (run after discovery completes)

```bash
python3 scripts/run_tracking.py \
  --platform myntra \
  --snapshot-date YYYY-MM-DD \
  --database-url "$(grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-)" \
  --log-level INFO
```

- Visits every product in the panel (including those not in search results)
- Merges detail fields into existing `weekly_snapshots` rows
- Takes ~12–27 hours (grows as panel grows)

### Step 3 — Export

```bash
python3 scripts/run_export.py \
  --snapshot-date YYYY-MM-DD \
  --database-url "$(grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-)" \
  --log-level INFO
```

- Exports to `data/exports/panel_YYYYMMDD.csv`
- Also writes `panel_YYYYMMDD_manifest.json`
- Refuses to run if discovery or tracking are not `completed` in `scraping_logs`

### Step 4 — Update cumulative panel

After exporting, add the new wave to `WAVE_MANIFEST` in `scripts/build_cumulative_panel.py`, then:

```bash
python3 scripts/build_cumulative_panel.py
```

- Rebuilds `data/exports/panel_cumulative.csv` from all wave files

---

## Utility scripts

### Check DB table exists and row counts

```bash
python3 -c "
import subprocess
url = subprocess.check_output('grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-', shell=True).decode().strip()
from sqlalchemy import create_engine, text
engine = create_engine(url)
with engine.connect() as conn:
    r = conn.execute(text('SELECT snapshot_date, COUNT(*) FROM weekly_snapshots GROUP BY snapshot_date ORDER BY snapshot_date'))
    for row in r: print(row)
"
```

### Dry-run smoke test (no DB writes, 1 page only)

```bash
python3 scripts/run_discovery.py --dry-run --max-pages 1 --log-level DEBUG
```

### Initialise DB from scratch

```bash
python3 scripts/init_db.py \
  --database-url "$(grep ^DATABASE_URL= ~/Documents/fashion-ecommerce-data-pipeline/scraping/.env | cut -d= -f2-)"
```

---

## Key config files

| File | Controls |
|------|----------|
| `config/ranking.yaml` | pages_to_capture (10), sort_order (popularity), products_per_page (50) |
| `config/categories.yaml` | All 24 search queries across categories × genders × platforms |
| `config/sampling.yaml` | Stratification design, panel_type shares (80/20), delisting policy |
| `config/platforms/myntra.yaml` | Myntra URLs, field selectors, field extraction notes |
| `config/rate_limits.yaml` | Delay between requests per platform |
| `config/schema_version.yaml` | Scraper and parser version numbers |

---

## Output files

| File | Description |
|------|-------------|
| `data/exports/panel_YYYYMMDD.csv` | Per-wave flat export (one row per product) |
| `data/exports/panel_YYYYMMDD_manifest.json` | Wave metadata: row count, run IDs, timestamps |
| `data/exports/panel_cumulative.csv` | All waves stacked, with `wave` and `source` columns |
| `data/html_archive/` | Raw HTML from every page fetched — for reproducibility audit |
