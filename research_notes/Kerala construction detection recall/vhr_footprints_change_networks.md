# VHR building footprints and bi-temporal change networks as a NEW vs RENO verifier (Kerala, Esri Wayback 0.3–0.6 m)

Verification note: items marked **[V]** were checked against the source in this session (Dec 2026). Items marked **[K]** are from model background knowledge with the canonical paper link and were NOT re-fetched this session. Treat [K] numbers as approximate and re-check them before quoting them externally.

## Q1. Off-the-shelf building segmentation on 0.3–0.6 m RGB (SAM family, Microsoft, Google, RAMP, Open Cities, SpaceNet/Inria/WHU/OpenEarthMap models)

### Takeaway
No public, permissively licensed model has been benchmarked on Kerala-like rural houses under palms. The realistic stack is a supervised UNet/HRNet-class segmenter fine-tuned on about 300–500 of our own Wayback chips, with SAM/SAM2 used only to refine masks from box or point prompts. Text-prompted LangSAM is convenient but has no published building IoU on satellite imagery. Microsoft's South Asia numbers (IoU 63%, recall 77%) show the ceiling of a strong production model in this region, and recall under tree canopy is the main weakness.

### Cited Findings
- **Microsoft Global ML Building Footprints** [V]: two-stage method (DNN semantic segmentation, then polygonisation), trained regionally on Bing imagery (Maxar/Airbus; Vexcel from 2025–26). South Asia: precision 94.8%, recall 76.7%, IoU 63.1%, false-positive rate 1.4%. India has no separate figure. Data licence is CDLA-Permissive-2.0. The repo does not say that model weights are released, so treat them as unavailable. Buildings under 10 m² were removed in the Nov 2026 release. — [microsoft/GlobalMLBuildingFootprints](https://github.com/microsoft/GlobalMLBuildingFootprints)
- **Google Open Buildings** [V]: polygons cover South Asia, including India. The model is described only in a technical report (Sirko et al. 2021, arXiv:2107.12283). No weights release was found. The Temporal (2.5D) product is a Sentinel-2 super-resolution model (arXiv:2310.11622), so it inherits the 10 m limitation that already gave AUC 0.49 on RENO vs NEW. — [Open Buildings site](https://sites.research.google/open-buildings/); [tech report](https://arxiv.org/pdf/2107.12283v2.pdf); [Google blog](https://blog.google/products/maps/google-open-buildings-dataset/)
- **RAMP (DevGlobal + WHO)** [V]: building segmentation model built for low- and middle-income countries, using the Eff-UNet architecture (CVPR-W 2020), TensorFlow. The checkpoint is bundled in the Radiant Earth repo, runs in Docker, and needs about 4 GB RAM for inference with GPU optional, so it is CPU-feasible. The model card says **CC BY-NC 4.0** (non-commercial), while the GitHub metadata says "other". **This is a licence risk for a paint-company use case.** Training chips and labels are published on Source Cooperative. No F1 figure was found in this session. — [radiantearth/model_ramp_baseline](https://www.github.com/radiantearth/model_ramp_baseline); [docs](https://radiantearth.github.io/model_ramp_baseline/docs); [source.coop/ramp](https://source.coop/ramp); [ramp-fair PyPI fork](https://pypi.org/project/ramp-fair)
- **samgeo / LangSAM** [V]: LangSAM is GroundingDINO (text to boxes) plus SAM (boxes to masks). The input must have a defined CRS. No building IoU on satellite imagery is published for stock LangSAM. — [samgeo text_sam docs](https://samgeo.gishub.org/text_sam)
- Prompt wording matters [V]. VTPSeg reports that adding synonym prompts ("roof", "house", "building") reduces missed detections, and simple prompts fail when object scale varies. — [VTPSeg, arXiv:2503.07911](https://arxiv.org/html/2503.07911v1)
- Text-guided SAM pipelines (Grounding DINO + SAM, CLIP + SAM) have been evaluated for RS segmentation in Text2Seg (2023). The 2026 AGILE paper evaluates zero-shot SAM + CLIP/GroundingDINO for building footprints on 40 cm airborne imagery. Its numbers could not be retrieved because the PDF was too large. — [Text2Seg, arXiv:2304.10597](https://arxiv.org/html/2304.10597v2); [AGILE 2026 PDF](https://www.bgd.ed.tum.de/pdf/2026_full_AGILE_segmentanything.pdf)
- SAM (Kirillov et al. 2023) and SAM2 (Ravi et al. 2024) give class-agnostic masks. The ViT-H image encoder has about 636M parameters [V, quoted in the AnyChange paper]. — [SAM arXiv:2304.02643](https://arxiv.org/abs/2304.02643) [K]; [SAM2 arXiv:2408.00714](https://arxiv.org/abs/2408.00714) [K]; [AnyChange](https://arxiv.org/html/2402.01188v4) [V]
- **OpenEarthMap** [K]: 0.25–0.5 m, 8 classes including building, 97 regions in 44 countries, with Asian/African rural scenes. It is the closest open sub-metre land-cover set to Kerala villages, and its licence is non-commercial (CC BY-NC-SA). — [arXiv:2210.10732](https://arxiv.org/abs/2210.10732)
- **Open Cities AI Challenge (DrivenData 2020)** [K]: African cities, 0.03–0.2 m drone imagery, with winning UNet-class solutions on GitHub (MIT). The GSD is much finer than Wayback z18, so a domain shift is expected. — [drivendata.org/competitions/60](https://www.drivendata.org/competitions/60/building-segmentation-disaster-resilience/)
- **SpaceNet 7 / Inria / WHU building** [K]: Inria is 0.3 m aerial imagery of US and EU towns. WHU aerial is 0.3 m Christchurch. SpaceNet 7 is 4 m Planet imagery, too coarse for 80–250 m² footprints. None contains tropical canopy-occluded rural houses.

### Inferences
- **Per-chip CPU cost (estimate, not measured):** a UNet-ResNet34 or Eff-UNet on a 256×256 chip runs in roughly 0.05–0.2 s on an M-series CPU. SAM ViT-B is about 1–3 s per image embedding, and ViT-H is about 5–15 s. At about 2 dates × a few thousand candidates, even SAM ViT-B is CPU-feasible overnight. Benchmark this locally before relying on it.
- At 0.3–0.6 m, a 100 m² house is about 280–1,100 px, which is enough for footprint IoU comparison. A 4 px object rule at 10 m is irrelevant here.
- Microsoft's 76.7% South Asia recall implies that about 1 in 4 existing houses would be missed in a given year. If a house is missed in 2025 and found in 2026, a pure "footprint absent then present" rule labels it NEW, which creates **false NEW**. Year-1 misses therefore directly erode the precision we are trying to gain. Mitigations: require the 2025 chip to show a clean ground or vegetation class (not "uncertain"), and use the max over several Wayback captures per period.

### Gaps
- No published building IoU or F1 specific to Kerala, India, or palm-canopy villages from any model.
- No measured CPU latency per 256² chip in the sources fetched. The figures above are estimates.
- The RAMP F1 and its exact licence (CC BY-NC vs "other") were not resolved.

## Q2. Bi-temporal change networks (BIT, ChangeFormer, SNUNet, TinyCD, ChangeMamba, Changen2/ChangeStar, AnyChange, SCanNet)

### Takeaway
Supervised CD networks reach about 88–94 F1 on in-domain building benchmarks, but they need in-domain fine-tuning and are fragile to misregistration and off-nadir differences (S2Looking F1 is far lower). Zero-shot AnyChange has high recall (83–85%) but precision of only about 13% on LEVIR-CD. **For NEW vs RENO, a tiny supervised Siamese model (TinyCD, 0.29M params) fine-tuned on our ~1,800 labelled patches is the most practical CPU option.** Use AnyChange-style SAM-embedding similarity as an extra feature, not as a decision rule.

### Cited Findings
- **ChangeMamba (MambaBCD), 2024, TGRS** [V], F1 on SYSU / LEVIR-CD+ / WHU-CD:
  - MambaBCD-Tiny: 81.29 / 88.04 / 93.33 (17.13M params, 45.7 GFLOPs)
  - MambaBCD-Base: 83.11 / 88.39 / 94.19 (84.7M params)

  Same table, same order:
  - BIT-18: 80.41 / 82.28 / 90.33 (11.5M)
  - ChangeFormerV1: 77.69 / 79.51 / 87.43 (29.8M)
  - SNUNet: 73.14 / 74.70 / 87.70 (10.2M)
  - FC-Siam-Diff: 75.79 / 77.57 / 87.67 (1.35M)

  The weights are public. The Mamba CUDA kernels make CPU use awkward. — [arXiv:2404.03425](https://arxiv.org/html/2404.03425v3); [github MambaCD](https://github.com/ChenHongruixuan/MambaCD/blob/master/README.md)
- Third-party reproduction gives ChangeMamba a WHU-CD F1 of 92.55, against 94.19 self-reported, so reported numbers vary with setup. — [arXiv:2605.12282](https://arxiv.org/pdf/2605.12282) [V via search snippet]
- **TinyCD (2022)** [V]: a Siamese UNet with about 0.29M params and 11.2 GFLOPs. The original paper reports LEVIR-CD F1 0.9105, against 0.8931 for BIT and 0.9040 for ChangeFormer in its table. A 2025 paper measured 90.33 F1, which dropped to **56.74 when the image order was swapped**, so the model is direction-sensitive. That is relevant because we want directional NEW (absent then present) and not demolition. Code is at AndreaCodegoni/Tiny_model_4_CD. — [arXiv:2207.13159](https://arxiv.org/abs/2207.13159v2); [Compress-Align-Detect, arXiv:2507.15578](https://arxiv.org/pdf/2507.15578)
- **AnyChange (Zheng et al., NeurIPS 2024)** [V]: zero-shot method. SAM masks are proposed per date, and change = negative cosine similarity of mask-averaged SAM embeddings across dates, in both directions, with a 155° angle threshold. Pixel F1 / precision / recall:

  | Setting | LEVIR-CD | S2Looking |
  |---|---|---|
  | ViT-B, no prompt | 23.4 / 13.7 / 83.0 | 7.4 / 3.9 / 94.0 |
  | ViT-H, 1 point prompt | 38.6 / 30.9 / 51.4 | — |
  | ViT-H, 3 point prompts | 42.2 / 28.5 / 81.1 | — |

  Precision is understated because "any change" is not fully labelled on building datasets. Colour jitter changes mask AR by less than 2%. Misregistration and season are not discussed. Code: Z-Zheng/pytorch-change-models. — [arXiv:2402.01188](https://arxiv.org/html/2402.01188v4)
- **Changen2 (2024)** [V]: a generative change foundation model. ChangeStar pretrained on the synthetic Changen2-S1-15k set closes the zero-shot gap to supervised to about 3% on LEVIR-CD and about 10% on S2Looking and SECOND. Zero-shot F1 ranges from 35.8 (R-18) to 52.7 (ViT-L) in one table, so the extraction was ambiguous. The paper claims +16.4 F1 over AnyChange on SECOND. Public weight availability was not confirmed. — [arXiv:2406.17998](https://arxiv.org/html/2406.17998v1)
- **SCanNet (2023)** [K]: semantic CD (from-to classes) on SECOND and Landsat-SCD. It is useful only if we want a "land to building" transition class. — [arXiv:2212.05245](https://arxiv.org/abs/2212.05245)
- **Open-CD toolbox** [K] implements BIT, ChangeFormer, SNUNet, TinyCD and others in MMSeg with pretrained configs (Apache-2.0). — [likyoo/open-cd](https://github.com/likyoo/open-cd)
- **Misregistration** [V]: no standard robustness benchmark exists. A 2025 non-registration CD paper says prior work simulated only a single warp state and finds SOTA methods degrade. In a WACV-2026 test on VL-CMU-CD with induced misalignment, BIT F1 fell 54.5 → 46.8 → 44.5 (low → medium → high misalignment). A method trained on shifted data dropped IoU 86.25 → 83.23 on LEVIR-CD at 8 px shift. — [arXiv:2505.09939](https://arxiv.org/html/2505.09939v1); [DiffRegCD WACV 2026 suppl.](https://openaccess.thecvf.com/content/WACV2026/supplemental/Madani_DiffRegCD_Integrated_Registration_WACV_2026_supplemental.pdf); [arXiv:2511.07976](https://arxiv.org/html/2511.07976v1); [arXiv:2601.07805](https://arxiv.org/pdf/2601.07805)
- **Off-nadir, illumination and rural complexity** [V]: S2Looking authors report methods perform "much poorer" on S2Looking than on LEVIR-CD+, attributing this to view angle, illumination and complex rural scenes. — [S2Looking, arXiv:2107.09244](https://arxiv.org/abs/2107.09244v3)

### Inferences
- Wayback captures for one location in 2025 and 2026 often come from different sensors and off-nadir angles (Maxar/Vantor vintages). That makes our pairs S2Looking-like, not LEVIR-like, so plan for about 60–70 F1 out of the box rather than about 90.
- **Recommended design (CPU):**
  1. Per-date footprint masks from a fine-tuned segmenter, using the max over 2–3 Wayback captures per period.
  2. Object-level matching: a NEW candidate is a 2026 polygon with IoU < 0.2 against any 2025 polygon within a ±3–5 px search window that absorbs misregistration. RENO is IoU > 0.5 with a colour/brightness change.
  3. Add the AnyChange cosine similarity of SAM embeddings inside the 2026 mask as a continuous feature.
  4. Feed these to a small logistic or GBM classifier trained on the ~1,800 labels.

  Object-level matching with a shift tolerance is inherently more robust to misregistration than pixel-difference CD.
- RENO is, by construction, "same footprint, different colour". Pixel CD networks trained on LEVIR/WHU learned to ignore roof recolouring, because LEVIR labels only building appearance and disappearance. That is a favourable inductive bias for suppressing RENO, but it is an inference and has not been tested.

### Gaps
- No CD model has been benchmarked on Esri Wayback pairs, or on Indian or Kerala villages.
- No published per-chip CPU latency for any CD network.
- Changen2 checkpoint availability and licence are unconfirmed.

## Q3. Change datasets for pretraining: which is closest to rural tropical small houses

### Takeaway
**S2Looking** (rural, 0.5–0.8 m, off-nadir, separate new-built and demolished labels) is the closest public match to Kerala Wayback pairs. LEVIR-CD/LEVIR-CD+ are the standard secondary sets. OSCD, SpaceNet 7 and DynamicEarthNet are too coarse for footprint verification but relevant to the Sentinel candidate generator.

### Cited Findings
- **S2Looking** [V]: 5,000 registered bitemporal pairs, 1024², 0.5–0.8 m, rural areas worldwide, more than 65,920 change instances, with separate newly-built and demolished label maps. Remote Sensing 13:5094 (2021). — [arXiv:2107.09244](https://arxiv.org/abs/2107.09244v3)
- **LEVIR-CD / LEVIR-CD+** [K]: 637 pairs, 1024², 0.5 m, Google Earth imagery of Texas suburbs, 5–14-year gaps. The labels are building change only. — [Chen & Shi 2020, Remote Sensing 12:1662](https://www.mdpi.com/2072-4292/12/10/1662)
- **WHU-CD** [K]: 0.3 m aerial imagery, Christchurch, 2012 → 2016 post-earthquake rebuilding. — [Ji et al. 2019 TGRS](https://doi.org/10.1109/TGRS.2018.2858817)
- **SYSU-CD** [K]: 20k pairs, 0.5 m, Hong Kong, multi-class urban change. — [Shi et al. 2022 TGRS](https://doi.org/10.1109/TGRS.2021.3085870)
- **xBD** [K]: 0.8 m Maxar pre/post-disaster imagery with damage-graded footprints. It includes Asian floods but is damage-oriented. — [arXiv:1911.09296](https://arxiv.org/abs/1911.09296)
- **SpaceNet 7 (MUDS)** [K]: 4 m Planet monthly mosaics with per-building IDs over about 2 years, 101 AOIs. It is good for temporal persistence logic, but houses of 80–250 m² are only 5–15 px. — [arXiv:2102.04420](https://arxiv.org/abs/2102.04420)
- **OSCD** [K]: Sentinel-2 13-band, 24 urban pairs. **DynamicEarthNet** [K]: Planet 3 m daily, 75 AOIs, monthly land-cover labels. **Hi-UCD** [K]: 0.1 m aerial, Tallinn, semantic change. — [OSCD arXiv:1810.08468](https://arxiv.org/abs/1810.08468); [DynamicEarthNet arXiv:2203.12560](https://arxiv.org/abs/2203.12560); [Hi-UCD arXiv:2011.03247](https://arxiv.org/abs/2011.03247)

### Inferences
- Pretrain or initialise on S2Looking (new-built channel only) plus LEVIR-CD+, then fine-tune on our ~1,800 patches.
- None of these sets has a labelled "repaint/re-roof" class, so RENO must be supervised from our own labels.

### Gaps
- Dataset licences (several are research-only) were not verified this session.
- No public South Asian or tropical sub-metre change dataset was found.

## Q4. Esri World Imagery / Wayback licence for ML input, and alternatives

### Takeaway
**High licence risk.** Esri's published conditions for AI extraction from World Imagery limit derived outputs to **non-commercial** use, inside ArcGIS, via tile packages, with a cap of 150k tiles. A paint-company commercial ranking does not obviously qualify. Maxar Open Data is CC BY-NC. Google tiles are not a safe substitute. Get written clarification from Esri, or budget for licensed imagery.

### Cited Findings
- Esri's blog on AI extraction from World Imagery [V via search summary; the page returned 403 on direct fetch] lists these conditions: derived outputs (vector and raster) for **non-commercial** use only; derived rasters not shared outside the organisation; AOI exported to a tile package; **150,000-tile limit**; use **within ArcGIS**. — [Esri blog](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/learn-to-use-ai-to-extract-information-from-world-imagery)
- The World Imagery item is "not intended" for offline tile export, and the separate "World Imagery (for Export)" layer exists for that. Wayback Export is a beta feature for small-volume tile export for ArcGIS apps, with a minimum zoom of 12. — [Esri Community thread](https://community.esri.com/t5/arcgis-online-questions/current-terms-of-use-for-http-services/td-p/173432); [Wayback blog](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/create-more-with-world-imagery-wayback)
- Esri E300 Product-Specific Terms (updated Nov 2025) include a clause that customers may not use ML or AI to generate external databases. It applies to Esri products generally. — [E300 change notice](https://www.esri.com/content/dam/esrisites/en-us/media/legal/ma-and-prod-spec-scope-of-use-changes/term-changes-web-notice-e300-11-13-25.pdf)
- Attribution is required ("Esri, Vantor, Earthstar Geographics, GIS User Community"). The website terms let Esri decide whether a use is "Noncommercial". — [Esri website terms](https://www.esri.com/content/dam/esrisites/en-us/media/legal/terms-and-conditions/website-terms.pdf); [World Imagery item](https://goto.arcgis.com/maps/World_Imagery)
- **Maxar/Vantor Open Data** [V]: CC BY-NC 4.0. Releases are disaster activations only (one India example is Uttarakhand 2021), and commercial users must buy. — [AWS registry](https://registry.opendata.aws/maxar-open-data/index.html); [Maxar Uttarakhand](https://blog.maxar.com/for-a-better-world/2021/open-data-response-to-flooding-in-uttarakhand-india)
- **Google Maps Platform:** the search found no explicit ML clause in the Service Specific Terms excerpts. The general terms restrict caching and scraping. [K] The Maps Platform terms prohibit extracting or creating content from imagery, including tracing, so treat Google tiles as **prohibited**. — [Maps service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)
- [K] Bing Maps aerial: the Microsoft terms permit OSM tracing only; ML or derived-dataset use requires a licence. Mapbox Satellite: the ToS prohibits deriving data or training models without an enterprise agreement. ISRO Bhuvan: Cartosat-2/3 (0.65 m / 0.28 m) can be bought via NRSC; free Bhuvan visualisation is not licensed for bulk download. These were not verified this session.

### Inferences
- Lower-risk options, in order:
  1. Use Wayback only for **human visual QA** on a small labelled sample. This is closer to the permitted "trace/validate" use.
  2. Buy NRSC Cartosat-3 or a commercial archive (Vantor, Airbus, Planet SkySat) only for the top-ranked villages.
  3. Get written permission from Esri, or an ArcGIS commercial licence covering AI extraction.
- Running a model on about 1,800 × 2 dates × a few captures of z18 tiles is about 10–30k tiles, which is under 150k. The binding constraint is commercial use, not volume.

### Gaps
- The exact current World Imagery item ToU text was not retrieved (the blog returned 403 and the item page was not fetched). Confirm with Esri legal.
- NRSC Cartosat pricing and licence for derived products were not checked.

## Q5. Expected precision gain for Branch B, and handling of tree occlusion

### Takeaway
No published study measures "VHR footprint verifier on top of a 10 m change detector" precision for roof-repaint false positives. Analogous evidence (Microsoft FP rate 1.4%; AnyChange point-prompt precision ~29–31%; supervised CD F1 ~88–94) suggests a well-tuned footprint verifier could remove most of the 80 RENO FPs. The plausible gain is precision 0.49 → ~0.8–0.9, but this is an estimate. Validate it on the existing ~1,800 labels before claiming it.

### Cited Findings
- No direct analogue found. A Nov 2026 India-motivated paper (Agra pilot, 48 patches) reports about 95% built-up accuracy and about 83% change accuracy, with no precision or recall and no RENO handling. — [arXiv:2611.24190](https://arxiv.org/abs/2611.24190)
- Microsoft footprints in South Asia: precision 94.8%, FP rate 1.4%, recall 76.7%. — [GlobalMLBuildingFootprints](https://github.com/microsoft/GlobalMLBuildingFootprints)
- AnyChange with point prompts placed at candidate locations raises LEVIR-CD precision from 13.3% to 28.5–30.9%. This is close to our setting, where the Sentinel candidate acts as the point prompt. — [AnyChange](https://arxiv.org/html/2402.01188v4)

### Inferences
- **Arithmetic for Branch B** (precision 0.49; RENO = 80 of 84 FPs):
  - Assume a verifier rejects 90% of RENO, rejects 50% of other FPs, and keeps 90% of true NEW. Precision is then about 0.49·0.9 / (0.49·0.9 + 0.51·(0.952·0.1 + 0.048·0.5)) ≈ 0.441 / (0.441 + 0.061) ≈ **0.88**.
  - Assume instead that it rejects only 70% of RENO and keeps 85% of NEW. Precision is then about 0.417 / (0.417 + 0.158) ≈ **0.72**.
  - These are scenario estimates, not results.
- **Tree occlusion:**
  1. Use several Wayback captures per period and take the union of footprints, because leaf-off and sun angle vary.
  2. Treat "canopy covers > 50% of buffer" as an ABSTAIN class and fall back to Branch A or the S2 rule, rather than forcing NEW or RENO.
  3. For CLR, use the change from vegetation to bare soil, plus scaffolding or rubble texture, instead of a footprint.
  4. Use a "roof visible both years with stable outline" test as the RENO signature, because a new house under palms usually shows cleared ground around it in 2026.
- Directional logic matters. TinyCD's order-swap collapse to 56.74 F1 shows that the model must be trained with the 2025 → 2026 order fixed.

### Gaps
- No published precision-gain numbers for this exact cascade.
- No study was found quantifying building-segmentation recall loss under coconut or areca canopy.
