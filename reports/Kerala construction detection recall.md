# Sharpen scoring, then measure recall honestly

**Bottom line.** Most false negatives in the current detector come from three structural choices. **Patch-mean features** dilute a 1–2.5-pixel roof. **Dynamic World (DW) P(built)** was trained on 50×50 m clusters, so it barely moves for one house. **Branch B has no learned score**, so it cannot trade repaints (RENO) against new houses. The cheapest fix replaces patch means with per-pixel multi-year z-scores reduced by max/P90/count. It adds S1 and per-date persistence votes, trains a real NEW-vs-RENO score for B, and calibrates cut-offs per agro-ecological domain. Precision and recall of 0.70 *at the same time* is realistic per 30 m cell, for cleared or built plots of 300 m² or more, and for village ranking. **For isolated 80–250 m² houses under palms it is beyond the published state of the art for free 10 m data.** The best new-building change score in SpaceNet 7, at 4 m with near-perfect labels, was only 0.20 ([Van Etten et al. 2021](https://arxiv.org/pdf/2102.11958)). The current "recall 0.86–0.89" is *relative* recall against what A∪B found. True recall is unmeasured and probably about 0.6–0.7. Only a stratified probability sample of about 2,000–2,500 cells, including unflagged land, can settle it with a ±0.12 CI. The whole programme fits free data, GEE, a Mac CPU and free Kaggle GPU hours. One risk needs action now: **Esri Wayback imagery as model input for a commercial paint client violates Esri's published AI-extraction conditions**, so any VHR verifier needs licensed imagery or written permission.

Notation. *[Lit]* marks a number from a cited publication. *[Est]* marks this report's own estimate or calculation. *[Proj]* marks a project measurement from your own pipeline.

---

## 1. The current system sits near free-data SOTA in Ernakulam but is unproven elsewhere

### Executive summary

Branch A reaches precision 0.74 and recall 0.66 at cut-off 0.50 in Ernakulam, with a village-held-out AUC of 0.82 [Proj]. That already beats a 2026 DLR Sentinel built-up mapper, which scored F1 0.59 (P 0.51, R 0.63) for *static* mapping in Africa ([DLR, JAG 2026](https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf)). The weaknesses are elsewhere.

**Generalisation.** In Thrissur, combined precision falls to 0.47 and the A rule to 0.19 in paddy/wetland [Proj]. That is a textbook domain shift, and blocked cross-validation (Roberts 2017) plus an area-of-applicability (AOA) check would have flagged it.

**Recall.** DW's 50 m minimum mapping unit and the patch-mean features structurally miss canopy houses ([Brown et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9184477)).

**Branch B.** It has no score, and 80 of its 84 false positives are repaints [Proj].

**The fix.** The highest-yield changes are per-pixel z-score features with max/P90 pooling, multi-year baselines, S1 and persistence votes, a learned B score, and per-domain calibration. Super-resolution and generic foundation models are low-yield. A VHR footprint verifier is high-yield, but it is licence-blocked if built on Wayback.

**Realistic targets [Est].** Per-house P = R = 0.70 is unlikely to be reached. Per 30 m cell, or per plot of 300 m² or more, about 0.65–0.75 on both is reachable. Village-rank Spearman ρ ≥ 0.7 is the decision-relevant target.

### Rating table

| Dimension | Score (1–10) | Current A+B | Published reference point |
|---|---|---|---|
| Recall potential | **5** | Relative recall 0.86–0.89 [Proj] is an upper bound; true recall is probably 0.6–0.7 [Est]. DW 50 m MMU and patch means miss isolated houses | SpaceNet 7 change score 0.20 at 4 m ([Van Etten 2021](https://arxiv.org/pdf/2102.11958)); S1 single-track finds 22–43% of new buildings ([RG 359958046](https://www.researchgate.net/publication/359958046_Automatic_Detection_of_New_Building_Construction_from_Sentinel-1_Multi-temporal_Imagery)) |
| Precision | **5** | 0.74 (A, Ernakulam); 0.60 on unseen villages; 0.47 in Thrissur; B 0.49 [Proj] | DLR S2 static mapping P 0.51 ([DLR 2026](https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf)); Microsoft VHR footprints P 0.948 in South Asia ([MS](https://github.com/microsoft/GlobalMLBuildingFootprints)) |
| Generalisation to new districts | **4** | AUC 0.82 is within one district; Ernakulam→Thrissur collapses | R² fell from 0.53 under random CV to 0.14 under spatial CV in Ploton 2020 (as quoted in [arXiv 2605.13689](https://arxiv.org/pdf/2605.13689)) |
| Cost | **9** | Free S1/S2/DW, GEE noncommercial, Mac CPU, about 1,800 labels | Google's S2 building model needs a TPU-scale 500k-step training run ([Sirko 2023](https://arxiv.org/html/2310.11622v2)) |
| Explainability | **8** | Rules plus L1 logistic on 32 named features | CNN/transformer change detection is opaque by comparison |
| Scalability (~1,000 villages) | **7** | GEE-native and statewide-capable, but each domain needs labels, thresholds and an AOA check | Global products lose F1 by 0.18–0.30 against locally tuned mappers in rural and vegetated areas ([DLR 2026](https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf)) |
| **Overall** | **~6** | Near free-data SOTA in its home domain; accuracy claims are not yet defensible | — |

The scores are expert judgement anchored to the cited benchmarks. No published rubric exists.

---

## 2. Max-pooled per-pixel z-scores beat every exotic idea on recall per unit effort

The causes of the misses tell you which fixes will work. A 100–250 m² roof covers 1–2.5 Sentinel-2 pixels. Averaged into a 10–30 px patch, its brightness or NDBI signal is diluted 5–20×. That matches the NDVI_2026 of 0.56–0.73 seen in missed canopy houses [Est from note arithmetic].

No study compares max with mean pooling for 10 m small-building change, so this is a literature gap. The indirect evidence all points one way. Object means smooth out detail ([arXiv 2204.00951](https://arxiv.org/html/2204.00951v2)), and pixel classifiers match or beat object-mean classifiers (83.2% vs 76.8% OA in [Immitzer 2016](https://www.mdpi.com/2072-4292/8/3/166)). The "a patch is positive if any pixel is a house" framing is multiple-instance learning, where max or noisy-OR pooling is standard.

**Multi-year baselines** fix the north-Kerala laterite and cashew false positives at their source. Dry-season brightness that recurs every year has a high per-pixel mean, so its z-score is low. That lets you lower thresholds elsewhere without readmitting those false positives. Regional threshold calibration lifted F1 from 0.763 to 0.803 in a 2026 S1 under-canopy study ([Nazyrova 2026](https://www.mdpi.com/2078-2489/17/8/759)).

**Sentinel-1** is the only cloud-free dense series. Its literature support for single houses is weak, so treat it as a vote, not a detector.

**Satellite Embedding (AlphaEarth)** and super-resolution have the weakest evidence. AlphaEarth is an annual summary trained for land-cover semantics, and Google's own change tool warns it flags changes that are not visible in imagery ([Google detect-change doc](https://developers.google.com/maps/documentation/earth/detect-change)). In a downstream building benchmark, **no super-resolution model beat bilinear interpolation**: SEN2SR IoU 0.349 vs bilinear 0.352 ([Hollendonner, TU Wien 2025](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)). Per-date super-resolution also hallucinates *differently* on each date, which manufactures exactly the B-type false positives you are trying to kill.

### Ranked table of FN-reduction ideas

All ΔRecall and ΔPrecision values are **[Est]**: rough expectations at a fixed operating point, relative to the current A∪B. They are not published effects. The "Lit anchor" in the references column is what the estimate leans on.

| # | Idea | Exp. ΔRecall | Exp. ΔPrecision | Effort | Data | References / Lit anchor |
|---|---|---|---|---|---|---|
| 1 | **Sub-patch scoring.** Per-pixel Δ z-scores for brightness, BSI, NDBI and NDVI (2026 vs 2023–25 μ/σ), pooled per patch as max, P90 and count(z>3). Connected components split big patches (≥2–4 px). Retrain L1 | **+0.08 to +0.15** (canopy houses) | −0.02 to −0.05 alone; ~0 with #3 | 2–3 d | S2 SR Jan–Mar 2023–26, GEE | Object means lose detail ([2204.00951](https://arxiv.org/html/2204.00951v2)); pixel ≥ object ([Immitzer 2016](https://www.mdpi.com/2072-4292/8/3/166)); no direct study |
| 2 | **Multi-year baseline plus laterite gate.** z vs 2023–25 instead of 2025 alone; hard gate "2026 > max(2023, 2024, 2025)" in the north laterite stratum; fixed 15 Jan–15 Mar window every year | +0.03 to +0.06 (via lower cut-offs) | **+0.05 to +0.10** in the north | 1–2 d | Same composites | Recurring-season logic; no Kerala-specific study |
| 3 | **Per-date persistence.** Change seen in ≥2–3 clear S2 dates in Jan–Mar 2026 and absent in ≥2 dates in 2025; S1 ΔVV sustained Oct 2025–Mar 2026 | +0.03 to +0.05 (lets per-date thresholds drop) | **+0.05 to +0.10** | 2 d | S2 per-date, S1 GRD | Multi-frame mIoU 71.7→76.7 ([Sirko 2023](https://arxiv.org/html/2310.11622v2)); BFAST notes a single cloud outlier rarely triggers a break ([RG 352331509](https://www.researchgate.net/publication/352331509_Sub-annual_tropical_forest_disturbance_monitoring_using_harmonized_Landsat_and_Sentinel-2_data)) |
| 4 | **Adaptive thresholds by stratum.** Isotonic/Platt calibration per (built-context density × north/south × domain) | +0.03 to +0.06 | +0.02 to +0.05 | 1 d | Existing labels plus new domain labels | Regional calibration F1 0.763→0.803 ([Nazyrova 2026](https://www.mdpi.com/2078-2489/17/8/759)) |
| 5 | **S1 per-pixel votes.** ΔVV (dB), ΔVV/VH, ΔGLCM contrast/entropy (3×3), ascending and descending combined, Dec–Mar only | +0.03 to +0.06 (metal/concrete roofs) | ±0.02 (palm-edge double-bounce FP) | 2 d | `COPERNICUS/S1_GRD` | GLCM contrast top feature, F1 0.80 under canopy ([Nazyrova 2026](https://www.mdpi.com/2078-2489/17/8/759)); single-track 22–43% ([RG 359958046](https://www.researchgate.net/publication/359958046_Automatic_Detection_of_New_Building_Construction_from_Sentinel-1_Multi-temporal_Imagery)) |
| 6 | **Recall-first Branch C.** Union of S1 rise >2–3 dB, BSI/NDBI rise with NDVI drop, and embedding-angle top 2–3%, inside a 150 m buffer of roads/built-up. Used as a sampling stratum and active-learning pool, not as output | +0.05 to +0.10 **of union recall** (after scoring) | Negative unless scored by the stacker | 2 d | GEE | No published recall for any of the three signals on small houses |
| 7 | **Temporal break methods.** CCDC on S1 VV/VH 2023–26 (break magnitude as a vote); CCDC on S2 only as a weak vote; LandTrendr ≈ #2 | +0.01 to +0.03 | ~0 | 2–3 d | GEE `Ccdc` | CCDC/BFAST/LandTrendr evidence is forest or block-level ([Geocarto 2025](https://www.tandfonline.com/doi/full/10.1080/10106049.2025.2489526); [RSE 2022](https://www.sciencedirect.com/science/article/abs/pii/S0034425722001079)) |
| 8 | **Active learning plus spatial CV.** 60% uncertainty, 20% diversity and 20% probability holdout per round; leave-district-out CV; AOA mask | Indirect: +0.05 to +0.10 in new districts | +0.10 to +0.25 in new districts (Thrissur) | 3–5 d labelling per domain | Portal plus candidates | AL metric choice "less critical" ([Růžička 2020](https://arxiv.org/abs/2008.11201)); block CV ([Roberts 2017](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)); AOA ([Meyer & Pebesma 2021](https://arxiv.org/abs/2005.07939)) |
| 9 | **VHR footprint verifier (B stage 2).** Fine-tuned UNet/Eff-UNet footprints per date, object IoU matching with ±3–5 px tolerance, AnyChange SAM-cosine as a feature | ~0 (may lose 10–15% of true NEW) | **B: 0.49 → 0.72–0.88** | 5–8 d | Licensed VHR (**not** Wayback for commercial use) | Scenario arithmetic; MS South Asia P 0.948 / R 0.767 ([MS](https://github.com/microsoft/GlobalMLBuildingFootprints)) |
| 10 | **Foundation-model features.** Galileo-Tiny, Clay or Prithvi-EO-2.0 frozen per-date embeddings plus difference vector, fed to the L1 model | 0 to +0.03 | 0 to +0.03 | 2–3 d | computePixels chips, CPU | UNet ≈/≥ most GFMs on change at full labels ([PANGAEA](https://arxiv.org/html/2412.04204v2)); Galileo targets 1–2 px objects ([arXiv 2502.09356](https://arxiv.org/abs/2502.09356)) |
| 11 | **Small change-detection network on S2 chips.** Siamese UNet / TinyCD, fixed 2025→2026 order | 0 to +0.04 | 0 to +0.03 | 4–6 d plus Kaggle GPU | Needs pixel or point masks | TinyCD 0.29M params, F1 drops 90.3→56.7 when the image order is swapped ([arXiv 2507.15578](https://arxiv.org/pdf/2507.15578)) |
| 12 | **Sub-pixel unmixing** (RF regression on synthetic mixtures) | +0.02 to +0.04 | ~0 | 4–5 d | GEE | Built fraction MAE 0.13 / RMSE 0.18 at 20 m, not validated at 10 m ([Schug 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7294740/)) |
| 13 | **Super-resolution** (SEN2SR, S2DR3, LDSR) | ≤0 | **Negative** (hallucination differs per date) | 3 d | GPU for full models | No SR beat bilinear for buildings ([Hollendonner 2025](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)) |
| 14 | **InSAR coherence** (HyP3) | ~0 at house scale | — | 3+ d | ASF HyP3 | 40–80 m pixel spacing ([ASF](https://hyp3-docs.asf.alaska.edu/guides/insar_product_guide/)); too coarse for single buildings ([EJRS 2026](https://www.tandfonline.com/doi/full/10.1080/22797254.2026.2657624)) |

Ideas 1–4 together are the core package. They cost about a working week and target the documented FN mechanism directly. **[Est]** Combined, they could move true per-cell recall from about 0.6–0.7 to about 0.70–0.78 at constant precision. Treat that number as a hypothesis for Experiment 1, not a promise.

---

## 3. Branch B needs a "was it already a roof?" score, not a better brightness rule

Every Branch B false positive shares one property: a repainted roof is a *genuine* spectral change at an *already-built* location. Generic change detectors, foundation models and Open Buildings presence therefore cannot separate it from NEW. The probe confirms this: Open Buildings Temporal 2023 building_presence gave **AUC 0.49** for NEW vs RENO [Proj]. That product is a Sentinel-2 student model ([Sirko 2023](https://arxiv.org/html/2310.11622v2)), and Google documents its presence values as uncalibrated confidences ([GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1?hl=en)). The quick 11-feature logistic reached **0.62** [Proj].

The learned score must encode four physical differences between NEW and RENO, which together form the feature design:

- **Prior built-up state.** A repainted roof was a roof in every prior year. A new house was soil, vegetation or a cleared plot.
- **Spectral direction.** Repaint changes visible-band hue and albedo while SWIR and NDVI stay put. New construction drops NDVI and raises SWIR or BSI first.
- **Footprint growth.** A new house enlarges the bright object. A repaint keeps it the same size.
- **Surroundings.** A new house usually shows freshly cleared ground around it in 2026; repaints do not. This is a physical argument [Est], not a published result.

| Feature group (≈20–25 features) | Concrete features | Why it separates NEW from RENO |
|---|---|---|
| Prior built-up state | Per-pixel max and mean DW P(built) 2020–2025 and its trend; count of years with DW top-1 = built; 2023 OB-Temporal presence and fractional count (as context, not alone); 2024 embedding similarity to a "settled" centroid | RENO is high in every prior year; NEW is low until 2025–26 |
| Spectral change direction | Δ in each band, ΔNDVI, ΔBSI, ΔNDBI, Δ(B4/B3, B2/B3) hue ratios, ΔSWIR/ΔVIS ratio, change-vector angle | Repaint = visible-band hue/albedo change at stable SWIR/NDVI |
| Multi-year z-scores | z of brightness, BSI and NDVI vs 2023–25 baseline, pooled max/P90 | NEW exceeds all prior years; RENO roofs were already bright |
| Object geometry | Area of the z>3 object in 2026 vs area of the "bright/built" mask in 2025; IoU between them; compactness | NEW grows a footprint; RENO keeps the same outline |
| Ring context | ΔNDVI and ΔBSI in a 10–30 m ring around the object | New houses come with cleared surroundings |
| S1 structure | ΔVV, ΔVH, ΔVV/VH, ΔGLCM contrast | A new wall or corner reflector raises VV; paint does not ([Gu et al. 2026](https://www.sciencedirect.com/science/article/abs/pii/S2352938526000261)) |
| Persistence and timing | Number of 2026 dates with the change; first date seen; S1 change date | A repaint is a step change in one dry season; construction ramps over months |
| Optional embedding delta | Galileo-Tiny per-date embedding difference (PCA to 8–16 dims) | Small-object-oriented model ([Galileo](https://arxiv.org/abs/2502.09356)) |

**Model choice.** Run two models side by side. The first is an L1 logistic on standardised features: explainable, and consistent with Branch A. The second is a shallow gradient-boosted tree (depth 3, ≤300 trees, monotone constraints such as "higher prior P(built) → lower P(NEW)") to capture interactions like "bright change *and* stable footprint". Keep the GBM only if it beats L1 by at least 0.03 AUC under blocked CV. Calibrate the output with isotonic regression per domain.

**Training protocol.**

1. Assemble the labelled B candidates as NEW, RENO and other-FP. The RENO class needs about 150–250 examples per domain, since the AUC standard error is about 0.03 at 200 positives under the Hanley–McNeil approximation [Est].
2. Add hard negatives mined from the Branch C pool.
3. Run village-blocked CV within each district and leave-one-district-out CV across districts ([Roberts 2017](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)).
4. Compute the AOA ([Meyer & Pebesma 2021](https://arxiv.org/abs/2005.07939)) and suppress or flag B scores outside it.
5. Hold out the probability-sample cells entirely.

**Expected AUC [Est].** 0.72–0.80 for the Sentinel-only score. The jump from 0.62 comes mostly from the prior-built-state, geometry-growth and ring features, which the 11-feature probe lacked. At AUC about 0.78, a B cut-off that keeps about 75% of true NEW should lift B precision from 0.49 to about 0.65–0.72. That assumes the RENO score distribution resembles a binormal model, and it is an estimate.

Reaching about 0.85 precision for B probably needs a **VHR verifier stage**. In the note's scenario arithmetic, rejecting 90% of RENO while keeping 90% of NEW yields precision **0.88**, and a weaker 70%/85% verifier yields **0.72** [Est]. The cleanest object rule matches 2026 footprints to 2025 footprints with a ±3–5 px tolerance. IoU below 0.2 means NEW. IoU above 0.5 with a colour change means RENO. Canopy cover above 50% means ABSTAIN. For training, S2Looking is the closest public rural change set (0.5–0.8 m, separate new-built labels) ([arXiv 2107.09244](https://arxiv.org/abs/2107.09244v3)).

A trap to engineer around: Microsoft's South Asia recall of 76.7% ([MS](https://github.com/microsoft/GlobalMLBuildingFootprints)) means a footprint model misses about a quarter of *existing* houses in a given year. Those misses become false NEW unless the 2025 chip is required to show clean ground or vegetation.

**Licence risk.** Esri's AI-extraction conditions for World Imagery restrict derived outputs to non-commercial use inside ArcGIS, with a 150,000-tile cap ([Esri blog](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/learn-to-use-ai-to-extract-information-from-world-imagery)). The Nov 2025 E300 terms bar using ML or AI to generate external databases ([Esri E300 notice](https://www.esri.com/content/dam/esrisites/en-us/media/legal/ma-and-prod-spec-scope-of-use-changes/term-changes-web-notice-e300-11-13-25.pdf)). **A ranking sold to Asian Paints is commercial, so running a model on Wayback chips is a licence violation risk regardless of volume.** Several related sources are also restricted:

- Maxar Open Data is CC BY-NC ([AWS registry](https://registry.opendata.aws/maxar-open-data/index.html)).
- The RAMP model card says CC BY-NC 4.0 ([RAMP](https://www.github.com/radiantearth/model_ramp_baseline)).
- Google Maps Platform terms restrict extracting content from imagery ([Maps service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)). That bears on how Google Earth imagery is used for labels; human visual reference labelling is the lower-risk use, but get it confirmed.

The safe routes are human-only visual QA on Wayback, NRSC Cartosat or another purchased archive for top-ranked villages, or written permission from Esri.

---

## 4. One stacked score, domain-calibrated thresholds and a 2,400-cell sample give defensible numbers

### Recommended pipeline

```
                    ┌──────────── GEE (per district, batch export) ─────────────┐
 S2 SR Jan15–Mar15   │ per-pixel μ,σ 2023–25 → z2026 (bright, BSI, NDBI, NDVI)   │
 2023,24,25,26 ──────┤ per-date masks (≥2 clear dates each yr)                   │
 S1 GRD Dec–Mar ─────┤ ΔVV, ΔVH, ΔVV/VH, ΔGLCM, CCDC-S1 break magnitude          │
 DW 2020–26 ─────────┤ ΔP(built) z, max prior P(built), years-built count        │
 Embedding (if 2025) ┘ angle(prior yr, latest yr)                                │
                                                                                 ▼
   CANDIDATE GENERATORS (union, deduplicated into objects ≥2 px)
   ├─ A: DW-rise rules on open land          (as now, lower open-land threshold)
   ├─ B: brightness-z infill rule            (as now)
   └─ C: recall-first: S1 rise | BSI↑&NDVI↓ | embedding top-3%, within 150 m of roads/built
                                                                                 ▼
   OBJECT FEATURES: max/P90/count(z>3), ring Δ, footprint growth, S1, persistence,
                    prior-built state, stratum (density × north/south × domain), AOA-DI
                                                                                 ▼
   SCORERS (CPU, per domain, isotonic-calibrated)
   ├─ s_A   = L1 logistic (32 → ~45 features)          → P(NEW∪CLR | A-type)
   ├─ s_B   = L1 / shallow GBM NEW-vs-RENO             → P(NEW | B-type)
   └─ s_final = stacker: L1 logistic on [s_A, s_B, C-flags, S1 votes, persistence,
                                          stratum dummies]  → p ∈ [0,1]
                                                                                 ▼
   DECISION (thresholds τ set per domain on blocked-CV, re-checked on holdout)
   ├─ p ≥ τ_hi  (precision ≥ 0.80 on CV)             → Tier A: report
   ├─ τ_lo ≤ p < τ_hi (precision 0.55–0.80)          → Tier B: report, weight 0.6–0.7;
   │                                                   VHR verifier / human QA if licensed
   ├─ C-only, p < τ_lo                                → Tier C: not reported; sample stratum S3
   └─ outside AOA (DI > threshold)                    → flag village "low confidence"
                                                                                 ▼
   OUTPUTS: per-village NEW+CLR area & count (map-based and Olofsson-adjusted with 95% CI),
            rank, Tier mix, AOA flag
```

**How the scores combine.** The stacker sees the branch scores as features, plus raw votes that no branch owns: S1, persistence and C flags. Agreement between independent sensors therefore raises *p*, which ensembles of change detectors do in forest studies ([RG 351819702](https://www.researchgate.net/publication/351819702_How_BFAST_Trend_and_Seasonal_Model_Components_Affect_Disturbance_Detection_in_Tropical_Dry_Forest_and_Temperate_Forest)).

**How the thresholds are set.** Choose τ per domain as the lowest *p* at which blocked-CV precision is at least 0.70 overall, with Tier A at 0.80 or above. Do not carry Ernakulam's 0.48 across domains. **[Est]** In Ernakulam τ will probably land around 0.45–0.55. In paddy/wetland strata, expect τ to be noticeably higher until local labels exist.

The joint target of precision ≥ 0.70 and recall ≥ 0.70 is then checked on the **probability holdout**, never on CV, and reported at three levels:

1. per 30 m cell, area-weighted;
2. per plot of 300 m² or more;
3. village-rank Spearman ρ on 30–50 fully labelled villages.

### Measuring true recall honestly

Relative recall against A∪B cannot see what both branches missed. True recall equals relative recall × recall of the union against truth. If the union catches about 75%, then 0.86 × 0.75 ≈ 0.65 [Est].

Use **stratified random sampling of 20–30 m grid cells**, not detected objects. The Olofsson variance formulas assume hard pixel units and do not apply to polygons ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).

| Stratum | What | Approx. W [Est] | Cells (target design) |
|---|---|---|---|
| S1 | Flagged by A or B | ~1% | 300 |
| S2 | **Buffer**: ≤100–150 m of built-up or roads, unflagged | ~10% | 800 |
| S3 | Flagged by C only | ~3% | 300 |
| S4 | Rest: paddy, deep coconut, water | ~86% | 1,000 (reallocate to S2 if a 300–500-cell pilot shows near-zero change) |

The sample is analysed in four steps:

1. **Estimate accuracy and area.** Apply the Olofsson estimators: p̂_ij = W_i·n_ij/n_i·, producer's accuracy (recall) P̂_j = p̂_jj/p̂_·j, and area from the reference column with SE from Eq. 10 ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).
2. **Handle non-map strata.** Because the strata are not map classes, use Stehman 2014 estimators (`mapaccuracy::stehman2014`, [CRAN](https://stat.ethz.ch/CRAN/web/packages/mapaccuracy/refman/mapaccuracy.html)).
3. **Keep the buffer stratum.** It is the key variance reducer: buffer stratification cut area-estimate uncertainty by up to 98% in Arévalo et al. 2020, as summarised in ([Olofsson et al. 2020 record](https://addi.ehu.es/handle/10810/59883)).
4. **Plan the size accordingly.** Planning calculation [Est]: 400 cells give a ±0.35 recall CI (useless); 1,000 give ±0.19; **2,400 give ±0.12** with about 8% relative SE on area.

Even the textbook Olofsson example had deforestation producer's accuracy of only **0.75 ± 0.21** with 641 samples, so expect wide recall CIs ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)). Label NEW, CLR or no-change using the best available reference: GE/Wayback historical imagery for human interpretation plus per-date S2. Never feed probability-sample cells back into training.

### Compute, cost and time for all Kerala plain villages

Kerala is about 39,000 km². The plain-village subset is a fraction of that. All figures below are **[Est]** unless linked.

| Stage | Where | Volume | Time | Cost |
|---|---|---|---|---|
| Seasonal S2 composites ×4 yrs, per-date masks, z-scores, DW, S1 stats | GEE batch export by district (14 tasks), 10 m, ~20 bands | Plain villages ≈ 10–20k km² ≈ 1–2×10⁸ px | Each task 0.5–3 h; in restricted noncommercial mode run 2–4 concurrent → **2–4 days wall-clock** | ₹0 |
| CCDC on S1 (optional vote) | GEE, candidate-buffered region only | ~5–10% of area | +1–2 days | ₹0 |
| Object extraction and feature reduction (`reduceRegions` max/P90/count) | GEE → CSV | ~50–150k objects | Hours | ₹0 |
| L1 / GBM / stacker training and scoring | Mac CPU | ~2–5k labels, ~150k objects | Minutes | ₹0 |
| Optional Galileo-Tiny / Clay embeddings | `computePixels` NUMPY chips ([docs](https://developers.google.com/earth-engine/apidocs/ee-data-computepixels)), Mac CPU | ~10k chips × 2 dates | Chip pull ~1 day at 4–8 threads; inference about an hour (unmeasured) | ₹0 |
| Optional TinyCD or LoRA fine-tune | Kaggle free GPU (≥30 GPU-h/week, [aimultiple](https://aimultiple.com/fr/free-cloud-gpu)) | ~2k chips | <10 GPU-h | ₹0. Paid GPU rates were not sourced |
| Probability sample labelling | Portal | 2,400 cells | ~30–40 s/cell ≈ **20–27 person-hours** | Labour only |
| Domain training labels (active learning) | Portal | 300–500 per domain × 3 domains | ~3–5 person-days | Labour only |
| VHR verifier (if pursued) | Licensed imagery only | Top-ranked villages' Tier B candidates | 5–8 d build | Imagery purchase (not priced here) |

The restricted GEE mode is the binding constraint. Mitigate it by exporting per district, computing only Jan–Mar windows, and pooling features in GEE rather than pulling pixels. Interactive `computePixels` is subject to request-size and time limits, so it should be used only for chips. Before relying on S1 density, count `COPERNICUS/S1_GRD` scenes per relative orbit over Kerala. ESA staff said the India acquisition plan ran on S1A alone, with no intention to use S1C/D to raise sensing capacity over India ([STEP forum, May 2026](https://forum.step.esa.int/t/s1a-loss-of-data-incomplete-s1c-s1d-coverage/45830)). S1A operations ended on 29 Jun 2026 ([CDSE](https://dataspace.copernicus.eu/node/4010)).

---

## 5. Seven experiments decide which ideas survive, in about four weeks

Run the experiments in this order. Experiment 0 establishes the honest baseline, and each later one is judged against it on the same holdout.

| # | Experiment | Hypothesis | Exact data | Metric | Success criterion | Effort |
|---|---|---|---|---|---|---|
| 0 | **True-recall baseline** | Current A∪B true recall is well below 0.86 | 2,400-cell Stehman-stratified sample (S1–S4, by domain), Ernakulam and Thrissur first | Producer's/user's accuracy and NEW+CLR area with 95% CI; village Spearman ρ (30 villages) | CI half-width ≤ 0.12; baseline numbers recorded | 4–5 d (incl. ~25 h labelling) |
| 1 | **Max/P90 z-score features** | Max pooling of per-pixel 2026-vs-2023–25 z recovers canopy houses | S2 SR Jan15–Mar15 2023–26; existing ~1,800 labels; backtest 2022→23 with OB-Temporal fractional-count rise as labels ([GEE](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1?hl=en)) | Blocked-CV AUC; recall at precision 0.70; recall on the canopy-FN subset | AUC +0.04 or more; recall at P=0.70 up by ≥0.08 | 3 d |
| 2 | **Multi-year baseline plus laterite gate plus persistence** | Baseline z and ≥2-date persistence cut laterite/cloud FPs enough to lower cut-offs | Same plus per-date S2 and S1 ΔVV Oct–Mar; north-Kerala labelled set | Precision in laterite stratum; recall at a fixed FP budget | North precision +0.10 or more with no recall loss | 3 d |
| 3 | **Branch B learned score** | Prior-built, spectral-direction, footprint-growth and ring features separate NEW from RENO | B candidates (NEW/RENO/other) + DW 2020–26 + S1 + OB-Temporal 2023 | Village-blocked and leave-district-out AUC; B precision at recall 0.75 | AUC ≥ 0.75; B precision ≥ 0.65 | 4 d |
| 4 | **S1 and Branch C recall pool** | S1 rise and BSI/NDVI clearing add true positives that A and B miss | S1 GRD Dec–Mar asc+desc 2025, 2026; C rules; Exp-0 S2/S3 strata | Share of Exp-0 omissions caught by C; precision of C after stacking | C catches ≥30% of S2-stratum omissions; stacked precision ≥ 0.70 kept | 3 d |
| 5 | **Domain calibration and AOA** | Per-domain τ plus AOA flags restore Thrissur precision | Active-learning round: 300 labels/domain (urban fringe, paddy/wetland, midland laterite) | Leave-district-out precision/recall; AOA coverage | Thrissur precision ≥ 0.65 at recall ≥ 0.65 | 5 d (incl. labelling) |
| 6 | **Galileo-Tiny embeddings (go/no-go)** | Small-object foundation features add signal beyond hand features | `computePixels` 64×64 chips, 2 dates, ~3,600 chips | ΔAUC over Exp-1/3 models | Keep only if AUC improves by ≥0.03 | 2 d |
| 7 | **VHR verifier pilot (licence-gated)** | Footprint matching removes ≥70% of RENO while keeping ≥85% of NEW | **Licensed** VHR (Cartosat-3 or commercial) for ~200 B candidates; S2Looking pretraining ([arXiv 2107.09244](https://arxiv.org/abs/2107.09244v3)) | B precision and recall on those candidates | B precision ≥ 0.80, recall loss ≤ 15% | 6–8 d, after licence clearance |

Super-resolution, InSAR coherence and full change-detection networks are deliberately absent from this plan. The evidence says they cost more than they return here.

---

## Conclusion

The project's real gap is measurement and pooling, not model sophistication. The documented misses come from averaging away one-pixel roofs and from scoring Branch B with a rule that cannot know a roof was already there. Both are fixable in days on free data. The larger risk is quoting the wrong number: Ernakulam's AUC 0.82 and relative recall 0.86 describe one district and the detector's own candidates, and published benchmarks say per-house precision and recall of 0.70 at 10 m would exceed anything shown in the literature.

Reframe the commitment to Asian Paints around what is defensible. Report NEW+CLR area per village with a design-based 95% CI, and a village rank validated by Spearman ρ, with per-cell precision and recall as supporting evidence. Treat any sub-metre verifier as a licensed-imagery line item, not a Wayback shortcut.

## References

1. Van Etten et al. 2021, SpaceNet 7 Multi-Temporal Urban Development Challenge — https://arxiv.org/pdf/2102.11958 ; winners: https://www.iqt.org/library/the-spacenet-7-multi-temporal-urban-development-challenge-announcing-the-winners
2. Sirko et al. 2023/24, High-resolution building and road detection from Sentinel-2 — https://arxiv.org/html/2310.11622v2
3. Open Buildings 2.5D Temporal (GEE catalog) — https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1?hl=en ; blog: https://research.google/blog/open-buildings-25d-temporal-dataset-tracks-building-changes-across-the-global-south/
4. Brown et al. 2022, Dynamic World, Sci Data 9:251 — https://pmc.ncbi.nlm.nih.gov/articles/PMC9184477
5. DLR 2026, Do-it-yourself built-up mapping tool, JAG — https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf
6. Immitzer et al. 2016, Remote Sensing 8(3):166 — https://www.mdpi.com/2072-4292/8/3/166
7. Sentinel-2 multi-year crop benchmark (object aggregation) — https://arxiv.org/html/2204.00951v2
8. Schug et al. 2020, regression-based unmixing — https://pmc.ncbi.nlm.nih.gov/articles/PMC7294740/
9. Nazyrova et al. 2026, S1 building detection under canopy, Information 17(8):759 — https://www.mdpi.com/2078-2489/17/8/759
10. India built-up layer comparison — https://ar5iv.labs.arxiv.org/html/2108.08304
11. GEE CCDC API — https://developers.google.com/earth-engine/apidocs/ee-algorithms-temporalsegmentation-ccdc
12. Graph-based urban change from S2 time series, RSE 2022 — https://www.sciencedirect.com/science/article/abs/pii/S0034425722001079
13. BFAST Monitor on HLS, tropical forest — https://www.researchgate.net/publication/352331509_Sub-annual_tropical_forest_disturbance_monitoring_using_harmonized_Landsat_and_Sentinel-2_data
14. LandTrendr vs BFAST vs CCDC, Geocarto 2025 — https://www.tandfonline.com/doi/full/10.1080/10106049.2025.2489526
15. Ensembles of change detectors — https://www.researchgate.net/publication/351819702_How_BFAST_Trend_and_Seasonal_Model_Components_Affect_Disturbance_Detection_in_Tropical_Dry_Forest_and_Temperate_Forest
16. DLR Haar-wavelet new-house detection (poster) — https://elib.dlr.de/189671/
17. Gu, Tang, Woodcock et al. 2026, S1 new construction (RSASE) — https://www.sciencedirect.com/science/article/abs/pii/S2352938526000261
18. Automatic detection of new building construction from S1 — https://www.researchgate.net/publication/359958046_Automatic_Detection_of_New_Building_Construction_from_Sentinel-1_Multi-temporal_Imagery
19. Coherence vs backscatter for individual buildings, EJRS 2026 — https://www.tandfonline.com/doi/full/10.1080/22797254.2026.2657624
20. ASF HyP3 InSAR product guide — https://hyp3-docs.asf.alaska.edu/guides/insar_product_guide/
21. S1C/D orbital configuration (CDSE) — https://dataspace.copernicus.eu/node/4010 ; India coverage (STEP forum) — https://forum.step.esa.int/t/s1a-loss-of-data-incomplete-s1c-s1d-coverage/45830
22. Satellite Embedding V1 (AlphaEarth) — https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL ; paper: https://arxiv.org/html/2507.22291v2 ; change caveat: https://developers.google.com/maps/documentation/earth/detect-change
23. Olofsson et al. 2014, Good practices for land change accuracy — https://samv.elearning.unipd.it/mod/resource/view.php?id=94671 ; https://eprints.nottingham.ac.uk/44846
24. Olofsson et al. 2020, Mitigating omission errors — https://addi.ehu.es/handle/10810/59883
25. Stehman 2014 estimators (`mapaccuracy`) — https://stat.ethz.ch/CRAN/web/packages/mapaccuracy/refman/mapaccuracy.html
26. Roberts et al. 2017, Cross-validation strategies — https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf
27. Meyer & Pebesma 2021, Area of applicability — https://arxiv.org/abs/2005.07939
28. Růžička et al. 2020, Deep active learning for change detection — https://arxiv.org/abs/2008.11201
29. Hollendonner 2025, Evaluating S2 super-resolution for buildings (TU Wien) — https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf
30. SEN2SR (ESA OpenSR) — https://github.com/ESAOpenSR/sen2sr
31. PANGAEA benchmark — https://arxiv.org/html/2412.04204v2
32. Galileo (ICML 2025) — https://arxiv.org/abs/2502.09356 ; code: https://github.com/nasaharvest/galileo
33. Prithvi-EO-2.0 — https://arxiv.org/abs/2412.02732 ; Clay — https://huggingface.co/made-with-clay/Clay/tree/main/v1
34. `ee.data.computePixels` — https://developers.google.com/earth-engine/apidocs/ee-data-computepixels
35. Microsoft Global ML Building Footprints — https://github.com/microsoft/GlobalMLBuildingFootprints
36. RAMP baseline model (CC BY-NC model card) — https://www.github.com/radiantearth/model_ramp_baseline
37. ChangeMamba — https://arxiv.org/html/2404.03425v3 ; TinyCD — https://arxiv.org/abs/2207.13159v2 ; TinyCD order-swap test — https://arxiv.org/pdf/2507.15578
38. AnyChange (NeurIPS 2024) — https://arxiv.org/html/2402.01188v4
39. S2Looking dataset — https://arxiv.org/abs/2107.09244v3
40. Esri AI extraction from World Imagery (licence conditions) — https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/learn-to-use-ai-to-extract-information-from-world-imagery ; E300 terms notice — https://www.esri.com/content/dam/esrisites/en-us/media/legal/ma-and-prod-spec-scope-of-use-changes/term-changes-web-notice-e300-11-13-25.pdf
41. Maxar Open Data licence — https://registry.opendata.aws/maxar-open-data/index.html ; Google Maps Platform service terms — https://cloud.google.com/maps-platform/terms/maps-service-terms
42. Kaggle free GPU quota (secondary source) — https://aimultiple.com/fr/free-cloud-gpu
