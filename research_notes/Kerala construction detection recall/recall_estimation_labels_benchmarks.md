# Recall estimation, recall-first candidates, label strategy, and SOTA benchmarks for Kerala NEW+CLR detection

Scope: (1) design-based estimation of true recall/omission and area for a rare change class; (2) recall-first third candidate branches; (3) active learning and spatial CV; (4) published accuracy for small-building and new-construction detection at 10 m vs VHR; (5) rating the current A+B system.

## 1. How to estimate TRUE recall (omission) and area of NEW+CLR with confidence intervals

### Takeaway
The current "recall 0.86 / 0.89" figures are **relative recall**: they are measured against the union of what A and B found, so they are upper bounds. True recall can only be estimated from a **probability sample of the whole map**, including unflagged land. That sample should be stratified by map output, with a **buffer/near-miss stratum** to catch omissions, and analysed with Olofsson-style area-weighted estimators. For a ~1% change class, a 95% CI on recall of about ±0.12 needs roughly **2,000–2,500 labelled grid cells**, most of them in unflagged strata. With about 400 cells the CI is ±0.35, which is useless.

### Cited findings
- **Olofsson et al. 2014**, "Good practices for estimating area and assessing accuracy of land change", *RSE* 148:42–57, doi:10.1016/j.rse.2014.02.015 ([Nottingham repository](https://eprints.nottingham.ac.uk/44846)). The good practices are a probability sampling design, a reference classification that is clearly better than the map, and area estimates with CIs taken from the reference column, not from map pixel counting ([PDF copy](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).
- **Estimators** (stratified random sampling with map classes as strata; W_i = mapped area proportion of stratum i, n_ij = sample counts) ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)):
  - Cell proportions: p̂_ij = W_i · n_ij / n_i· (Eq. 4)
  - User's accuracy (precision) Û_i = p̂_ii / p̂_i·. Producer's accuracy (recall) P̂_j = p̂_jj / p̂_·j. Overall accuracy Ô = Σ p̂_jj.
  - Area proportion of class k: p̂_·k = Σ_i W_i n_ik / n_i· (Eq. 9). Area Â_k = A_total · p̂_·k.
  - SE of the area proportion: S(p̂_·k) = sqrt( Σ_i W_i² · (n_ik/n_i·)(1 − n_ik/n_i·) / (n_i· − 1) ) (Eq. 10). 95% CI = ±1.96·SE.
  - The paper recommends estimating area from the reference column p̂_·k, because the map-based p_k· (pixel counting) is "known with certainty but likely biased".
- **Sample size** (Cochran Eq. 5.25 as used by Olofsson, Eq. 13): n ≈ (Σ W_i S_i / S(Ô))², with S_i = sqrt(U_i(1−U_i)). For simple random sampling: n = z²·O(1−O)/d² (Eq. 12) ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).
- **Allocation rule:** put **50–100 samples in each rare change stratum** and allocate the remainder proportionally to the stable strata. Iterate on the anticipated SEs. A poor allocation inflates SEs but does not bias the estimates ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).
- **Worked example** (change classes W = 0.020 and 0.015; total n = 641; 75 samples per change stratum) ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)):
  - Deforestation user's accuracy 0.88 ± 0.07.
  - Deforestation **producer's accuracy only 0.75 ± 0.21**.
  - So even a textbook design leaves recall of a rare class with a very wide CI, because omitted change hides in the huge stable strata.
- **Omission problem and the buffer stratum** (Olofsson, Arévalo, Espejo et al. 2020, "Mitigating the effects of omission errors on area and area change estimates", *RSE* 236:111492) ([record](https://addi.ehu.es/handle/10810/59883)):
  - Omission errors add considerable uncertainty, and the effect is exacerbated when the stable area is large relative to the change area.
  - The paper proposes splitting large stable strata.
  - Arévalo, Olofsson and Woodcock 2020 report that adding a **buffer stratum around mapped change reduced area-estimate uncertainty by up to 98%**. A 2026 South-American tree-crop study used buffer widths of 300–2,000 m ([search summary of these sources](https://addi.ehu.es/handle/10810/59883); [arXiv 2602.17372](https://arxiv.org/pdf/2602.17372)).
- **Strata that are not map classes** (for example village, built-density class, or candidate-branch flags): use the estimators of **Stehman 2014**, "Estimating area and map accuracy for stratified random sampling when the strata are different from the map classes", *IJRS* 35:4923–4939. They are implemented in the R package `mapaccuracy::stehman2014` ([CRAN doc](https://stat.ethz.ch/CRAN/web/packages/mapaccuracy/refman/mapaccuracy.html)).
- **Assessment unit:** the Olofsson variance formulas assume a hard-classified pixel unit and "would not apply to a polygon assessment unit or to a mixed pixel situation" ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)). Use fixed grid cells, for example 20×20 m or 30×30 m, as the sampling unit. Do not use detected objects.

### Inferences (own calculation; assumptions stated)
- **Proposed design for the Kerala plain villages:**
  - Unit: 20–30 m grid cell. Reference label: NEW / CLR / no-change from Google Earth Pro historical imagery, plus S2 for the Jan–Mar 2025 vs Jan–Mar 2026 dates.
  - Strata:
    - S1 = flagged by A or B (W ≈ 1%).
    - S2 = **buffer**: within 100–150 m of existing built-up or roads, not flagged. This is where new Kerala houses actually go (W ≈ 10%).
    - S3 = flagged only by the recall-first candidate branch (W ≈ 3%).
    - S4 = rest: paddy, deep coconut, water (W ≈ 86%).
  - Optionally stratify further by district so domain-specific recall can be reported. Estimate with Stehman-2014 or Olofsson formulas.
- **Illustrative anticipated recall CIs** (ratio-estimator variance; scratch script, not a published number). Assumptions: true change 1.0% of area; S1 precision 0.65; change prevalence 1.5% in S2, 1% in S3, 0.05% in S4; implied true recall 0.78.

  | Cells (S1/S2/S3/S4) | Total | Recall 95% CI | Area relative SE |
  |---|---|---|---|
  | 100/100/100/100 | 400 | ±0.35 | 24% |
  | 150/300/150/400 | 1,000 | ±0.19 | 13% |
  | 200/500/200/600 | 1,500 | ±0.15 | 11% |
  | 300/800/300/1,000 | 2,400 | ±0.12 | 8% |
  | 2 strata only (flagged/unflagged), 100 + 3,000 | 3,100 | ±0.13 | — |

  The buffer stratum buys roughly the same precision with about 25% fewer labels. The S4 omission rate dominates the variance. If S4 prevalence is near zero (check with 300–500 cells), labels can be moved into S2.
- **True recall decomposes as:** true recall = relative recall (vs the A∪B union) × recall of the union vs the truth. If manual GE checks keep finding plots that neither branch catches, the union recall may be about 0.7–0.85. In that case the true combined recall is roughly 0.86 × 0.75 ≈ 0.6–0.7, not 0.86. This is an inference; it must be measured with the S2/S4 sample.
- **Unit-level vs object-level recall:** a 100 m² house covers about 1 S2 pixel. Report recall both per-cell (area-weighted, Olofsson) and per-building (the count of new houses hit, from a GE polygon sample). Paint targeting cares about counts per village, so a **village-level rank correlation** (Spearman ρ of estimated vs reference new-house counts in 30–50 fully labelled villages) is the decision-relevant metric.

### Gaps
- I found no published sample-size study specific to building-change classes at 0.5–2% prevalence. The numbers above are my own planning calculation using Olofsson's formulas.
- I could not read the full text of Olofsson et al. 2020, so its exact buffer-split recommendations are not verified. The "up to 98%" figure comes from Arévalo et al. 2020 as quoted in search summaries.

## 2. Recall-first candidate generators (a third branch to catch what A and B miss)

### Takeaway
No source gives a published, validated recall number for S1 backscatter rise, NDBI/BSI rise, or embedding cosine distance as detectors of *small rural new buildings*. All are plausible high-recall, low-precision screeners. The best-documented options are:
- **Google Satellite Embedding (AlphaEarth) year-to-year angle**, which is officially intended for change detection;
- **S1 multi-temporal intensity/coherence**, with reported change OA of about 78–83%;
- **Open Buildings 2.5D Temporal**, a sub-pixel building-presence product, although it ends at 2023 and so only helps the 2022→2023 backtest.

### Cited findings
- **Satellite Embedding V1 (AlphaEarth Foundations)** ([GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL); [paper arXiv 2507.22291](https://arxiv.org/html/2507.22291v2)):
  - 64-D unit-length embeddings at 10 m, annual. The embedding space is consistent across years, so change can be detected through the dot product or angle between years.
  - The paper claims it beats prior featurizations on mapping evaluations, but those are classification and regression tasks. **No published change-detection recall/precision.**
  - Google's "detect change" tool built on it warns that it may highlight changes "that may not be relevant… or visible in imagery" and asks users to verify against historical imagery ([Google detect-change doc](https://developers.google.com/maps/documentation/earth/detect-change)).
- **Open Buildings 2.5D Temporal** (Sirko et al. 2023/2024, "High-Resolution Building and Road Detection from Sentinel-2", [arXiv 2310.11622](https://arxiv.org/abs/2310.11622); [Google blog, 19 Sep 2024](https://research.google/blog/open-buildings-25d-temporal-dataset-tracks-building-changes-across-the-global-south/); [GEE](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1)):
  - Annual presence, fractional count and height for **2016–2023**, built from up to 32 S2 frames.
  - The S2 student model reaches 78–79% mIoU vs 85.5% for the VHR teacher. Building count R² = 0.91. Height MAE 1.5 m.
  - Buildings smaller than one S2 pixel can be detected, but very small structures are missed. In humid regions there may be only 1–2 cloud-free images per year, which lowers reliability.
  - It does not cover 2025→2026, so it can only serve as a candidate or label source for the **2022→2023 backtest**.
- **Sentinel-1 intensity/coherence:**
  - SAR time series plus spectral angle mapping gave short-term urban-change OA of 78%, better than bi-temporal methods ([MDPI Remote Sens 14(4):1043](https://www.mdpi.com/2072-4292/14/4/1043)).
  - Temporal autocorrelation of hyper-temporal S1 VV backscatter has been used to map settlement expansion, including informal settlements (Stellenbosch study; [search summary](https://www.mdpi.com/2673-7418/3/3/23)).
  - Intensity-based change detection can miss cases where scatterers change but their number stays the same ([ISPRS 2025](https://isprs-archives.copernicus.org/articles/XLVIII-G-2025/55/2025/isprs-archives-XLVIII-G-2025-55-2025.pdf)).
- **Dynamic World built at a lower threshold:**
  - DW built class vs expert consensus: **user's 86.7%, producer's 88.4%**.
  - Labels used a **50×50 m minimum mapping unit (5×5 pixels)**, so DW was trained and validated on built *clusters*, not single houses ([Brown et al. 2022, Sci Data 9:251](https://pmc.ncbi.nlm.nih.gov/articles/PMC9184477)).
  - Mixed classes such as built and shrub had lower accuracy in an independent UMD-GLAD check (same source).

### Inferences
- DW's 50×50 m MMU explains why Branch A misses isolated 80–250 m² houses: one new house in coconut canopy raises P(built) only marginally. Lowering the threshold raises recall mainly in dense peri-urban fringes, and FPs rise in paddy and wetland (consistent with the Thrissur precision of 0.19).
- **Suggested third branch, "C-recall":** a union of three signals, restricted to the 150 m buffer of roads and existing built-up:
  - (a) embedding angle 2025→2026 in the top 2–3% of the village distribution;
  - (b) S1 VV/VH median rise > 2–3 dB on Jan–Mar composites;
  - (c) BSI/NDBI rise with an NDVI drop (CLR).
  
  Use C as a *sampling stratum* (S3 above) and as an active-learning pool, not as final output, until its precision is measured.
- Backtest C on 2022→2023 against Open Buildings Temporal presence/count increases, a cheap label proxy with about 79% mIoU.

### Gaps
- I found no peer-reviewed recall numbers for embedding-distance change on small buildings, or for S1-rise detection of single rural houses in tropical villages.
- I found no Kerala- or India-specific study.

## 3. Active learning, label budget and spatial cross-validation

### Takeaway
Random CV on clustered labels overstates skill. Use **village- or district-blocked CV** (Roberts 2017), report the **area of applicability** (Meyer & Pebesma 2021), and treat each new district as a domain shift. For labels, the AL literature shows that the choice of uncertainty metric matters less than simply sampling rare and uncertain changes. Mix uncertainty sampling with spatially stratified random samples so the validation sample stays probability-based.

### Cited findings
- **Roberts et al. 2017**, "Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure", *Ecography* 40:913–929 ([PDF](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)). Ignoring dependence structure leads to "serious underestimation of predictive error". Block CV is "nearly universally more appropriate" when predicting to new data or predictor space.
- **Ploton et al. 2020**, "Spatial validation reveals poor predictive performance of large-scale ecological mapping models", *Nature Communications* 11:4540, doi:10.1038/s41467-020-18321-y. For central-African biomass, R² ranged from **0.53 under random CV to 0.14 under spatial CV**, depending on the evaluation strategy (numbers as quoted in [arXiv 2605.13689](https://arxiv.org/pdf/2605.13689); I could not open the original).
- **Meyer & Pebesma 2021**, "Predicting into unknown space? Estimating the area of applicability of spatial prediction models", *Methods Ecol Evol* 12(9):1620–1633 ([arXiv](https://arxiv.org/abs/2005.07939)). A dissimilarity index (DI) is the minimum importance-weighted distance to the training data in predictor space. The AOA is the region where DI ≤ the threshold derived from CV, i.e. where CV error is expected to hold.
- **Counterpoint:** Wadoux et al. 2021 argue that spatial CV is not the right tool for map accuracy, and that **design-based probability sampling** is ([search summary](https://ar5iv.labs.arxiv.org/html/2005.07939)). This supports section 1: use spatial CV for model selection and a probability sample for reported accuracy.
- **Active learning for change detection:**
  - Růžička et al. 2020, "Deep Active Learning in Remote Sensing for data efficient Change Detection" ([arXiv 2008.11201](https://arxiv.org/abs/2008.11201)). Changes are rare and varied, so a representative training set is hard to collect up front. Ensemble-variance and entropy acquisition were compared; the choice of AL method and uncertainty metric was "less critical", and all quickly reached baseline performance with a fraction of the labels.
  - Tuia et al. survey of AL for RS classification (committee, margin, posterior-probability heuristics) ([arXiv 2104.07784](https://arxiv.org/pdf/2104.07784)).
  - Ding et al. 2025 survey of sample-efficient change detection: small or rare change types lack training samples ([arXiv 2502.02835](https://arxiv.org/html/2502.02835v1)).

### Inferences (practical protocol)
- **Label budget per new district** (heuristic; no published "labels per district for stable AUC" figure was found):
  - The AUC SE for n_pos positives and n_neg negatives is ≈ sqrt(AUC(1−AUC)/min(n_pos,n_neg)) (Hanley–McNeil approximation).
  - At AUC 0.82, 100 positives gives SE ≈ 0.04 and 200 positives gives SE ≈ 0.027.
  - Practical target: **150–250 positives plus an equal number of hard negatives per agro-ecological domain**. Group districts into roughly three domains: urban fringe (Ernakulam-type); paddy/wetland/coconut (Thrissur–Alappuzha–Kuttanad); midland laterite.
- **Per labelling round in the portal:**
  - 60% uncertainty (score 0.3–0.6) from A and C candidates, spread across villages by spatial stratification so no single village dominates;
  - 20% diversity (k-means on the 32 features or the embedding, one cell per cluster);
  - 20% probability sample from section 1 strata. **Keep these as a separate holdout and never train on them.**
- **CV:** leave-one-district-out (domain shift) plus village-blocked CV within a district. Compute the AOA from the L1 model's features and flag villages outside it in the ranking, as these are likely to resemble the Thrissur failure.
- The Ernakulam→Thrissur precision drop (0.74 → 0.19 for the A rule) is a textbook out-of-AOA case. The village-held-out AUC of 0.82 within Ernakulam should not be quoted as a state-wide number.

### Gaps
- I found no published guidance on labels per district for stable AUC in building-change detection. The figures above are a statistical heuristic.
- I found no AL paper that explicitly uses spatially balanced batch selection for change detection.

## 4. Published SOTA accuracy for small-building and new-construction detection; what is realistic at 10 m

### Takeaway
Even with 4 m Planet monthly data and "omniscient" labels, the best **new-building change score in SpaceNet 7 was only 0.20**. Building F1 was 0.61. At 10 m S2, static footprint and built-up mapping in Africa reaches F1 of about 0.6, and the main error is that small buildings are missed. For 80–250 m² houses (1–2.5 S2 pixels) under cloud and canopy, **simultaneous per-building precision and recall ≥ 0.70 is above published SOTA for free 10 m data**. It is realistic only for (a) area- or cell-level aggregate change, (b) larger plots and clearings (CLR ≥ 300 m²), or (c) **village-level ranking**, where errors average out.

### Cited findings
- **SpaceNet 7** (Van Etten et al. 2021, "The Multi-Temporal Urban Development SpaceNet Dataset" / "The SpaceNet 7 Multi-Temporal Urban Development Challenge", PMLR 133; [arXiv 2102.11958](https://arxiv.org/pdf/2102.11958); [IQT winners](https://www.iqt.org/library/the-spacenet-7-multi-temporal-urban-development-challenge-announcing-the-winners)):
  - Data: about 4 m Planet monthly mosaics, 24 months, 101 AOIs, about 40,000 km².
  - Winner lxastro0 (single HRNet, upsampled 3×): **F1 0.61 ± 0.09, Track 0.61, Change score 0.20 ± 0.09, SCOT 0.41**. The baseline scored F1 0.46, change 0.06, SCOT 0.17. The other top-5 SCOT scores were 40.6, 39.8, 39.1 and 30.7.
  - The change score dominates SCOT because "change detection is much more difficult". Latitude correlates with SCOT at −0.70, attributed to seasonal foliage and lighting change, which applies equally to monsoon and coconut-canopy phenology.
  - Labels were made with VHR help and are "far higher quality than what the imagery merits". This label quality is why small buildings at 4 m scored about 5× better than expected.
- **Open Buildings (S2 student):** 78.3–79.0% mIoU vs 85.3–85.5% for the VHR teacher; count R² 0.91; very small structures missed; humid regions limited by clouds ([Google blog 2024](https://research.google/blog/open-buildings-25d-temporal-dataset-tracks-building-changes-across-the-global-south/); [arXiv 2310.11622](https://arxiv.org/abs/2310.11622)). No change precision or recall is published.
- **DLR "Do-it-yourself built-up mapping tool"** (Sentinel, Africa, *IJAEOG* 2026): best model **F1 0.59, recall 0.63, precision 0.51** vs building footprints, with higher accuracy in dense urban areas. Validated only for 2022, because footprints for other years were unavailable ([PDF](https://elib.dlr.de/223472/1/1-s2.0-S1569843226000695-main.pdf)).
- **Super-resolved S2 vs Copernicus VHR (2 m)** for building footprints (*Eur J Remote Sens* 2025): precision > recall across datasets, and S2 "misses significantly" small footprints that 2 m VHR detects ([T&F](https://www.tandfonline.com/doi/full/10.1080/22797254.2025.2517381)).
- **Dynamic World built:** UA 86.7% / PA 88.4% vs expert consensus, but at a 50×50 m MMU, i.e. clusters, not houses ([Brown et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9184477)).
- **WSF / GHSL:**
  - WSF2015 OA about 85–89%, kappa 0.63–0.77 ([search summary](https://eprints.soton.ac.uk/456336/1/remotesensing_14_00325_v2.pdf)).
  - GHSL accuracy rises along the rural→urban gradient, and omission is higher in sparse rural areas (Uhl & Leyk, [arXiv 2403.00166](https://arxiv.org/pdf/2403.00166)).
  - WSF-Evolution uses ancillary-data post-processing to reduce omission and commission ([DLR WSF_EVO](https://download.geoservice.dlr.de/WSF_EVO/)).
- **Reference for change-assessment numbers:** even a well-designed Landsat forest-change map in Olofsson 2014 has change PA of 0.75 ± 0.21 and UA of 0.88 ([Olofsson 2014](https://samv.elearning.unipd.it/mod/resource/view.php?id=94671)).

### Inferences
- **Realistic ceilings with free 10 m S1/S2 in Kerala:**
  - Per new house: precision and recall each around 0.4–0.6. SpaceNet-7 change score 0.20 at 4 m; DLR F1 0.59 for static mapping.
  - Per cleared plot ≥ 300 m² or per 30 m cell: about 0.6–0.75.
  - Village-level ranking (Spearman ρ vs reference counts): plausibly 0.7+, because village aggregates average pixel errors. This is the metric that matters for paint targeting.
- The Ernakulam 0.74/0.66 (A at 0.50) is at or above the published 10 m state of the art. It is, however, an object-level score on a label set biased toward detected candidates, and it is not reproduced in Thrissur.
- VHR (≤ 2 m, e.g. Planet SkySat or commercial 0.5 m) is what pushes per-building F1 above about 0.8. That is outside the free-data constraint, but a small VHR purchase for the probability-sample reference would be legitimate.

### Gaps
- I found no published precision/recall for **new-construction** detection specifically at 10 m in South Asia or tropical villages. The closest are SpaceNet 7 (4 m, global) and static S2 building maps.
- I found no accuracy figures for change in Open Buildings Temporal or WSF-Evolution at the rural-house scale.

## 5. Rating the current system (A + B), 1–10, against the literature

### Takeaway
The system is solid for free 10 m data, roughly at the published S2 state of the art in its home district. Its weak points are **unmeasured true recall**, **generalisation across landscapes** (Thrissur), and **Branch B precision**. Overall about 6/10. With a design-based recall estimate and per-domain models it could reach 7–8.

| Dimension | Score | Justification |
|---|---|---|
| Recall potential | **5/10** | A∪B relative recall is 0.86–0.89 but is only an upper bound. Manual checks find missed plots, and DW's 50 m MMU and the ≥300 m² object rule structurally miss isolated 80–250 m² houses. SpaceNet 7 (4 m) got only 0.20 on change, and static S2 detection misses small houses. True recall is unknown and is probably around 0.6–0.7. |
| Precision | **5/10** | 0.74 (A at 0.50) in Ernakulam is better than DLR's 0.51 for static S2 mapping, but combined precision is 0.60 on unseen villages, 0.47 in Thrissur, and 0.19 for the A rule in paddy/wetland. B has no score, and repainted roofs cause false positives (precision 0.49–0.83). |
| Generalisation | **4/10** | Village-held-out AUC 0.82 is within one district. The Ernakulam→Thrissur collapse is a domain shift that blocked and leave-district-out CV plus AOA would have flagged (Roberts 2017; Meyer & Pebesma 2021). |
| Cost | **9/10** | Free S1/S2/DW/embeddings, GEE noncommercial, Mac CPU, and about 1,800 labels plus a portal. A probability sample of about 2,000 cells is a few person-days in the portal. |
| Explainability | **8/10** | Rules plus L1 logistic regression on 32 named features are transparent, more so than the CNN entrants in SpaceNet 7. B's brightness rule is easy to explain, and so are its failure modes. |
| Scalability | **7/10** | GEE-native and statewide-capable, but each new agro-ecological domain needs its own labels, thresholds and AOA check, and B needs a score. |
| **Overall** | **~6/10** | At or near free-data SOTA in its home domain. Its accuracy claims are not yet defensible to a client until a design-based (Olofsson/Stehman) estimate gives true recall and area with CIs. |

### Inferences (priority actions implied by the literature)
1. Run the stratified sample from section 1: about 2,000 cells, with a buffer stratum, stratified by domain. Report true recall and area with 95% CIs, plus village-rank Spearman ρ.
2. Add the C-recall branch (embedding angle + S1 rise + BSI) as a sampling stratum and AL pool. Backtest it on 2022→2023 against Open Buildings Temporal.
3. Train per-domain models (or add domain features) with leave-district-out CV and an AOA mask. Give B a logistic score using roof-repaint negatives.
4. Set the target at the decision level (village ranking) as well as the pixel level. Literature suggests per-house P = R = 0.70 at 10 m is beyond the current state of the art.

### Gaps
- The ratings are expert judgement anchored to the cited benchmarks; no published rubric exists.
- True recall stays unknown until the probability sample is labelled.
