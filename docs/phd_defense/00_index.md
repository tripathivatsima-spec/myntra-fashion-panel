# PhD Defense Documentation — Fashion E-Commerce Panel Dataset

**Study**: Platform Self-Preferencing on Myntra: A Longitudinal Observational Panel  
**Institution**: IIIT Hyderabad  
**Data collection period**: June 2026 – ongoing (weekly from November 2026)  
**Platform**: Myntra (India)  

---

## Document Index

| File | Contents |
|------|----------|
| [01_methodology.md](01_methodology.md) | Research design, platform choice, observational approach, ethical considerations |
| [02_data_dictionary.md](02_data_dictionary.md) | All variables, definitions, sources, null conditions, coverage |
| [03_pipeline_architecture.md](03_pipeline_architecture.md) | System design, two-phase pipeline, DB schema, reproducibility |
| [04_sampling_design.md](04_sampling_design.md) | Stratification, panel composition, fixed vs rotating, cohort logic |
| [05_wave_log.md](05_wave_log.md) | Every scrape wave: date, products, parser version, known issues |
| [06_scripts_reference.md](06_scripts_reference.md) | How to run each script, arguments, expected outputs |
| [07_known_limitations.md](07_known_limitations.md) | Structural breaks, missing fields, platform API constraints |

---

## Quick facts for the defense

- **Unit of observation**: Product × week (one row per product per Friday scrape)
- **Panel type**: Longitudinal, observational, platform-mediated
- **Scraping cadence**: Every Friday; 4 waves per month
- **Search coverage**: 24 queries × 10 pages × 50 products = up to 500 products per query per wave
- **Categories**: T-shirts, Shirts, Trousers, Ethnic Dresses/Kurtas
- **Gender segments**: Women, Men, Kids
- **Platform**: Myntra (web) — `window.__myx` / `window.__pdpData` JSON extraction via Playwright
- **Key research variable**: `pla_slot` — Myntra PLA slot occupation as a proxy for self-preferencing
- **DB table**: `weekly_snapshots` (composite PK: product × snapshot_date)
