# DW-only pilot - observation log

## Run 1 (3 Dec 2026): team rule as given
Villages (plain): Karukutty, Parakkadavu, Kunnukara, Kizhakkambalam, Mookkannoor, Edavanakkad.
Months: Jan, Feb, Mar, Nov; 2025 vs 2026; median of the 4 monthly DW means per year.
Rule: existing = built25 >= 0.3 & crops25 < 0.2; new strong = built25 < 0.3 & built26 >= 0.3 & crops fall;
new weak = 0.15 <= built26 < 0.3 & rise >= 0.15 & crops fall. Flag feb_ok = Feb26 - Feb25 >= 0.15.
Scripts: scripts/s32_dw_pilot.py, s33_dw_pilot_chips.py. Labels: labels_claude.csv (Claude, from Wayback + S2).

1. "Existing built" (built >= 0.3) covers ~45% of each village (e.g. Karukutty 10.1 of 21.9 km2). Kerala homesteads (houses under trees) give DW built 0.3 widely, so 0.3 is a low bar.
2. Crop check does nothing: crops prob is ~0.06 everywhere in these villages. The class that falls when a building comes is TREES (0.40 -> 0.30 typical).
3. New-built pixels per village: 276 (Edavanakkad) to 8,039 (Mookkannoor) = 3 to 80 ha in one year. Far too many to be real.
4. Most "new" patches only cross 0.3 by a small step: typical built 0.25 -> 0.35 (rise 0.10).
5. Image check of 69 sampled patches (>= 4 px), 63 judgeable:
   - all: 9 NEW (14%), +3 cleared sites (19%), +3 new building right next to patch (24%)
   - feb_ok = 1: 23% NEW, 39% incl. clearing/adjacent;  feb_ok = 0: 6% NEW
   - rise >= 0.15: 35% NEW, 65% incl. clearing/adjacent;  rise >= 0.20: 43% / 86% (n = 7)
   - size >= 15 px: 33% NEW;  < 15 px: 7%
   - false positives: 41 no change, 5 tree/veg change, 1 quarry, 1 road
6. Conclusion: the 0.3 threshold crossing alone is not a usable signal; the SIZE of the rise (>= 0.15) and the Feb check carry the information.

## Run 2 (3 Dec 2026): Karan's rule - base Feb 2025, later good months vs Feb25, +0.15, next 2 clear months must hold, Feb26 confirm
Script: scripts/s34_dw_feb_base.py. Outputs: v2_pixels_by_village.csv, v2_vs_v1_labels.csv, v2_patch_monthly_series.csv.
1. Confirmed pixels drop ~3x vs run 1 (122 - 2,536 px per village = 1 - 25 ha). "Temporary" (jump then fall back) is huge: 1k - 23k px.
2. On the labelled patches: confirmed (>=50% px) n=8 -> 3 NEW, 2 cleared, 1 adjacent, 2 no change (38% NEW, 75% incl. clearing/adjacent).
   But 5 of the 9 real NEW buildings are thrown out as "temporary".
3. Why: DW built has a strong SEASON cycle. November is about HALF of February everywhere (Karukutty village median: Feb25 0.26, Nov25 0.15, Nov26 0.13),
   March is highest. A real building (P014) reads Feb26 0.51 -> Nov26 0.15. So "next 2 months must hold" fails whenever Nov falls inside the window.
4. Whole-village drift: village median built Feb25 0.26 -> Feb26 0.33 (Karukutty), 0.17 -> 0.19 (Mookkannoor), Mar26 0.37 vs Mar25 0.28.
   So many no-change patches also pass "Feb26 - Feb25 >= 0.15" (e.g. P016 0.24 -> 0.42, P017 0.25 -> 0.42).
5. Fix for run 3: compare SAME month to same month only (Jan-Jan, Feb-Feb, Mar-Mar, Nov-Nov), subtract the village's own median change
   for that month (local drift), then require +0.15 and that it holds in at least 2 of Jan/Feb/Mar 2026.

## Calibration (3 Dec 2026): what does DW P(built) mean on the ground here?
Script: scripts/s35_calibration.py. 72 random pixels in the 6 villages, 12 per bin of base P(built) (median Jan-Mar 2025),
labelled BLIND on Esri Wayback Feb 2025 (10 m pixel square drawn). Labels: calib/points_labelled.csv.
| base P(built) | n | roof / part roof / paved | share built-up |
| 0.0-0.1 | 12 | 0 / 0 / 0 | 0% |
| 0.1-0.2 | 12 | 0 / 0 / 0 | 0% |
| 0.2-0.3 | 12 | 0 / 2 / 1 | 25% |
| 0.3-0.4 | 12 | 1 / 1 / 0 | 17% |
| 0.4-0.5 | 12 | 1 / 1 / 0 | 17% |
| >= 0.5  | 12 | 4 / 1 / 1 | 50% |
1. Below 0.2 there was no building in 24 of 24 pixels: "< 0.2 = clearly not built" holds.
2. 0.2-0.5 is a grey zone (homestead trees, yards, roof edges): only ~19% built-up. 0.3 is not a real boundary here.
3. Even >= 0.5 is built-up only half the time (n = 12, wide uncertainty).
4. Decision for run 3: keep base < 0.3 (most real new buildings in run 1/2 had base 0.18-0.26), but tag base < 0.2 as "was clearly empty".

## Run 3 (3 Dec 2026): Deepti option 3 + fixes (scripts/s36_run3.py, s37_run3_cards.py; outputs run3/)
Rule: base = median Jan-Mar 2025 < 0.3; now = median Jan-Mar 2026; rise (minus village drift) >= 0.15; Feb-Feb >= 0.15;
>= 2 of Jan/Feb/Mar same-month rises >= 0.15; trees fall; patch >= 4 px. Pending = Nov-Nov rise >= 0.15 only.
1. Village drift is tiny when measured per pixel (median change -0.01 to +0.01; Mar 2026 +0.04 in Mookkannoor).
   CORRECTION to run 2 note 4: the +0.07 was the shift of the village median LEVEL, not the median per-pixel change. Drift removal barely matters.
2. Funnel (Karukutty): base < 0.3 116,083 px -> rise >= 0.15 4,970 -> Feb check 4,489 -> persist 3,801 -> trees fall 3,739 -> patch >= 4 px 3,664.
   The 0.15 rise does almost all the work; trees-fall and size remove ~2% each.
3. Confirmed area: Karukutty 37 ha, Parakkadavu 30, Kunnukara 6, Kizhakkambalam 8, Mookkannoor 46, Edavanakkad 0.6. Still too much for one year.
4. On the run-1 labelled patches: keeps 5 of 9 real NEW (P014, P038, P050, P052, P053); loses P028, P037, P055, P057.
5. Fresh random sample of 40 confirmed patches (blind labels, run3/labels_claude.csv), 38 judgeable:
   NEW 5 (13%), cleared site 7, new building next to patch 3 -> construction-related 15 (39%);
   false: 9 vegetation (trees cut, plots planted), 14 no visible change.
6. Main false positive: TREE CUTTING / plot planting. DW raises "built" when trees go and soil shows.
   Patch size does not help (construction share 35% for 4-9 px, 36% 10-29 px, 56% >= 30 px).
7. Next: use the other DW classes (bare, grass, crops, shrub) to separate "trees -> building" from "trees -> soil/crop", then measure recall on random cells.

## Other DW classes as a filter (3 Dec 2026): scripts/s38_class_signature.py, class_signature.csv
107 labelled patches (run-1 + run-3 samples). Median change 2025 -> 2026:
| group | trees | crops | shrub | bare | built |
| construction (NEW/CLR/NEAR), n=30 | -0.17 | -0.017 | +0.005 | +0.003 | +0.22 |
| VEG (trees cut / planted), n=14   | -0.20 | -0.006 | +0.023 | +0.006 | +0.18 |
| no change, n=55                   | -0.11 | -0.007 | +0.010 | +0.002 | +0.13 |
1. Bare, grass, crops, shrub change by < 0.03 in every group: DW puts the lost tree probability almost entirely into BUILT, even when trees are cut and soil shows.
2. Rule search on run-1 labels (train) gave F1 0.73 (built rise >= 0.18 + crops fall or shrub < 0.03), but on run-3 labels (test) only F1 0.44-0.47
   (precision 0.41-0.44 vs 0.39 without it). The extra classes do not generalise.
3. Decision: keep run-3 rule unchanged as the final DW-only rule. DW alone cannot separate tree cutting from construction; that needs radar or very-high-res images.

## Evaluation on random cells (3 Dec 2026): scripts/s39_recall_cells.py, eval/blocks_labelled.csv
18 random 300 m cells (3 per village) = 162 blocks of 100 m. Every block labelled BLIND on Wayback before/latest
(new roof = NEW, new cleared/built-up site = CLR). Prediction = block holds >= 1 run-3 confirmed pixel.
- truth: 4 NEW blocks, 6 CLR blocks, 152 no change. Detector flagged 18 blocks.
- new building + cleared site: TP 7, FP 11, FN 3, TN 141 -> precision 0.39, recall 0.70, F1 0.50, accuracy 0.91
- new building only:           TP 2, FP 16, FN 2, TN 142 -> precision 0.11, recall 0.50, F1 0.18
- consistent with the patch sample (13% new building, 39% construction-related).
- missed: one new house under construction (C07 B2), one new house (C18 A2), one small clearing (C06 C3).
Caveat: 10 positive blocks only, so recall has a wide error bar (roughly 0.4 - 0.9).

## Human check, Parakkadavu (3 Dec 2026): 100 of 100 patches labelled by Karan in the local app
- NEW 21, CLR 11, VEG 14, NC 54 -> precision new building 21%, construction-related 32% (Claude sample estimate was 13% / 39%).
- Rule tier: High (rise >= 0.25 and Feb >= 0.25) 12 of 15 = 80%; Medium 26%; Low 17%.
- Patch size: 400-1,000 m2 12%; 1,000-3,000 m2 22%; >= 3,000 m2 67%.
- Agreement with Claude's labels on the 10 shared patches: 9 of 10 (new / construction / no-construction).

## All 416 patches labelled (3 Dec 2026): human (Parakkadavu 100) + Claude (316); human_check/final_labels_all_416.csv
- NEW 96, CLR 78, VEG 62, NC 176, UNSURE 4 -> precision construction 42%, finished new building 23%.
- By village: Kizhakkambalam 68%, Mookkannoor 51%, Karukutty 36%, Kunnukara 33%, Parakkadavu 32% (human), Edavanakkad 0% (2 patches).
- High tier 68%, Medium 45%, Low 22%; >= 3,000 m2 67%, 1,000-3,000 38%, < 1,000 24%.
- High tier OR >= 3,000 m2: 140 patches, precision 66%, keeps 92 of 174 construction patches.
- Claude vs human on Parakkadavu: 77/100 agree on construction-or-not.
- One-page summary: PDF_Reports/7_DW_Pilot/DW_Pilot_Accuracy_OnePage.pdf

## Threshold tuning on the 416 labelled patches (3 Dec 2026): scripts/s46_patch_all_classes.py, threshold_tuning/
Features per patch: all DW classes, median Jan-Mar 2025/2026, Feb 2025/2026 (patch mean and max).
Single-feature AUC (construction vs not): patch area 0.72, bare 2026 0.71, built rise 0.70, Feb rise 0.66; built 2026 level 0.48, crops change 0.46, trees change 0.44.
Deepti's ideas: built 2026 >= 0.35 -> precision 42% (no gain); crops fall -> 43% (crops ~0.06 everywhere; only a >= 0.02 fall gives 58% but keeps 29%).
Best simple rules (all labels / human-only Parakkadavu):
  rise >= 0.20                 57% / 43%, keeps 70% of construction
  area >= 2,000 m2             62% / 57%, keeps 67%
  rise >= 0.20 & area >= 1,000 60% / 48%, keeps 66%
Precision only rises by dropping detections: ~60% costs a third of the true sites. Human-only precision is 8-15 points below the mixed figure.

## Precision study: ML ranking + Claude visual filter (3 Dec 2026): scripts/s47, s48; threshold_tuning/model_*.csv, precision_curves.png
Features per patch: DW probabilities, DW label frequency, S2 Jan-Mar indices (NDVI, NDBI, BSI, brightness), S1 VV/VH, 2 km built context.
Leave-one-village-out (train 5 villages, predict 6th). Logistic regression with all features best: AUC 0.82 (human-only 0.83).
- keep top 50% by score: precision 68% (all labels) / 58% (human), keeps 80% / 91% of construction
- keep top 30%: precision 77% / 67%, keeps 55% / 63%
Strongest features: 2026 brightness and its rise (new roofs / bare soil are bright), NDBI, patch size, radar VH rise.
DW label frequency added nothing; DW probabilities alone already give AUC 0.79.
Human-labelled Parakkadavu (true test, n=100, 32 construction):
  all 32% | Claude visual 'construction' 64% (keeps 21) | model top 50% 55% (29) | model top 50% AND Claude 67% (20)
  model top 30% 69% (20) | model top 30% AND Claude 75% (15)

## Batch 2: pipeline on 5 new plain villages (3 Dec 2026): scripts/s49, s50; batch2/
Villages: Manjapra (Aluva), Thuravoor (Aluva), Ezhikkara (Paravur), Pallippuram (Kochi), Nayarambalam (Kochi).
Pipeline: DW run-3 rule -> 144 patches -> logistic model trained on the 412 labelled batch-1 patches -> KEEP top 50 % (score >= 0.367), HIGH top 30 % (>= 0.604).
Result: HIGH 26, KEEP 23, DROP 95. Claude labelled all 144 blind (score not shown):
- DW rule alone: precision 35 % (51 construction / 144)
- Pipeline KEEP+HIGH: precision 61 %, keeps 30 of 51 (59 %)
- Pipeline HIGH:      precision 81 %, keeps 21 of 51 (41 %)
- DROP set still holds 21 construction patches (22 % of dropped) - mostly small clearings in Thuravoor/Manjapra.
Web app: batch2/app (localhost:8766, START_BATCH2_CHECK.command) shows pipeline vs Claude vs human with live confusion matrix.

## Wayanad, 5 hilly villages (3 Dec 2026): scripts/s52, s53; wayanad/
Muttil South, Purakkadi, Kunnathidavaka, Edavaka, Sulthanbathery. DW rule -> 636 patches (vs 144 in 5 plain villages).
Pipeline (model trained on plain Ernakulam): HIGH 323, KEEP 135, DROP 178. Score distribution shifted up: 2 km built context is ~1/3 of
the plain villages (0.085 vs 0.28) and this feature has a negative weight, so rural hilly patches score high. Expect lower precision than plain.
Esri Wayback has NO capture after 2025 for 627 of 636 patches (2025 baseline is Jan/Apr 2025, or 2022/2023 in places), so visual
validation is not possible from Wayback; no precision is claimed. Human check via Google satellite / field needed.
Wayanad eval (S2-only, Claude blind, stratified 27 HIGH / 18 KEEP / 18 DROP; 58 judged): change seen HIGH 43%, KEEP 17%, DROP 6%.
Scaled to 636: DW only 27% precision; KEEP+HIGH 36% (recall 0.94); HIGH 43% (recall 0.81, F1 0.57). Ranking works, cut-offs too loose for hilly villages.
One-pager: PDF_Reports/7_DW_Pilot/Wayanad_Pipeline_Accuracy_OnePage.pdf

## SOTA search (4 Dec 2026): model zoo (s56) + AlphaEarth foundation embeddings (s58, s59)
14 classifiers, leave-one-village-out: best L1 logistic AUC 0.827, P@R0.80 69% (current LR 66%); RF/XGBoost/LightGBM/MLP not better (~400 labels).
AlphaEarth (GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL, 2024 and 2025 only; no 2026 yet): alone AUC 0.70-0.76; added to ours no gain (0.82).
Annual 2025 embedding mixes before/after of our Feb25-Feb26 window. Open Buildings Temporal ends 2023 - not usable for 2025-26.
80% precision is reachable only by keeping fewer patches (L1 top ~25%, recall ~0.48) or adding a visual/VHR check.

## Groups G2-G4 (6 Ernakulam villages each, mostly rolling terrain), 4 Dec 2026: scripts/s63, s64, s65; groups/
L1 trained on 556 labelled plain patches. Claude blind stratified sample (24 HIGH/15 KEEP/12 DROP per group), scaled.
All 3 groups: DW 43% | KEEP+HIGH 50% | HIGH (>=0.65) 60% | TOP (>=0.80) 81%, recall 0.50.
HIGH drops from 80% (pilot) to ~60% in rolling villages (plantation clearing). New TOP cut-off 0.80 gives 78-85% per group and
81-82% on the 6+5 plain sets too. G1 GEE job hung once; restarted.
G1 added (Kuzhuppilly..Thrikkariyoor, 180 patches): HIGH 88%, TOP 100% (33 kept). All 4 groups (24 villages, 1270 patches): DW 44% | KEEP+HIGH 51% | HIGH 63% | TOP>=0.80 83%, recall 0.48.

## Plain census-town groups P1-P4 (7 Dec 2026): scripts/s66, s67; plain_groups/
24 plain 'town/unnamed' units: P1 Aluva, P2 Paravur, P3 Kanayannur, P4 Kunnathunad+Kochi. 706 DW patches.
L1 trained on 556 plain patches; thresholds Top>=0.65, High>=0.50, Keep>=0.40. Claude blind stratified sample (16 Top/12 High/10 Keep/12 Drop), weighted.
All 4: rule 0.55 | p>=0.40 0.85 (R 0.70) | p>=0.50 0.87 (R 0.58) | p>=0.65 0.93 (R 0.41) | p>=0.80 0.94.
Per group Top: P1 0.94, P2 1.00, P3 1.00, P4 0.81. Towns have more real construction (rule alone 0.43-0.72) than villages.
DROP still holds 10-50% construction (P2 KEEP 9/10 construction) -> recall is the weak side in towns.

## Decision 8 Dec 2026
Expected-count (score-band rate) method tested on plain (est. 834 vs actual 829) but NOT adopted. Karan: go with the precision/recall trade-off (threshold tiers) instead.
- 8 Dec: KRK-006 relabelled VEG->CLR (plotted layout + new road, Karan's Google Earth check). Backup final_labels_all_416.bak_20261208.csv
- 8 Dec: re-checked all 133 plain FPs (p>=0.40); 16 relabelled (+KRK-006 earlier = 17) to NEW/CLR (plotted layouts, new roofs). List: scratchpad fprev/revisions.csv copied to dw_pilot/label_revisions_20261208.csv
- 8 Dec: full visual recheck of all 412 pilot patches (Wayback 2025 vs 2026). 27 further corrections, list in dw_pilot/label_revisions_pilot_full_20261208.csv

## Missed built-up (infill) branch, pilot 6 villages (8 Dec 2026): scripts/s72_infill_candidates.py, dw_pilot/infill/
Looks ONLY outside existing DW patches (+20 m). S2 brightness change z>=2.5 vs village, persists >=2 of Jan-Mar, NDVI drop or VH up;
then d_bright>=0.04, bright_26>=0.10, d_ndvi<=-0.05, d_vh>=0, area>=300 m2. 329 candidates, all checked by Claude on Wayback 2025/2026.
Result: 265 NEW + 4 CLR = 269 real new buildings missed by DW rule; 34 RENO (roof renovation of existing house), 21 NC, 5 UNSURE (no 2026 Wayback).
Precision (NEW+CLR) 0.83. Web app: infill/app (python3 server.py, port 8769). Nothing in existing outputs changed.

## 9 Dec 2026: combined pipeline on all 59 Ernakulam plain units
- Branch A (DW rule + L1, re-scored with combined_pipeline/model/model_L1.json; pilot+TestA out-of-fold): 1,626 patches, 884 judged.
  Weighted @0.50: P 0.81 R 0.61 (TP 515 FP 121 FN 330 TN 654); @0.40 P 0.77 R 0.69; @0.65 P 0.87 R 0.44.
- Branch B (infill) run on 53 non-pilot plain units: 30,768 candidates -> 3,633 selected; 1,356 flagged existing (OB 2023).
  280-patch stratified sample (220 new list / 60 repaint list), Claude visual: RENO 136, NEW 101, NC 31, CLR 7, UNSURE 4, VEG 1.
  53 units weighted: rule P 0.33; after OB removal P 0.48 R 0.92. Pilot 6 was P 0.83 / 0.89 -> infill rule does NOT transfer to towns (roof repaint dominates).
  L1 on Branch B: AUC 0.46 (no help). Single features: d_ndvi AUC 0.33, bright_before 0.38 (inverse), area 0.65.
- Portal: combined_plain/web (python3 server.py -> http://localhost:8770). Data: s75-s79, s78 builds patches.json.

## 9 Dec 2026: Branch A final verification (plain, 59 units)
- Re-checked every FN (149) and FP (85) at cut-off 0.50 on Wayback 2025/2026: 26 FN were not construction, 7 FP were construction -> labels v2 (A_verify/verified.csv, branchA_scored_v2.csv).
- Weighted @0.50 (v2): P 0.82 (95% CI 0.78-0.86), R 0.68 (0.61-0.75); @0.40 P 0.77 R 0.77; @0.65 P 0.88 R 0.49. Rule-only P 0.47.
- Held-out units (never in training) @0.50: P 0.85 R 0.58; training units (OOF) P 0.74 R 0.68.
- FN profile: smaller (median 1500 vs 3450 m2), darker roof in 2026 (bright_26 0.071 vs 0.086), denser 2 km context. FP: 44 NC + 34 VEG (crop beds / trees cut to crop).
- Retrain on all 884 plain labels (unit-held-out 5-fold): AUC 0.846 -> 0.860; @0.50 P 0.81 R 0.76 (recall +7 pts). Raising min area hurts recall (>=1000 m2 drops 82 of 450 construction).
