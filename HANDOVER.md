# Kerala Built-up Change Detection: Full Project Handover

Last updated: 2026-12-02. Project owner: Karan (Sylithe).
Written so a new Claude account or session can pick up with zero context. Read this first, then `CLAUDE.md`.

---

## 1. Goal (business)
- Find **new built-up growth (new buildings, commercial corridors, cleared plots) in Kerala villages between 2025 and 2026**.
- Rank and target villages for **paint companies (e.g. Asian Paints)**: new construction means paint demand, and big houses are of particular interest.
- **Accuracy target set by Karan:** "4–5% error is okay, not more". Precision is the priority, but recall matters too.
- Karan prefers **short, direct answers**, sometimes in Hinglish. Don't over-elaborate ("dont do too much").

## 2. Data in this folder
| File | What |
|---|---|
| `Census Village Boundary.csv` (893 MB) | All-India villages. Columns: STATE_CODE, STATE_NAME, DISTRICT_CODE, DISTRICT_NAME, SUB_DISTRICT_CODE, SUB_DISTRICT_NAME, VILLAGE_CODE, VILLAGE_NAME, WKT. The WKT MULTIPOLYGON is stored **lat/lon swapped**. |
| `DISTRICT_BOUNDARY.csv`, `STATE BOUNDARY.csv`, `Pin Code Boundary.csv` | Other boundary layers, not used yet. |
| `kerala_villages.geojson` (5.5 MB) | **Kerala extract:** 1,542 polygons, lon/lat fixed, `AREA_KM2` property added. |
| `builtup_pilot/` | All pilot work (see §4). |

**Kerala counts**
- 1,542 polygons in total.
- **1,018 named villages.**
- 524 unnamed polygons: 462 with village-style codes (≈ census towns) and 59 unique 80xxxx codes (≈ statutory towns). Codes 803288 and 803306 are duplicated.
- All screening was done on the **1,018 named villages**.

## 3. Environment / access
- **Earth Engine:** Python `ee` 1.7.19, run with `/opt/homebrew/opt/python@3.14/bin/python3.14`.
- **Going forward (from 2026-12-02), Karan uses the COMPANY Google account for GEE.**
  - One-time setup:
    ```
    /opt/homebrew/opt/python@3.14/bin/python3.14 -m ee.cli.eecli authenticate   # or: earthengine authenticate
    ```
    Log in with the company account, then set the Cloud project in the shell: `export GEE_PROJECT=<company-cloud-project-id>`. The project must be registered for Earth Engine and have the Earth Engine API enabled.
  - `common.init()` now uses these credentials by default, i.e. `ee.Initialize(project=$GEE_PROJECT)`.
- **Fallback:** `export GEE_AUTH=key` uses the old Sylithe service key `/Users/karan/Desktop/sylithe/backend/gee-key.json` (project `chm-chhelu`). The whole pilot was run with this key.
- Karan's personal Gmail OAuth is NOT registered for Earth Engine. Don't use it.
- **Broken local tools:** GDAL/ogrinfo is broken (missing abseil dylib). shapely and geopandas are not installed, so use pure Python or GEE.

## 4. `builtup_pilot/` layout
```
scripts/   common.py  screen.py  screen2.py  detail.py  wayback.py
screening/ screen.csv  screen2.csv  ranked_villages.csv
villages/<code>/  s2_2025.png s2_2026.png dw_2025.png dw_2026.png s1_dvv.png
                  ov_confirm.png ov_recent.png wb_<n>_before.jpg wb_<n>_after.jpg
                  meta.json wayback.json
map_page/  index.html data.json img/   (offline copy of the interactive map)
session_log/  raw transcript of the original Claude session (.jsonl)
```
- **Interactive map** (published on the old account; private, so it won't open from a new account): https://claude.ai/artifact/VNNpz8z3p1KHwf7wgDyWSk. To view it locally, open `map_page/index.html` through a local server: `cd map_page && python3 -m http.server`.

### Scripts
- **common.py**
  - Time windows: `T1=2024-12-01→2025-04-01`, `T2=2025-12-01→2026-04-01`, `REC=2026-07-01→2026-12-01`. These are the dry, clear months of Dec–Mar, compared year-on-year.
  - `s2()`: S2_SR_HARMONIZED + Cloud Score+ (`cs_cdf ≥ 0.6`), median.
  - `dw()`: Dynamic World V1 `built` mean.
  - `s1()`: S1 GRD IW, **DESCENDING only** (no ascending images over these villages in T2), median.
  - `change_layers()`: returns p1, p2, n1, n2, v1, v2, dP, dN, dV(ΔVV), dVH, dwnew, confirm.
- **screen.py:** strict rule (`p1<0.3 & p2>0.5`). Flagged almost nothing, because DW built probability rarely exceeds 0.5 under the Kerala canopy.
- **screen2.py:** soft rules, run on all 1,018 villages in batches of 50 with `reduceRegions` at scale 20 and tileScale 4. Output columns (hectares):
  - `dP20` = dP>0.2
  - `sar3` = dV>3 & p2>0.25
  - **`combo` = dP>0.15 & (dV>2 | dN<−0.15)**
  - `built35` = p1>0.35
- **detail.py `<code>`:** per-village outputs:
  - change raster: the combo rule plus `connectedPixelCount ≥ 4`
  - "recent" layer: VV(REC)−VV(T2) > 3 dB & P(T2) < 0.35
  - 1400 px thumbnails
  - top 8 hotspots via reduceToVectors
  - stats in ha
  - topography (COPERNICUS/DEM/GLO30_2024_1)
  - monthly DW/VV time series, 2024-01→2026-11
- **wayback.py:** Esri World Imagery Wayback before/after chips.
  - Config: `https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json`
  - Tilemap probe at z17 to find distinct releases.
  - Capture date: query `{metadataLayerUrl}/{4|5|6|3}/query`. Layer 4 = 30 cm, 5 = 60 cm, 6 = 1.2 m. `SRC_DATE2` is epoch ms.
  - "Before" = latest capture dated before 2025-04-01; "after" = newest. The latest release is 2026-11-18 (id 3692).
  - Chips: 5×5 grid of z18 tiles cropped to 640 px, with a red circle.

`ranked_villages.csv` contains all 1,018 villages, sorted by `combo_ha`, with names, district and ha/km².

## 5. Pilot results (5 villages)
| Code | Village | District | Built 2025 (ha, P>0.35) | Built 2026 | New (combo) ha | Elev / slope |
|---|---|---|---|---|---|---|
| 628021 | Mulavoor | Ernakulam | 1083 | 1150 | 33.4 | 45 m / 6.6° |
| 627966 | Mookkannoor | Ernakulam | 856 | 968 | 30.5 | 30 m / 4.9° |
| 628527 | Maranalloor | Thiruvananthapuram | 786 | 872 | 25.0 | 64 m / 6.6° |
| 627585 | Koppam | Palakkad | 669 | 815 | 22.7 | 53 m / 6.9° |
| 627296 | Mananthavady | Wayanad (hilly) | 763 | 803 | 19.3 | 765 m / 10.9° |

Also 628538 Vizhinjam, a test only.

**Hotspot validation**
- 19 hotspots were checked by eye on Wayback imagery.
- **12 of 19 (63%) were real construction or building**. Counting cleared plots and site preparation, the figure is **79%**.
- The errors are look-alike changes (rubber/plantation replanting, land clearing), **not random noise**.
- Hand labels: Mulavoor 1–4 = "New building"; Mookkannoor-1 = "Plantation replanting"; Maranalloor = "Site preparation".
- Mananthavady's "recent" layer (189 ha) is inflated by hilly terrain (radar layover and noise). Don't trust it.

**Top 20 from the full screen (combo ha):** Enanalloor, Varappetty, Vadasserikkara, Pothanikkad, Thirumarady, Kareepra, Mulavoor, Mookkannoor, Kalloorkkad, Pariyaram, Erathu, Manjalloor, Karimannoor, Karukutty, Palakkuzha, Mazhuvannoor, Manimala, Kumaramangalam, Anad, Karikkode.
- These are heavily concentrated in Ernakulam (Muvattupuzha/Kothamangalam belt).
- Caveat: raw ha favours large villages, so also look at `combo_ha_per_km2`. The ranking still uses the pilot (~63–79% precision) rule.

## 6. Key measurements (why the thresholds must change)
**Noise on stable pixels** (5 villages):

| | ΔP σ | ΔP p99 | ΔVV σ | ΔVV p95 | ΔVV p99 | ΔNDVI σ | ΔNDVI p1 |
|---|---|---|---|---|---|---|---|
| Stable vegetation | 0.037 | 0.146 | 1.165 dB | 1.62 | 2.62 | 0.032 | −0.103 |
| Stable built | 0.048 | 0.118 | 1.63 dB | – | 4.40 | 0.055 | −0.205 |

- A fixed ΔVV > 2 dB cut-off is only about p95, which is **too loose**. Use per-pixel z-scores instead.

**Absolute levels**

| | VV | VH | NDVI | P |
|---|---|---|---|---|
| Vegetation | −7.38 | −14.19 | 0.78 | 0.05 |
| Built | −7.12 | −14.63 | 0.38 | 0.66 |

- Absolute VV does NOT separate built from vegetation in Kerala, because coconut canopy is bright. Use **change**, not levels.

**Dynamic World vs Open Buildings v3** (confidence ≥ 0.75; 51k buildings in the 5 villages)

| Level | Rule | Precision | Recall |
|---|---|---|---|
| 10 m pixel | – | 0.13–0.18 | 0.69–0.87 |
| 50 m cell (≥ 5% roof) | P>0.35 | 0.64 | 0.75 |
| 50 m cell (≥ 5% roof) | P>0.5 | 0.75 | 0.58 |

- So DW is a **settlement indicator, not a building detector**.

## 7. Published benchmarks (for client conversations)
**Built-up maps**
- Dynamic World paper: built precision ~86–92%, recall ~88–93% at a 50 m MMU.
- A 3-map comparison gives ~83% for built.
- WSF2015: 88.6%, vs GHSL: 69.4%.

**Change detection**
- OSCD: F1 ~0.42–0.55 for pretrained models; UCDNet self-reports 0.89.
- Hafner 2023 (S1+S2): F1 0.555.
- Open Buildings Temporal covers 2016–2023 only. No change F1 is published; a Nairobi check gave 96.75% OA on 154 cells.

**Takeaway:** no free 10 m product reaches 95% for *change*. That needs multi-signal evidence, object-level checks and high-res verification.

## 8. Agreed v2 methodology (no model training) to reach ≈95% precision
1. **Windows:** Dec–Mar dry season, year on year, plus a recent window (Jul–Nov) for the latest activity.
2. **Mask:** village polygon; exclude water and slopes over ~15° (radar layover); treat hilly villages separately.
3. **Six change signals per pixel:**
   - ΔP (DW built)
   - ΔVV (double bounce from a wall–ground corner reflector, which means a hard structure)
   - Δ(VV−VH) (building-type scattering vs vegetation volume)
   - ΔNDVI↓
   - ΔBSI↑ (bare soil)
   - ΔNDBI↑
4. **Baseline:** use each pixel's own history (e.g. 2019–2024 dry-season values) to get a mean and σ.
5. **Noise test:**
   - z = change ÷ that pixel's σ. A signal is "on" if z > 3, which is about a 0.13% one-sided chance of noise.
   - Worked example: σ 0.4 dB with +3 dB change gives z = 7.5, so real. σ 1.5 dB with +3 dB gives z = 2, so noise.
6. **Votes:** count how many of the 6 signals are on.
7. **Objects:** group pixels into connected components or SNIC objects (≥ 4 px, about 400 m²). Decide at object level, not pixel level.
8. **Persistence:** the change must hold for 3 or more consecutive months (monthly S1/DW). A CCDC-style step test is optional.
9. **Tiers:**
   - **A** = radar signal (ΔVV or Δ(VV−VH)) on + ≥ 4 signals + persistent. Expected ~90–95%+. Treat as "confirmed construction".
   - **B** = 3 signals + persistent. Expected ~75–85%. "Likely / site preparation". Verify on high-res before reporting.
   - **C** = 2 signals. Expected ~50–60%. Watch list; recheck next season.

   Radar is required for Tier A because clearing or replanting changes NDVI, BSI and DW but not double bounce. Pilot examples: Mulavoor hotspot 2 = A, Mookkannoor hotspot 2 (rubber replanting) = C, Maranalloor plots = B.
10. **Extra filters:**
    - Open Buildings v3 / Temporal (2023) to exclude already-built areas.
    - AlphaEarth Satellite Embedding (2017–2025) distance change as a 7th vote.
    - Esri/IO LULC 2025 as a cross-check.
11. **High-res verification:** Esri Wayback before/after (30–60 cm) for Tier A/B objects.
12. **Big houses:** object area plus a roof footprint from Wayback or Open Buildings.
13. **Backtest:**
    - Run the same pipeline on **2022→2023**, with truth from Wayback and Open Buildings Temporal.
    - Use Olofsson 2014 stratified sampling, about 200 samples per tier for 95% ± 3%.
    - Report precision and recall per tier. If Tier A precision is below 95%, tighten (e.g. z > 3.5, or 5 signals) and rerun.
14. **Village score for paint clients:** Tier A + B new-built ha (and count of large objects) per km². Also report recent activity and site-prep pipeline counts.

**The figures above are expected, not measured.** They only become real numbers after the backtest in step 13.

## 9. Status / next steps (not started; Karan has not yet confirmed)
- [ ] Implement the v2 pipeline (z-score, votes, objects, persistence, tiers) on the 5 pilot villages.
- [ ] Backtest 2022→2023 against Wayback to get the measured precision and recall per tier.
- [ ] Re-rank all 1,018 villages with v2 and produce a client shortlist (Ernakulam belt first).
- [ ] Export GeoTIFF/KML/GeoJSON of Tier A/B objects for clients.
- [ ] Optional: add the 524 town polygons.

## 10. Errors already solved (don't repeat)
- **Wayback capture date None:** the metadata URL needs a layer index (4/5/6/3).
- **DW asset path not found:** use `reproject('EPSG:32643', None, 10)`.
- **Band names:** `>` and `|` are invalid in band names; rename them.
- **`reduceResolution` with no default projection:** add `setDefaultProjection('EPSG:32643', None, 10)` first.
- **Old DEM is deprecated:** use `COPERNICUS/DEM/GLO30_2024_1`.
- **Connection resets in long `detail.py` runs:** just rerun.

## 11. GEE Code Editor version (Karan runs it himself on the company account)
`gee_code_editor/` contains:
- **`kerala_villages_upload.csv`:** all 1,542 polygons with WKT in lon/lat. Upload it as a table asset.
- **`kerala_builtup_v2.js`:** the full v2 pipeline as a Code Editor script:
  - per-pixel z-score against the 2019–2025 dry-season baseline
  - 6 votes, radar persistence in Jul–Nov 2026, and slope/water masks
  - Tier A/B/C objects, plus the v1 pilot rule for comparison
  - click a point to get a monthly DW/VV chart
  - exports: GeoJSON/KML objects, and (with `STATEWIDE=true`) village tier scores as CSV

  Not yet run or validated. Persistence is approximated by radar z > 2 in the recent window. Backtest it before quoting accuracy.

## 12. Karan's personal (student) GEE project, for learning/testing only
- Project ID: `gmp-demo-project-393576348` (number 257113435339). Registered as noncommercial.
- Asset path: `projects/gmp-demo-project-393576348/assets/kerala_villages`, already set in `kerala_builtup_v2.js`.
- Python: `export GEE_PROJECT=gmp-demo-project-393576348`
- Final client (commercial) runs must use the company or Sylithe project, not this one.

## 13. ⭐ FINAL TEAM METHODOLOGY (2 Dec 2026). THIS OVERRIDES §8
The team approved the final version (author: Sneha, with changes from Deepti's review on 1 Dec):
- `docs/FINAL_METHODOLOGY.docx` (original)
- `docs/FINAL_METHODOLOGY.txt` (plain text)

It has 20 steps in 6 stages (A set-up, B signals/baseline, C masks, D detection, E cleaning/tiers, F validation/outputs). Key differences from §8:
- **Months:** chosen per district from CHIRPS rainfall (< 50 mm) and S2 cloud-free share (≥ 60%) in ≥ 3 of 4 years. Only months good in **all 14 districts** are used. December may get dropped everywhere.
- **Baseline:** fixed seasons **2021–2024**. σ = SD of the 3 year-to-year diffs, with a floor at the p25 of σ within the terrain class.
- **Change:** z = (S2026 − S2025)/σ > 3, or > 4 for seasonally unstable pixels. Keep pixels with ≥ 2 of 6 votes. Sites are ≥ 400 m².
- **Masks:**
  - JRC water ≥ 50% plus DW water.
  - Coconut/plantation stands ≥ 1 ha (trees ≥ 0.6, NDVI ≥ 0.6, high VH). Homestead coconut is kept.
  - Slope > 30°, quarries (OSM).
  - Open Buildings plus "already built" (P ≥ 0.5 in ≥ 75% of 2023–24 months).
- **Terrain:** plain (< 5°) and hilly (≥ 10°) get separate thresholds and separate rankings. 5–10° is still open.
- **Persistence:** monthly series from Apr 2024 onward:
  - VV step jump stays ≥ 2σ for ≥ 3 consecutive months and in ≥ 80% of months after it.
  - NDVI must not recover.
  - DW P ≥ 0.3 in ≥ 80% of months and never < 0.2 for 2 consecutive clear months.
- **Shape filters:** roads (L/W > 4 and width < 15 m) are dropped; blocks > 1 ha go to review.
- **Site score** = mean votes × agreeing share × months persisted (capped at 6).
- **Tiers:** A = persistent radar jump + ≥ 4 signals; B = 3 signals + persistence; C = 2 signals.
- **Human check** of all A and B sites on Wayback.
- **Backtest:** 2022→2023 with baseline 2019–2021. Precision on 200 sites per tier; recall on 100 random 500 m cells.
- **Ranking:** percentile within terrain group of (confirmed ha, site count, recency = share in the last 6 months), averaged.

Open points are listed at the end of the document. `kerala_builtup_v2.js` implements the older §8 version and must be updated to match this document.

## 14. District run #1: Ernakulam (2 Dec 2026), final methodology
- **Code:** `district_run/scripts/`, in this order:
  - `s00_make_assets`
  - `s01_months`
  - `s02_base` (GEE image asset)
  - `s03_sites` (`_v2` = with M6)
  - `s04_series`
  - `s05_classify`
  - `s06_imagery`
  - `s07_drive`
  - `s08_page`

  Run each as `python3.14 <script> Ernakulam`. GEE project: `gmp-demo-project-393576348`.
- **Outputs:** `district_run/ernakulam/`:
  - `sites_all.csv` / `.geojson`
  - `village_ranking.csv`
  - `village_terrain.csv`
  - `sigma_floors.json`
  - `images/` (dated before/after chips)
  - `review/` (contact sheets)
  - `visual_check_claude.csv`
  - `page/`
- **Statewide month check:** `district_run/statewide_month_check.csv`, `good_months_by_district.csv`. Only **February** passes in all 14 districts.
- **Results:**
  - 13,900 raw sites → 13,655 rejected by persistence (mostly optical-only clearing with no radar step).
  - 11 Tier A, 56 Tier B, 178 Tier C.
  - 24 of 67 A/B sites have a Wayback image newer than the change.
  - Claude's first look at 17 sites: 7 building or construction, 2 not, 8 unclear.
- **Modifications M1–M6:** listed in `district_run/ernakulam/modifications.json`. M6 = minimum absolute change per signal, because the DW σ floor is only ~0.01.
- **Page:** https://claude.ai/artifact/FkU6TVtHYh2RMkZBowQy93
- **Drive folder:** `Kerala_Builtup_Ernakulam`
- **Concern:** recall looks low, because the radar 2σ site-level persistence check is strict. Tune it in the backtest.

## 15. ⭐ CURRENT WORK: Dynamic World-only pilot + L1 precision filter (3–7 Dec 2026)
Team decision (Deepti): use ONLY Dynamic World probabilities + images. Everything lives in
`district_run/ernakulam/dw_pilot/`. Full run-by-run log: `dw_pilot/OBSERVATIONS.md` (read it first).

### 15.1 Pipeline (final)
1. **DW rule** (`scripts/s36_run3.py`, function `run(code)`): per 10 m pixel
   - P(built) median of monthly means Jan/Feb/Mar 2025 < 0.30
   - median Jan–Mar 2026 − 2025 (minus village median change) ≥ 0.15
   - Feb 2026 − Feb 2025 ≥ 0.15
   - same-month rise ≥ 0.15 in ≥ 2 of Jan/Feb/Mar 2026
   - P(trees) falls; connected patch ≥ 4 px (400 m²)
2. **Features per patch** (s46/s47, s49): DW class probs + change, DW label frequency, Sentinel-2 Jan–Mar
   NDVI/NDBI/BSI/brightness/SWIR, Sentinel-1 VV/VH, 2 km built context, log area (32 features).
3. **L1 logistic regression** (C=0.3, liblinear, standardised; best of 14 models, s56). 14 non-zero weights:
   brightness_26 +1.25, log_area +0.67, d_bright +0.44, d_vh +0.32, ndbi_26 +0.28, ctx_built_2km −0.26,
   vh_26 +0.25, built_26_max +0.23, d_crops −0.22, d_built +0.16; intercept −0.28.
4. **Groups (plain areas, decided 4 Dec):** TOP ≥ 0.65 (~0.80 precision), HIGH 0.50–0.65 (TOP+HIGH ~0.71),
   KEEP 0.40–0.50, DROP < 0.40. Precision plateaus at ~0.80 above 0.65 (threshold sweep, s56/meeting PDF).
   Rolling villages need ≥ 0.80 for ~0.80 precision.
5. **Validation**: blind visual labels on Esri Wayback (Feb 2025 vs latest) + Sentinel-2 cards (s43).
   Labels: NEW / CLR (cleared site) = construction; VEG / NC = not; UNSURE dropped.

### 15.2 Village sets tested (all Ernakulam unless noted)
| Set | Villages | Terrain | Patches | Labels |
|---|---|---|---|---|
| Pilot | Karukutty, Parakkadavu, Mookkannoor, Kizhakkambalam, Kunnukara, Edavanakkad | plain | 416 | Parakkadavu 100 by Karan (human), rest Claude |
| Test A (batch2) | Manjapra, Thuravoor, Ezhikkara, Pallippuram, Nayarambalam | plain | 144 | all Claude |
| G1–G4 (groups) | 24 villages: Kuzhuppilly, Chellanam (plain) + 22 rolling (Kunnathunad/Kothamangalam/Muvattupuzha) | mostly rolling | 1,270 | Claude, stratified sample 51/group, weighted |
| P1–P4 (plain_groups) | 24 plain census-town units: Aluva, Paravur, Kanayannur, Kunnathunad+Kochi | plain towns | 706 | Claude, stratified sample ~50/group, weighted |
| Wayanad | Muttil South, Purakkadi, Kunnathidavaka, Edavaka, Sulthanbathery | hilly | 636 | Claude on S2 only (no Wayback after 2025), sample 63 |

### 15.3 Results (precision; recall within DW candidates)
| Set | DW rule only | p ≥ 0.40/0.41 | p ≥ 0.50 | p ≥ 0.65 (TOP) | p ≥ 0.80 |
|---|---|---|---|---|---|
| Pilot (6 plain, out-of-fold) | 0.42 | 0.69 | 0.71 | 0.80 (R 0.48) | 0.81 |
| Test A (5 plain) | 0.35 | 0.60 | 0.71 | 0.81 (R 0.33) | 0.82 |
| G1–G4 (24, rolling) | 0.44 | 0.51 | – | 0.63 (R 0.64) | 0.83 (R 0.48) |
| P1–P4 (24 plain towns) | 0.55 | 0.85 (R 0.70) | 0.87 | 0.93 (R 0.41) | 0.94 |
| Wayanad (hilly, est.) | 0.27 | 0.36 | – | 0.43 | – |
Calibration (72 px): P(built) < 0.2 → 0/24 roofs; 0.2–0.5 → ~19%. Random-block recall of DW rule ≈ 0.70 (162 blocks).
Claude vs human label agreement (Parakkadavu): 77/100 construction-or-not.
Tested and rejected: DW built ≥ 0.35, crop-decline rule, extra DW classes, XGBoost/LightGBM/RF/MLP, AlphaEarth embeddings (2025 only; no gain).

### 15.4 Key files
- Scripts: `district_run/scripts/s32`–`s67` (s36 DW rule, s43 cards, s46/s47/s49 features, s56 model zoo,
  s60/s62 L1 scoring, s63 groups, s66/s67 plain towns, s55/s56/s61 before/after pages, s65 group eval). Wayback helpers `wb.py`.
- Labels: `dw_pilot/human_check/final_labels_all_416.csv`, `batch2/claude_labels.csv`, `groups/G*/claude_labels.csv`,
  `plain_groups/P*/claude_labels.csv`, `wayanad/claude_labels.csv`, human: `human_check/app/human_labels.json`.
- Scores: `model_zoo/oof_scores.csv` (pilot out-of-fold), `batch2/scores_L1.csv`, `groups/G*/scores_L1.csv`, `plain_groups/P*/scores_L1.csv`.
- Metrics: `dw_pilot/results_detailed.csv`, `all_sets_metrics.csv`, `groups/groups_metrics.csv`, `plain_groups/plain_towns_metrics.csv`.
- Meeting doc: `PDF_Reports/7_DW_Pilot/meeting/Pipeline_Explained_paper.pdf` (B/W research style; results = pilot + Test A).
- Web check apps (local, python3 server.py): human_check/app :8765, batch2/app :8766, wayanad/app :8767, groups/web/app :8768.

### 15.5 Open points / next steps
- Karan asked to ANALYSE (not retrain) why rolling villages are weak: plantation (rubber/banana) clearing reads as built.
  A quick test showed adding rolling labels helps (G3 0.61→0.73 at 0.65) — NOT adopted, Karan said "don't train for now".
- Towns: recall is the weak side (P2 KEEP 9/10 real) — consider lower threshold for towns.
- Need human labels beyond Parakkadavu; hilly villages need own model; Ernakulam hilly (Neriamangalam, Ayyampuzha, Kuttampuzha) untested.
- Karan's style: Hinglish, short, tables; no Sylithe branding; research/B&W style for reports.
