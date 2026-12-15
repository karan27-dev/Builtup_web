# Kerala built-up change project (Sylithe)

**Read `HANDOVER.md` first, then `docs/FINAL_METHODOLOGY.txt` (the team-approved method, which overrides HANDOVER §8).** It is the full record of goals, data, scripts, results, benchmarks, methodology and next steps.

## Quick facts
- **Goal:** detect new buildings and construction in Kerala villages, 2025→2026, then rank villages for paint-company targeting (Asian Paints). Target error is ≤ 4–5%.
- **Data:** `kerala_villages.geojson` has 1,542 polygons, of which 1,018 are named villages. The census CSV WKT is stored lat/lon swapped.
- **Code:** `builtup_pilot/scripts/`. Outputs are in `builtup_pilot/{screening,villages,map_page}`. `screening/ranked_villages.csv` is the current ranking.
- **GEE:** use the company Google account (`earthengine authenticate` + `export GEE_PROJECT=<company project>`) with `/opt/homebrew/opt/python@3.14/bin/python3.14`. The fallback is `GEE_AUTH=key` (Sylithe service key, project `chm-chhelu`). Initialise via `common.init()`.
- **Tools:** GDAL is broken here, and shapely and geopandas are not installed.
- **Next step:** build the v2 pipeline (per-pixel z-score > 3, 6-signal votes, objects of ≥ 4 px, 3-month persistence, tiers A/B/C), then backtest it on 2022→2023. See HANDOVER §8–9.

## How Karan likes answers
Short and direct. Benchmarks and numbers beat long explanations. Hinglish is fine when Karan writes in Hinglish. Don't do more than asked.
