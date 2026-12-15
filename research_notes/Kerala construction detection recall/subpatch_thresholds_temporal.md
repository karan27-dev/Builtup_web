# Cutting false negatives in the Kerala S1/S2 small-building change detector: sub-patch scoring, adaptive thresholds, temporal signals

Scope: methods that use free data and run on GEE or CPU to raise recall for new 80–250 m² houses and cleared plots (CLR) in Kerala villages, Jan–Mar 2025 → Jan–Mar 2026. The current system uses patch-mean features, so a house under palm canopy is diluted by NDVI 0.56–0.73. In north Kerala, laterite soil and leafless cashew trees cause false positives.
Research date: 2026-12-11. About 20 searches and fetches. Several key papers (ScienceDirect, SSRN) returned 403, so their figures come from abstracts or search snippets and are flagged where that applies.

---

## Q1. Sub-patch scoring: max, percentile or core-pixel aggregation vs mean; splitting large patches; sub-pixel built-up fraction

### Takeaway
No paper directly compares max or percentile aggregation with mean aggregation for small built objects in 10 m imagery, so this is a literature gap. Indirect evidence points the same way: object means smooth out detail, and pixel-level classifiers match or beat object-mean classifiers. Regression-based unmixing gives a usable sub-pixel built-up fraction, with an RMSE of about 0.13–0.22 at 20 m. That is good enough to rank pixels and too coarse to give a fraction for a single 100 m² roof.

### Cited Findings
- **Object aggregation loses detail.** A Sentinel-2 crop benchmark aggregates parcel pixels by mean plus standard deviation and notes that object-based aggregation smooths out spatial detail — [Sentinel-2 multi-year benchmark, arXiv 2204.00951](https://arxiv.org/html/2204.00951v2)
- **Pixel vs object classification.** In a Central-European Sentinel-2 study, object features (mean, SD, min, median, max, 25th/75th percentile; 70 features) were slightly beaten by pixel-based classification: 83.2% vs 76.8% cross-validated OA — [Immitzer et al. 2016, Remote Sensing 8(3):166](https://www.mdpi.com/2072-4292/8/3/166). Other studies show near-parity (96.20% vs 96.09% OA) — [Geocarto 2024](https://www.tandfonline.com/doi/full/10.1080/10106049.2024.2361733)
- **Unmixing model (Schug et al. 2020, RSE 246:111810).** Regression-based unmixing used synthetic training data (pure spectra mixed artificially) and Kernel Ridge Regression on Sentinel-2 spectral-temporal metrics. The chosen model used the 25th, 50th and 75th percentile reflectance plus max NDVI. Built-up fraction MAE was 0.13 and RMSE 0.18 at 20 m. Across model variants, MAE ranged from 0.11 to 0.20 and R² from 0.46 to 0.85 — [PMC7294740](https://pmc.ncbi.nlm.nih.gov/articles/PMC7294740/)
- **Unmixing: rural features and validation scale.** The same paper says small rural settlement features show up as low fraction values. It was not validated at 10 m because of S2 geolocation error. Errors were "fairly stable" across population-density classes — [PMC7294740](https://pmc.ncbi.nlm.nih.gov/articles/PMC7294740/)
- **Unmixing compute.** The run took about 430 CPU-minutes per 30×30 km tile on one core and about 7.5 days for Germany plus Austria on a 24-core server — [PMC7294740](https://pmc.ncbi.nlm.nih.gov/articles/PMC7294740/)
- **Sub-pixel building area from S1+S2** at 20 m with synthetic training data: RMSE 15.57% across sites — [ResearchGate 361468259](https://www.researchgate.net/publication/361468259_Sub-pixel_building_area_mapping_based_on_synthetic_training_data_and_regression-based_unmixing_using_Sentinel-1_and_-2_data)
- **Index thresholds vs unmixing.** Optimal Sentinel-2 index plus threshold for impervious surface gave a mean RMSE below 9% across latitudes, and spectral unmixing did not significantly improve on it — [WUR research portal](https://research.wur.nl/en/publications/optimal-spectral-index-and-threshold-applied-to-sentinel-2-data-f/)
- **Multi-frame "dither" stacking (Google, Sirko et al. 2023).** The model stacks 32 Sentinel-2 frames and outputs 50 cm building masks. mIoU rose from 71.7% with 1 frame to 76.7% with 32 frames, and 78.3% for the final student. One frame repeated 32 times stayed at 71.7%, so the gain comes from sub-pixel shifts between real frames. Building-count R² was 0.912 even when buildings were very small relative to 10 m pixels. The authors say the model "struggles on small buildings interspersed with trees." Training needs a large accelerator setup (500k steps, batch 256), which is a GPU/TPU requirement — [arXiv 2310.11622](https://arxiv.org/html/2310.11622v2)
- **Open Buildings 2.5D Temporal** (`GOOGLE/Research/open-buildings-temporal/v1`) is the output of that model. It gives annual building_presence, building_fractional_count and building_height for 2016–2023 over South Asia, with 4 m effective resolution served as 0.5 m rasters. Presence values are uncalibrated confidences, valid for relative ranking and thresholding only, and may vary with cloud and misregistration — [GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1?hl=en)

### Inferences
- **Mechanism of the current FN.** A 100–250 m² roof covers 1–2.5 S2 pixels. In a 10–30 px patch, its brightness or NDBI signal is cut 5–20× by the patch mean, which matches the observed NDVI_2026 of 0.56–0.73. Switching to max, P90 or "top-k mean" features inside each patch would keep the roof signal. One cheap way is `reduceRegions` with `ee.Reducer.percentile([50,90,100])`, or `max` combined with `count`.
- **Feature to add: per-pixel ΔBSI/Δbrightness z-scores (2026 vs a 2023–25 baseline).** Reduce them per patch as max z, count of pixels with z>3, and P90. Then retrain the L1 logistic on those features. This targets the "house in canopy" FN directly at almost no extra GEE cost.
- **Core-pixel / split rule.** For patches larger than about 20 px, run connected components on the per-pixel z>3 mask inside the patch and score each sub-object separately. This avoids a big patch with one house being averaged away. The v2 plan already contains this as "objects ≥4 px". For canopy houses, relaxing to ≥2 px with persistence would be needed, at a precision cost.
- **Multiple-instance view.** A patch is positive if any pixel is a house. That is the MIL assumption, and in MIL the standard pooling is max or noisy-OR, not mean. No remote-sensing paper tests this for 10 m small buildings (see Gaps).
- **Expected magnitude.** This is speculative, since no direct study exists. Patch-mean dilution is the stated FN cause, so max/P90 features should recover a sizeable share of the canopy-FN class. Precision will drop because max is noise-sensitive. Pair it with a ≥2-date persistence requirement (Q3) to hold precision.
- **Unmixing on GEE.** Schug-style KRR is CPU-heavy. A lighter GEE variant is synthetic mixtures plus `ee.Classifier.smileRandomForest().setOutputMode('REGRESSION')` on percentile composites, which fits within the noncommercial quota for Kerala (about 39k km²). The main value is a continuous built-fraction delta per pixel, and it is ranked better than DW's class probability for 1-pixel houses. Validation at 10 m is weak (no 10 m RMSE was published).
- **Open Buildings Temporal** ends in 2023, so it cannot see 2025→26 directly. It is useful as (a) a 2023 "already built" mask to suppress FPs and (b) labels for backtesting 2022→2023 recall by house size.

### Gaps
- I found no paper that quantifies max/percentile vs mean aggregation for small built objects at 10 m.
- I found no 10 m-validated unmixing accuracy for individual small rural houses.
- Accuracy of Open Buildings Temporal per building size or under palm canopy was not retrieved (the technical report was not fetched).

---

## Q2. Adaptive / context thresholds and multi-year baselines

### Takeaway
Regional calibration of the decision threshold has measurable benefit in one 2026 SAR study (overall F1 0.763 → 0.803). Global built-up products, including Dynamic World, are known to underperform in rural and vegetated areas. ESRI LULC, a sibling of DW, overstates built-up area in Kerala by more than 2× relative to GHS/WSF. For the laterite/cashew FP problem, the literature offers no Kerala-specific method. The standard approach is per-pixel seasonal baselines from several prior years, so that a recurring dry-season signal is not called a change.

### Cited Findings
- **Regional calibration study.** Building detection under forest canopy with S1 (12 SAR features + CNN fusion) raised overall F1 from 0.763 (fusion, global threshold) to 0.803 (fusion + regional calibration). Regional F1 still ranged from 0.727 (Kazakhstan) to 0.944 (Komi) — [Nazyrova et al. 2026, Information 17(8):759](https://www.mdpi.com/2078-2489/17/8/759)
- **Global products vs local tuning.** A DLR 2026 paper reports that a locally tuned urban mapper beat global multi-temporal products (Dynamic World, ESRI LC, GISA, GLC_FCS30D, GISD30) by F1 +0.18 to +0.30. It also notes that general-purpose products underrepresent fine structures and lose accuracy in vegetated and rural areas — [DLR elib 223472 (JAG 2026)](https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf)
- **India comparison of built-up layers.** ESRI 2020 built-up area is more than 2× GHS-BUILT-S2 and WSF in Kerala, Bihar, West Bengal, Assam and Jharkhand. GHS-BUILT-S2 was judged most suitable for India 2015–2020 (visual inspection; no reference layer) — [arXiv 2108.08304](https://ar5iv.labs.arxiv.org/html/2108.08304)
- **Rural density effect.** Built-up accuracy varies with settlement density, and small rural settlement patterns are significantly underestimated by coarser products — [arXiv 2609.28154](https://arxiv.org/pdf/2609.28154); [arXiv 2607.19766](https://arxiv.org/pdf/2607.19766)
- **Season and area type.** A 2026 study derives seasonal guidelines for Sentinel-2 building detection by area type, so acquisition season changes building detectability — [arXiv 2607.19994](https://arxiv.org/html/2607.19994)
- **Built-up stays stable, vegetation does not.** Buildings show seasonally stable backscatter while vegetation varies, and temporal VV std and range were among the useful features — [Nazyrova et al. 2026](https://www.mdpi.com/2078-2489/17/8/759)

### Inferences
- **Density-adaptive cut-off.** Calibrate the 0.48 cut-off separately for 2–3 strata: (i) 2 km built context low / medium / high, and (ii) north laterite belt (Kasaragod, Kannur, parts of Malappuram and Kozhikode) vs the rest. Use isotonic or Platt calibration per stratum on the labelled backtest set. Expected effect, by analogy to the +0.04 F1 above: a modest recall gain in dense-canopy strata at fixed precision. This is cheap (CPU only).
- **Multi-year baseline for laterite and cashew.**
  - For each pixel, build Jan–Mar composites for 2023, 2024 and 2025, and compute the mean and SD of BSI, NDVI and brightness.
  - Score 2026 as z = (x2026 − μ2023–25)/σ.
  - Laterite or cashew that is bright every dry season has a high μ and so a low z. A genuinely new clearing jumps above all prior years.
  - Also require "2026 > max(2023, 2024, 2025)" as a hard gate in the laterite stratum.
  - This targets the north-Kerala FP directly. It also lets the open-land threshold be lowered elsewhere (recall gain) without letting laterite FPs back in.
  - Cost: 3 extra seasonal composites, which is trivial on GEE.
- **Cashew phenology.** Cashew sheds leaves and flowers around Dec–Mar, so use one consistent window (e.g. 15 Jan–15 Mar) every year. Unequal windows create a fake ΔNDVI.
- **DW P(built).** Kerala is a known overestimation region for ESRI-style 10 m built-up. DW P(built) should be thresholded relative to a per-pixel multi-year baseline, as a ΔP z-score, not as an absolute value.

### Gaps
- I found no published Kerala- or laterite-specific FP study for Sentinel-2 built-up.
- I found no published accuracy figure for Dynamic World on Indian rural small settlements.
- I found no published study of village-level adaptive thresholds specifically for change detection (only regional calibration for mapping).

---

## Q3. Temporal break methods (CCDC, BFAST/BFAST Monitor, LandTrendr, COLD) and dense S2 vs seasonal composites

### Takeaway
CCDC and LandTrendr run natively on GEE, and BFAST Monitor does not (it needs R or Python on exported series). Published evidence for detecting construction with these methods is mostly about forest disturbance or block-level urban change, not single houses. For Kerala, monsoon gaps leave about 15–30 usable S2 observations a year, mostly Nov–Mar. That makes year-on-year multi-date persistence (several clear dates in the same dry season) more practical than full CCDC. CCDC on S1 (cloud-free) is the realistic dense time series.

### Cited Findings
- **CCDC on GEE.** It is available as `ee.Algorithms.TemporalSegmentation.Ccdc`. Defaults: minObservations 6, chiSquareProbability 0.99, minNumOfYearsScaler 1.33, lambda 20 (LASSO), maxIterations 25000. breakpointBands and tmaskBands are optional — [GEE API docs](https://developers.google.com/earth-engine/apidocs/ee-algorithms-temporalsegmentation-ccdc)
- **Block-level urban change from S2 time series (graph-based).** Spatial-change F1 was 84.1% and timing F1 80.9%. It outperformed BFAST and CCDC in most settings, except single-band input — [RSE 2022, S0034425722001079](https://www.sciencedirect.com/science/article/abs/pii/S0034425722001079) (abstract-level only; the full text was not accessible)
- **BFAST Monitor on harmonized Landsat + S2 in the tropics.** Sentinel-2-only input gave the highest disturbance producer's accuracy (98.8%), and combined Landsat+S2 the highest user's accuracy (92.5%). Clouds and shadows were the main error source, and a single unmasked cloud outlier rarely triggers a break — [ResearchGate 352331509, sub-annual tropical forest disturbance with HLS](https://www.researchgate.net/publication/352331509_Sub-annual_tropical_forest_disturbance_monitoring_using_harmonized_Landsat_and_Sentinel-2_data)
- **Simulated-data benchmark.** BFAST Monitor ≈ EWMACD on seasonal change and better than BFAST and CCDC there, but worst at estimating break counts. It is strongest for large-magnitude changes — [Remote Sensing 11(23):2779, 2019](https://doi.org/10.3390/rs11232779)
- **LandTrendr vs BFAST vs CCDC (forest, China, Landsat).** LandTrendr had the best spatial OA (0.862) vs BFAST (0.839), and the best temporal accuracy at 76.44% — [Geocarto 2025](https://www.tandfonline.com/doi/full/10.1080/10106049.2025.2489526). In a cloudy small-scale tropical montane forest, plain LandTrendr got OA 35.88% vs 89.32% for an improved variant — [ResearchGate 273021463](https://www.researchgate.net/publication/273021463_Robust_monitoring_of_small-scale_forest_disturbances_in_a_tropical_montane_forest_using_Landsat_time_series)
- **Ensembles.** Ensembles of change detectors outperform any single method in tropical dry and temperate forests — [ResearchGate 351819702](https://www.researchgate.net/publication/351819702_How_BFAST_Trend_and_Seasonal_Model_Components_Affect_Disturbance_Detection_in_Tropical_Dry_Forest_and_Temperate_Forest)
- **Haar-wavelet temporal analysis for new houses (DLR, Bavaria; ESA LPS 2022 poster, not peer-reviewed).** Data: about 67 S1 and 46 S2 scenes (Oct 2019–Nov 2020). Accuracy reached up to 90% with S1 alone (10-acquisition scale), up to 87% with S2 alone (20-acquisition scale), and an expected >90% combined. Validation used owner/survey ground truth. Misses were houses smaller than the pixel — [DLR elib 189671](https://elib.dlr.de/189671/)
- **Multi-frame stacking helps small-building detection.** mIoU went from 71.7% with 1 frame to 76.7% with 32. Cloud-free 32-frame stacks may span over two years in cloudy regions — [arXiv 2310.11622](https://arxiv.org/html/2310.11622v2)
- **Satellite Embedding V1 change.** Annual 64-D unit-length embeddings are consistent across years, and the dot product or angle between years indicates change. The catalog lists 2017–2024+ — [GEE catalog GOOGLE/SATELLITE_EMBEDDING/V1/ANNUAL](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL). Google markets it for urban-expansion tracking, but I found no published built-up validation — [Google Maps Platform blog](https://mapsplatform.google.com/resources/blog/introducing-custom-satellite-embeddings-powered-by-alphaearth-foundations/)

### Inferences
- **CCDC on S2 in Kerala.**
  - Usable observations are concentrated in Nov–Mar. With minObservations = 6, a break that starts after March 2025 may not be confirmed until the next dry season.
  - That latency happens to suit a Jan–Mar 2026 vs 2025 comparison.
  - CCDC gives a break date plus magnitude per band, which can be reduced per patch by max.
  - Risk: the harmonic seasonal model is poorly constrained with monsoon gaps, so expect spurious breaks.
  - Use CCDC magnitude only as one vote, not as the detector.
- **CCDC on S1 VV/VH** (about 30 scenes/yr per orbit at a 12-day repeat, with no cloud gaps) is the more defensible dense break detector in Kerala. Run it on the 2023–2026 series and use the VV break magnitude plus sign as a vote.
- **LandTrendr on GEE** is annual, so with one usable season a year it reduces to "2026 vs prior-year trajectory". That is equivalent to the multi-year baseline z-score in Q2, which is simpler to implement directly.
- **Dense S2 vs seasonal composites.** Require the change to appear in ≥2 (ideally ≥3) independent clear S2 dates in Jan–Mar 2026 and be absent in ≥2 dates in Jan–Mar 2025, i.e. per-date persistence. This captures most of the BFAST/Haar benefit, suppresses single-date cloud-shadow FPs, and lets the per-date threshold be lowered (recall ↑).
- **Satellite Embedding dot product (2024 vs 2025 years, as available).** This is a cheap extra vote with zero training. Unvalidated for houses, so backtest on 2022→2023 against Open Buildings Temporal first.
- **BFAST Monitor** needs exporting pixel time series to Python or R, which is CPU-feasible for candidate patches only (tens of thousands), not wall-to-wall.

### Gaps
- I found no study that applies CCDC, BFAST or LandTrendr to single new houses (<300 m²) in cloudy tropics.
- The full text and numbers of the RSE 2022 graph-based method were not retrieved.
- I found no validation of Satellite Embedding for building change.

---

## Q4. Sentinel-1: backscatter change and persistence, double-bounce under canopy, VV/VH, GLCM, InSAR coherence, current revisit over India

### Takeaway
S1 backscatter (VV increase from corner reflectors) is the best-documented S1 signal for new construction, at F1 0.83 for large projects. It works for houses only weakly: single-track detection was 22–43% of new buildings, better for larger ones. Coherence helps settlement mapping, but a 2024 study found it too coarse for individual buildings. Free HyP3 coherence comes at 40–80 m pixel spacing, which is unusable for 100 m² houses. Over India, coverage was flown by S1A alone until its retirement on 29 Jun 2026. S1C and S1D now restore a 6-day constellation repeat (global nominal), but ESA says there is no plan to increase sensing capacity over India.

### Cited Findings
- **Gu, Tang, Woodcock et al. (2026, RSASE).** New construction was detected with S1 and Landsat time series. S1: F1 0.83 (P 0.79, R 0.87). Landsat alone: F1 0.62. The detected signal is the backscatter rise from corner reflectors. Projects under 5,000 m² were treated as out of scope, and single-family homes were explicitly not targeted — [ScienceDirect S2352938526000261](https://www.sciencedirect.com/science/article/abs/pii/S2352938526000261); [SSRN 5253458](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5253458) (both returned 403; figures are from search summaries of the abstract)
- **Single-track detection rates.** Automatic detection of new buildings from S1 multi-temporal imagery found 22–43% of new buildings from a single track, improved by combining tracks. Larger buildings were detected more reliably — [ResearchGate 359958046](https://www.researchgate.net/publication/359958046_Automatic_Detection_of_New_Building_Construction_from_Sentinel-1_Multi-temporal_Imagery) (snippet-level)
- **Resolution limit.** At S1's about 20 m resolution, small buildings detectable at 3 m may be undetectable — [Remote Sensing 10(11):1833, 2018](https://www.mdpi.com/2072-4292/10/11/1833)
- **Coherence for individual buildings.** A post-earthquake Noto (2024) study found coherence less suitable for individual building changes because of its coarse effective resolution, and used VV backscatter to detect new structures — [Eur. J. Remote Sens. 2026](https://www.tandfonline.com/doi/full/10.1080/22797254.2026.2657624)
- **Coherence for settlement mapping (Vietnam).** Average FN 10.9% and FP 6.4%, with small rural houses detected. OA was 75% for Landsat, 80% for S1 GRD and 92% for S1 coherence — [ResearchGate 320570047](https://www.researchgate.net/publication/320570047_Enhanced_automatic_detection_of_human_settlements_using_Sentinel-1_interferometric_coherence)
- **Under-canopy S1 detection (Nazyrova et al. 2026; S1 IW GRD VV+VH at 10 m).**
  - Features: VV/VH mean and SD, VV−VH, VV/VH, temporal VV std and range, and GLCM ASM, contrast, entropy and homogeneity. GLCM contrast ranked as the most important feature.
  - Overall F1 0.803. Partially occluded buildings scored F1 0.911 (n = 134), open buildings 0.903, forest-interior 0.885 and forest-edge 0.932.
  - Building sizes were not reported, and fully occluded buildings had n = 5.
  - Source: [Information 17(8):759](https://www.mdpi.com/2078-2489/17/8/759)
- **Double-bounce under partial canopy.** It survives partial canopy, but at S1 resolution it integrates several buildings per pixel and mainly affects large buildings. C-band penetrates canopy poorly. Canopy edges themselves produce double-bounce (an FP source in agroforests) — [Maya ruins, PMC10853246](https://pmc.ncbi.nlm.nih.gov/articles/PMC10853246/); [Cocoa agroforest, Remote Sensing 12(24):4163](https://mdpi.com/2072-4292/12/24/4163/htm)
- **Rain and flood confounder.** Rainfall-induced enhancement of double-bounce disturbs intensity stability in building areas — [EGUsphere 2025-5770](https://egusphere.copernicus.org/preprints/2026/egusphere-2025-5770/egusphere-2025-5770-ATC4.pdf)
- **HyP3 InSAR coherence pixel spacing.** The default 20×4 looks give 160 m resolution at 80 m spacing, and 10×2 looks give 80 m resolution at 40 m spacing (`_corr.tif`) — [ASF HyP3 InSAR product guide](https://hyp3-docs.asf.alaska.edu/guides/insar_product_guide/)
- **Revisit.** On 24 Jun 2026, the constellation re-established its nominal 6-day interferometric repeat with S1C and S1D, and S1A operations were scheduled to end on 29 Jun 2026 — [Copernicus Data Space, S1C/D final orbital configuration](https://dataspace.copernicus.eu/node/4010)
- **India coverage.** ESA mission manager (May 2026): "the acquisition plan over India is carried out only by Sentinel-1A". There is no intention to use S1C/D to increase sensing capacity over India, and coverage continues complementarily as with S1A/B. Data lost to S1A outages is unrecoverable. ESA suggests EOS-4 or NISAR as alternatives — [STEP forum thread, May 2026](https://forum.step.esa.int/t/s1a-loss-of-data-incomplete-s1c-s1d-coverage/45830) (forum post by ESA staff, not an official bulletin)
- **Kerala precedent.** A 2024 SAR (S1 + Google Earth) urbanization change study of the Kochi / Greater Cochin area for 2015–2023 used supervised classification, so it is metropolitan, not rural — [GEOINTERFACE 2024](https://cehesh.in/contents/July2024Vol3/GEOINTERFACE_Sumith%2012June2024.pdf)

### Inferences
- **India revisit.**
  - During 2025 to Jun 2026, Kerala was likely imaged by S1A only, at about a 12-day repeat per orbit, with outage gaps.
  - From Jul 2026, S1C and S1D cover India "complementarily". Per-orbit repeat over India is probably still about 12 days rather than 6. This is unconfirmed, so check by counting `COPERNICUS/S1_GRD` scenes per relative orbit over Kerala for 2025 and 2026.
  - Jan–Mar 2025 and Jan–Mar 2026 should each still have about 6–8 scenes per orbit. That is enough for median composites and a temporal-std persistence test.
- **Best S1 use for Kerala houses.**
  - Use VV and VH temporal median and std over Jan–Mar each year, plus the 2026−2025 ΔVV (dB).
  - Compute a GLCM contrast/entropy delta with `glcmTexture` on 10 m VV, size 3.
  - Use the VV/VH ratio delta, since buildings show VV ≫ VH relative to palms.
  - Feed these as per-pixel z-scores into the sub-patch max reducer (Q1).
  - S1 is weather-independent, so it also allows a 3-month persistence check (Oct 2025–Mar 2026 ΔVV sustained) that S2 cannot provide.
- **Expected S1 contribution.** Literature suggests a single 100–250 m² house under coconut is at the edge of detectability: the 22–43% single-track rate is for general new buildings, and the large-project F1 0.83 does not transfer. Treat S1 as a supporting vote that raises recall for metal-sheet or concrete houses with clear walls, not as a standalone detector. Combining ascending and descending tracks improves detection.
- **FP risks for S1.** Palm-canopy edges, wet-season moisture (use only Dec–Mar scenes for both years), and new compound walls or sheds.
- **Coherence.** Skip it for house-level work. GEE has no coherence product, HyP3 pixels are 40–80 m, and local SNAP processing for 10 m coherence is CPU-feasible but heavy for a whole state. It is useful only as a village-level "settlement densification" covariate, if at all.
- **NISAR (L-band, launched 2025)** would penetrate palm canopy better than C-band. Its data access and GEE availability were not checked here.

### Gaps
- Gu et al. 2026 full methods were not accessible (403).
- I found no published S1 accuracy for new houses under palm or agroforest canopy.
- I found no official ESA page confirming per-orbit revisit over India after Jun 2026.
- HyP3 credit costs and free quota were not retrieved.

---

## Q5. Published accuracy for detecting individual new small buildings (<300 m²) from S1/S2

### Takeaway
There is very little direct evidence. The only house-scale results are a non-peer-reviewed DLR poster (up to 87–90% for new houses in Bavaria, misses being sub-pixel houses) and the S1 single-track rate of 22–43%. Google's S2 super-resolution model reaches building-count R² 0.91 but was not evaluated for change and needs GPU training. Realistic recall for 80–250 m² houses under palm canopy from free 10 m data is likely well below the ≥95% implied by a 4–5% error target. That target is achievable only at the village aggregate level.

### Cited Findings
- **DLR Bavaria (poster).** New-house detection reached up to 90% (S1) and 87% (S2), validated by owner and survey ground truth. Missed houses were smaller than the pixel — [DLR elib 189671](https://elib.dlr.de/189671/)
- **S1 multi-temporal.** 22–43% of new buildings detected per single track, with larger buildings more reliable — [ResearchGate 359958046](https://www.researchgate.net/publication/359958046_Automatic_Detection_of_New_Building_Construction_from_Sentinel-1_Multi-temporal_Imagery)
- **Large projects only.** S1 new-construction F1 0.83, for projects ≥5,000 m² only — [ScienceDirect S2352938526000261](https://www.sciencedirect.com/science/article/abs/pii/S2352938526000261)
- **Google S2 super-resolution.** Building mIoU 78.3% and count R² 0.912. It struggles with small buildings among trees, and change detection was not evaluated — [arXiv 2310.11622](https://arxiv.org/html/2310.11622v2)
- **Identifying new urban constructions** with UAV, Google Earth and Sentinel-2 imagery has been studied comparatively — [Remote Sensing 14(13):3227, 2022](https://doi.org/10.3390/rs14133227) (numbers not retrieved)

### Inferences
- **Village aggregates.** Per-house recall of about 40–70% under canopy is a plausible range given the above, but that is an inference, not a published figure. The paint-targeting goal is village ranking, so per-village counts and ranks can still be within 4–5% if errors are unbiased across villages. Report errors at village level, e.g. Spearman ρ of ranks against a Wayback-labelled village sample, alongside per-object recall.
- **Backtest design.** Open Buildings Temporal 2022→2023 (building_fractional_count delta) gives free labels to measure recall by house-size and canopy class before and after the max/P90 and persistence changes.

### Gaps
- I found no peer-reviewed accuracy for individual new <300 m² houses from S1/S2 in South Asia or the humid tropics.
- Numbers for the Remote Sensing 14(13):3227 paper were not retrieved.

---

## Priority list (inferred from the above; ordered by expected FN reduction per unit effort)
1. **Max/P90/count(z>3) patch reducers** on per-pixel Δ brightness, BSI, NDBI and NDVI z-scores (2026 vs a 2023–25 baseline), then retrain the L1 logistic. GEE cost is small. Expected main effect: recall ↑ for canopy houses.
2. **2023–2025 multi-year per-pixel baseline**, plus a "2026 > max(prior years)" gate in the north laterite stratum. Effect: FP ↓ there, which allows lower cut-offs elsewhere (recall ↑).
3. **Per-date persistence**: ≥2–3 clear S2 dates in Jan–Mar 2026, and an S1 ΔVV sustained Oct 2025–Mar 2026. Effect: precision ↑, enabling lower per-date thresholds.
4. **Stratified threshold calibration** by built-context density and north/south. Literature analogue: F1 +0.04.
5. **S1 per-pixel votes**: ΔVV, ΔVV/VH, ΔGLCM contrast, ascending and descending combined.
6. **Satellite Embedding dot-product vote** and **CCDC on S1** as extra ensemble votes. Validate on the 2022→23 backtest before trusting them.
7. Skip for now: InSAR coherence (40–80 m pixels), Schug-scale KRR unmixing (heavy CPU), and Sirko-style super-resolution (GPU plus high-resolution labels).
