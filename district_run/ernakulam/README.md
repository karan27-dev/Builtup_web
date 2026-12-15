# Ernakulam district run: everything on this PC
Run date: 2 Dec 2026. Method: team Final Methodology (No Model) + modifications M1–M6 (`modifications.json`).
Interactive page (online, private): https://claude.ai/artifact/FkU6TVtHYh2RMkZBowQy93. Offline copy: `page/`. To open it: `cd page && python3 -m http.server`, then visit localhost:8000.

| Path | What |
|---|---|
| `sites_all.csv` / `sites_all.geojson` | All 13,900 candidate sites with tier, status, signals, z-scores, persistence checks, change month |
| `gis/ernakulam_sites_tierABC.geojson` / `.kml` | Tier A/B/C sites only (open the KML in Google Earth) |
| `gis/ernakulam_village_ranking.geojson` | Village polygons with ranking attributes |
| `village_ranking.csv` | Ranking within plain / rolling / hilly groups |
| `village_terrain.csv` | Median slope and elevation, terrain class per polygon |
| `series_AB.json` | Monthly VV / DW / NDVI series for A/B sites |
| `site_images.json` + `images/sites/` | Dated before/after chips per A/B site (Esri Wayback with capture date; Sentinel-2 single scenes with date) |
| `images/overview_*.jpg` | District maps: S2 Feb 2025 / Feb 2026, DW built, radar ΔVV |
| `rasters/s2_feb2025_rgb`, `rasters/s2_feb2026_rgb` | 10 m true-colour GeoTIFF tiles (0.1° tiles, EPSG:32643) |
| `rasters/change_d_vv_p_ndvi_int16x100` | Season change for 6 signals, ×100 int16 (bands d_vv, d_p, d_ndvi, d_ratio, d_bsi, d_ndbi) |
| `rasters/masks_uint8` | water, coconut, steep, quarry, built_exist, unstable, radar_ok, tclass |
| `review/*.jpg`, `visual_check_claude.csv` | Contact sheets and Claude's preliminary look at 17 sites |
| `sigma_floors.json`, `overview_meta.json`, `steps_status.json` | Parameters and run metadata |
| `../statewide_month_check.csv`, `../good_months_by_district.csv`, `../common_good_months.json` | Rainfall/cloud month check, all 14 districts |
| `../scripts/` | Code s00–s09 + page template |
| `maps/` | Research-style map plates (same cartographic conventions as ~/Desktop/GIS Bihar assessment): 01 district sheet, 02 candidates vs kept (1 km), 03 latest Wayback imagery with sites, 04 terrain + month selection, 05 site evidence pages (all 67 A/B sites, dated). All in `maps/Ernakulam_Map_Plates.pdf` |
| `recall/` | Recall spot check: 16 random 500 m cells (Wayback before/after), `recall_counts.csv` for the 8 settled cells reviewed |
| `rejected_audit/` | Audit of 150 random rejected sites: dated Wayback before/after chips, `sheet_*.jpg`, labels in `rejected_audit_labels.csv` |
| `maps/Ernakulam_False_Positive_Audit.pdf` | 06 false-positive map (rejected sites by reason + audit labels), 07 audit result with estimates, 08 gallery of all 150 audited sites |
| `targets/` | Customer targets in three categories (new building / possible roof / site prep): `targets_RECENT_Nov2025_Nov2026.csv`, `targets_all_5736.csv`, `villages_RECENT_ranking.csv`, `targets_RECENT.kml`; each row has the latest cloud-free Sentinel-2 scene date+time (IST) and a Google Maps link |
| `maps/Ernakulam_Recent_Targets.pdf` | 09 recent targets map + 10 spot-check sheets with dated scenes |
| `targets/site_cards/<category>/<recency>/T*.jpg` | One card per recent target (3,592): Wayback before/latest with capture dates, evidence, Sentinel-2 monthly strip Nov 2025-Nov 2026 with change month marked |
| `PDF_Reports/` | 1-4 main reports; `5_Site_Cards/` 9 PDFs (category x recency group, 3 cards per page) |
| `tier_cards/`, `PDF_Reports/6_TierABC_Cards/` | Tier A/B/C cards (245): lon/lat + DMS, every distinct Wayback capture since 2022, Sentinel-2 monthly Dec 2024-Nov 2026 |

## Dynamic World-only pilot (3 Dec 2026) - 6 plain villages
- `PDF_Reports/7_DW_Pilot/DW_Pilot_Method_Results_Evaluation.pdf` - method, runs 1-3, results, evaluation (precision/recall/F1, confusion matrix)
- `PDF_Reports/7_DW_Pilot/DW_Pilot_Map_Plates.pdf` - overview, one map plate per village, evaluation plate
- `PDF_Reports/7_DW_Pilot/<village>_all_patches.pdf` - before/after card for every detected patch (416)
- `dw_pilot/final/patches_all.csv / .geojson` - all patches with lon, lat, area, DW values, Wayback dates
- `dw_pilot/OBSERVATIONS.md` - observation log; `dw_pilot/calib`, `run3`, `eval` - labels; scripts s32-s42
