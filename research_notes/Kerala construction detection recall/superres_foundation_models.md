# Sentinel-2 super-resolution and EO foundation models for small new-building detection (Kerala, 2025→2026)

Scale context (arithmetic, not a citation): an 80–250 m² roof covers 0.8–2.5 Sentinel-2 10 m pixels. At 2.5 m super-resolved scale it covers about 13–40 pixels. Under palms, the visible roof fraction is lower.

## 1. Does Sentinel-2 super-resolution (S2DR3, SEN2SR/OpenSR, SR4RS, DSen2, Satlas, LDSR, etc.) help detect 100–200 m² buildings, and is it safe for change detection?

### Takeaway
The best independent downstream test (TU Wien 2025, Austria cadastral buildings, 10 m→2.5 m, UNet) found that **no SR model beat plain interpolation** for building delineation. Bilinear and nearest-neighbour upsampling matched or beat SEN2SR, LDSR-S2, SR4RS, Swin2Mose, Evoland and DeepSent at both pixel and object level. Small buildings were hardest everywhere. SR adds per-date hallucination and spectral-shift risk, and that compounds when two dates are differenced. Do not add an SR stage for this project. Google's multi-frame "SR-like" student model is the one approach with strong numbers, but its weights are not openly available.

### Cited Findings
**Independent downstream benchmark (most relevant)**
- Hollendonner (TU Wien diploma thesis, Oct 2025) built an Austria dataset of orthophoto, Sentinel-2 and cadastral building masks. He super-resolved S2 from 10 m to 2.5 m with 8 SR models and compared them against interpolation, training a UNet on each. The abstract concludes: "models trained on interpolated images outperform those using Super-Resolution outputs" and SR "currently offers no advantage over interpolation methods." — [Hollendonner 2025, TU Wien](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)
- Table 4.2 of the same thesis gives building segmentation IoU / F1 for each input:

  | Input | IoU | F1 |
  |---|---|---|
  | Orthophoto | 0.552 | 0.681 |
  | Nearest neighbour | 0.354 | 0.485 |
  | Bilinear | 0.352 | 0.481 |
  | Bicubic | 0.348 | 0.477 |
  | **SEN2SR-RGBN** (best SR) | 0.349 | 0.478 |
  | Evoland | 0.346 | 0.475 |
  | SWIN2Mose | 0.344 | 0.473 |
  | SEN2SR-Lite | 0.341 | 0.468 |
  | SR4RS | 0.325 | 0.451 |
  | LDSR-S2 (diffusion) | 0.323 | 0.450 |
  | DeepSent | 0.320 | 0.445 |

  — [same thesis](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)
- The object-level "found fraction" (OFA) is also highest for interpolation: bilinear 0.322 vs SEN2SR-RGBN 0.292, LDSR-S2 0.272 and SR4RS 0.270 (orthophoto 0.581). SR beat interpolation only on images with no buildings. The author attributes this to SR detail being "irrelevant for the downstream task or offset by artefacts such as hallucinations," and notes that SR can change spectral signatures. — [same thesis](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)
- The thesis literature review cites Debella-Gilo (ESRGAN, S2→2 m, Norway). SR helped with large buildings, but "detecting small buildings remained problematic" and raster F1/IoU showed "negligible improvements." — [same thesis, §2](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)
- S2DR3 could not be benchmarked in that thesis because access was limited. The author had to contact the S2DR3 and Tracasa authors directly. — [same thesis](https://repositum.tuwien.at/bitstream/20.500.12708/221077/1/Hollendonner%20Samuel%20-%202025%20-%20Evaluating%20Sentinel-2%20Super-Resolution%20Algorithms...pdf)

**Per-model facts**
- **SEN2SR (ESA OpenSR, Aybar et al., *Remote Sensing of Environment* 334:115222, 2026):**
  - Outputs 2.5 m.
  - Licence is CC0-1.0.
  - Variants: SEN2SRLite (lightweight CNN, 10 bands), full SEN2SR (Mamba, needs a GPU with CUDA >12), LDSR-S2 (latent diffusion) and OpenSR-SRGAN.
  - Trained on 128×128 patches. `predict_large` tiles larger inputs.
  - Input is reflectance/10000 as float32. Install with `pip install mlstac sen2sr`.
  - Claims to be "radiometrically and spatially consistent": it constrains the output's low frequencies to match the S2 input.

  — [GitHub ESAOpenSR/sen2sr](https://github.com/ESAOpenSR/sen2sr); [PyPI sen2sr](https://pypi.org/project/sen2sr/0.5.0/)
- **S2DR3 (Gamma Earth, Y. Akhtman, Oct 2023):**
  - Single-image SR from all 12 S2 bands to 1 m/px.
  - It is a commercial product: the Medium post reports a usage rate of about 10,000 km²/day.
  - No licence was found. The author invites independent validation requests.
  - The S2DR2 post itself warns that downsampling the 1 m output loses much of its spatial resolution.

  — [Medium S2DR3](https://medium.com/@ya_71389/sentinel-2-deep-resolution-3-0-c71a601a2253); [Medium S2DR2](https://medium.com/@ya_71389/sentinel-2-deep-resolution-2-0-c3d530d9bdf8)
- **Google "High-resolution building and road detection from Sentinel-2" (arXiv 2310.11622, v2 2024):**
  - A teacher–student model takes 32 S2 L1C frames and predicts 50 cm building masks, with no explicit SR step.
  - Building mIoU is 78.3% vs 85.3% for the 50 cm teacher. A single frame at 10 m gives 67.4%.
  - Building-count R² is 0.912 (MAE 5.67) vs 0.955 for the teacher.
  - Failure cases include "small buildings among trees" and many small adjacent structures.
  - The validation set is Africa only. No code or weights have been released ("plan to make model resources available").

  — [arXiv 2310.11622](https://arxiv.org/html/2310.11622v2)
- **Multi-frame building SR:** Razzak et al. (arXiv 2111.03231) report that multi-image SR with radiometric-consistency losses improves building delineation over single-image SR. The abstract gives no numbers. — [arXiv 2111.03231](https://arxiv.org/abs/2111.03231)
- **Joint training:** An ESRGAN+segmentation model trained jointly (Zawadzka et al., IITIS) is reported to improve small-building precision over native resolution. No numbers were retrieved. — [IITIS PDF](https://www.iitis.pl/sites/default/files/pubs/cross-training_final.pdf)
- **Hallucination:** DiffFuSR (2025, diffusion SR of all S2 bands to 2.5 m) explicitly designs its RGB-prior fusion to "mitigate hallucination." A 2026 paper proposes provable hallucination assessment for 10 m→2.5 m diffusion SR. Both treat hallucination as an open problem. — [DiffFuSR arXiv 2506.11764](https://arxiv.org/html/2506.11764v2); [arXiv 2605.13146](https://arxiv.org/pdf/2605.13146)

### Inferences
- For change detection, SR runs independently on each date. Any hallucinated edge or texture differs between 2025 and 2026, so it becomes a false "new building." This is exactly the precision failure that Branch B already has with repaints (RENO).
- SR cannot recover information that is not in the S2 signal. A roof under a palm canopy stays mixed at 2.5 m.
- If more resolution is wanted, nearest or bilinear upsampling plus a multi-date median stack is the evidence-backed choice. It is deterministic and free.
- SEN2SRLite (CNN, CC0) is the only SR option that is clearly licence-clean and plausibly CPU-runnable. It is fine for visual QA of the ~1,800 label patches, but the evidence says it will not raise AUC.
- S2DR3 is unsuitable for this project: it is proprietary, has no published benchmark and its licence is unknown.

### Gaps
- No source reports SR gains specifically for 80–250 m² roofs or for tropical or palm-canopy villages. The thesis data are Austrian buildings.
- No published CPU inference timings for SEN2SRLite or LDSR-S2 were found. Timing a 128×128 RGBN tile on the Mac is a 5-minute test.
- No quantitative S2DR3 or Satlas-SR evaluation on a downstream building task was found. The DSen2 and Satlas-SR licences were not checked.

## 2. Foundation models for bi-temporal change on Sentinel (Prithvi-EO-2.0, Clay, DOFA, SatMAE, SpectralGPT, SSL4EO-S12, CROMA, Galileo, TerraMind, AlphaEarth)

### Takeaway
On PANGAEA's change-detection tasks (xView2, SpaceNet 7), a **from-scratch UNet matches or beats most foundation models** at full labels. Foundation models gain ground only with ≤10% labels, and then only some of them (Scale-MAE, DOFA, SatlasNet). The Sentinel-native models Prithvi, SpectralGPT and the SSL4EO family rank near the bottom. AlphaEarth's annual 10 m embeddings are a yearly temporal summary built for land-cover and land-use change. That explains why they did not lift a 2–3-pixel building signal. Embedding distance is therefore a weak candidate generator for small roofs.

### Cited Findings
**PANGAEA benchmark (Marsocci et al., arXiv 2412.04204 v2, 2025)**
- Change-detection mIoU (%) at 100% labels, xView2 / SpaceNet 7:

  | Model | xView2 | SpaceNet 7 |
  |---|---|---|
  | UNet (baseline) | 58.68 | 62.09 |
  | Scale-MAE | 60.72 | 62.96 |
  | DOFA | 59.64 | 61.84 |
  | SatlasNet | 52.23 | 61.88 |
  | CROMA | 53.27 | 59.28 |
  | SpectralGPT | 48.40 | 58.86 |
  | Prithvi (v1) | 49.35 | 56.54 |
  | S12-MAE | 50.44 | 57.13 |
  | S12-DINO | 50.56 | 56.47 |
  | S12-MoCo | 51.59 | 57.64 |
  | ViT (baseline) | 57.43 | 52.57 |

  — [PANGAEA](https://arxiv.org/html/2412.04204v2)
- At 10% labels (xView2 / SpaceNet 7):

  | Model | xView2 | SpaceNet 7 |
  |---|---|---|
  | UNet | 46.77 | 46.08 |
  | Scale-MAE | 56.06 | 49.68 |
  | DOFA | 55.60 | 46.10 |
  | SatlasNet | 44.07 | 49.78 |
  | S12-MoCo | 41.15 | 49.46 |
  | CROMA | 46.54 | 42.15 |
  | Prithvi | 35.08 | 36.78 |
  | SpectralGPT | 35.81 | 36.31 |

  Across all 11 PANGAEA datasets, UNet's top-2 count falls from 6 (100% labels) to 2 (10%), while CROMA's rises from 2 to 6. The paper concludes that GFMs "do not consistently outperform supervised models," but that the comparison "shifts in favor of GFMs as the amount of labeled data decreases." — [PANGAEA](https://arxiv.org/html/2412.04204v2)
- PANGAEA's change-detection setup uses frozen encoders with a Siamese UPerNet. The baseline is a Siamese UNet. — [PANGAEA](https://arxiv.org/html/2412.04204v2); [arXiv 2610.28313](https://arxiv.org/pdf/2610.28313)

**OSCD (Sentinel-2 bi-temporal urban change)**
- SSL4EO-S12 MoCo-v2 RN50 with a frozen backbone and UNet on feature differences gets F1 35.08, vs SeCo 28.33 and SEN12MS 30.62. Precision is lower than the alternatives. — [SSL4EO-S12 arXiv 2211.07044](https://arxiv.org/pdf/2211.07044)
- With fine-tuning, SatMAE ViT-B gets F1 52.76 and SeaMo 54.54. SpectralGPT claims the top OSCD F1, ahead of SatMAE. Protocols differ, so these numbers are not directly comparable. — [SeaMo arXiv 2412.19237](https://arxiv.org/pdf/2412.19237); [SpectralGPT arXiv 2311.07113](https://arxiv.org/pdf/2311.07113)

**Newer models**
- **Prithvi-EO-2.0** (IBM/NASA, arXiv 2412.02732): 300M/600M parameters, Apache-2.0, uses `terratorch`. Its authors claim the 600M model is 8% better than v1 on GEO-Bench and needs fewer labels. These are self-reported. — [arXiv 2412.02732](https://arxiv.org/abs/2412.02732); [HF model card](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-600M-TL/raw/main/README.md)
- **GEO-Bench-2** (arXiv 2511.15658, 2025) ranks TerraMind-V1-Large near the top on several capabilities. EO-specific models (TerraMind, Prithvi, Clay) lead on multispectral tasks. Prithvi-EO-2.0 is mid-pack. — [GEO-Bench-2](https://arxiv.org/html/2511.15658v2)
- **Clay v1.5**: Apache-2.0 on Hugging Face (`made-with-clay/Clay`). — [HF Clay](https://huggingface.co/made-with-clay/Clay/tree/main/v1)
- **Galileo** (Tseng et al., ICML 2025): explicitly targets small objects ("small boats … 1–2 pixels") with local and global SSL objectives. Claims state-of-the-art over specialists on 11 benchmarks. The Tiny variant has 5.3M parameters, which makes it CPU-friendly. Code: github.com/nasaharvest/galileo. — [arXiv 2502.09356](https://arxiv.org/abs/2502.09356); [PMLR](https://proceedings.mlr.press/v267/tseng25a.html); [GitHub](https://github.com/nasaharvest/galileo); [LFMC paper using Galileo-Tiny](https://arxiv.org/pdf/2506.20132)
- **General vs remote-sensing pretraining:** "none of those pretrained models bring consistent improvements upon general-purpose baselines at the ViT-B scale." — [arXiv 2510.17014](https://arxiv.org/abs/2510.17014)

**AlphaEarth Foundations (Google DeepMind, arXiv 2507.22291, 2025)**
- Produces about 10 m "embedding fields." Each embedding summarises a time window, here the calendar year, fusing S2, Landsat, S1, PALSAR-2, GEDI, ERA5, GLO-30 and more. Embeddings are 64-D, unit length, and quantised to 8 bits. Annual layers cover 2017–2024. — [arXiv 2507.22291](https://arxiv.org/html/2507.22291v2); [GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL)
- Change evaluation is land-cover and land-use change with points ≥1.28 km apart and ≤300 samples per class:
  - Supervised balanced accuracy: land cover 78.4% (linear) vs 72.0% for the next-best baseline; land use 79.3% vs 71.5%.
  - Unsupervised thresholding: land cover 71.3% vs ViT 67.0%; land use 71.4%, which *loses* to ViT at 72.9%.

  — [arXiv 2507.22291](https://arxiv.org/html/2507.22291v2)
- The catalog states that embeddings are comparable across years via dot product or angle. Community tutorials pick thresholds by eye (e.g. cosine 0.6); there is no official threshold. — [GEE catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_SATELLITE_EMBEDDING_V1_ANNUAL); [Medium tutorial](https://medium.com/@aliceheimanxyz/3-steps-to-use-alpha-earth-embeddings-for-lulc-change-detection-151483cc7bc4)

### Inferences
- **Why AlphaEarth did not help:**
  1. Its annual summary spans January–December, while we compare January–March windows. A house finished in, say, June 2025 is half-blended into the 2025 embedding.
  2. Each 10 m vector is trained for land-cover semantics, and a 100 m² roof barely moves a "village and palm mosaic" embedding.
  3. The 2026 annual layer is not in the documented 2017–2024 range, so it may not exist yet for the target year. Verify this in the catalog.
  4. The 32 patch-mean features probably already capture the same brightness and NDVI drop.
- **AlphaEarth as a recall-first generator:** usable only as a weak village- or patch-level prior, for example 1 − dot(e₂₀₂₄, e₂₀₂₃) aggregated over the patch. It cannot serve as a 2025→2026 per-roof candidate generator. A cheap test is the AUC of patch-max embedding distance on the 2022→2023 backtest labels.
- **Expected gain at ~1,800 labels:** PANGAEA suggests at most a few mIoU points over a strong from-scratch baseline, and only for the better models (Scale-MAE, DOFA, Satlas). Even that is on 0.3–1 m (xView2) or 4 m (SpaceNet 7) imagery, not 10 m S2. The 10 m-native models in PANGAEA (Prithvi, SpectralGPT, SSL4EO) are worst on change. No literature supports a specific AUC gain over a tuned L1 logistic on hand-crafted patch features. A realistic expectation is 0 to +0.03 AUC, and that figure is not literature-backed.
- **Best bets to try, cheapest first:**
  1. Galileo-Tiny or Base frozen features. It is the most small-object-oriented model, runs on CPU and is open. Use per-date embeddings for 2025 and 2026, the difference vector and |diff|, fed into the existing L1 logistic.
  2. Clay v1.5 or Prithvi-EO-2.0-300M frozen embeddings plus a linear probe (Apache-2.0).
  3. A small Siamese UNet from scratch on 64×64 chips, which PANGAEA says is as strong as GFMs. It needs pixel or point masks, though, not patch labels.
- **RENO false positives:** foundation models will not fix these by default, since a repainted roof is a genuine spectral change. A RENO-vs-NEW distinction needs either the "was it built-up in 2025?" prior (DW or GHSL) or a pre-change texture or shape cue.

### Gaps
- No Galileo, TerraMind, AnySat or DOFA numbers on OSCD or on ≤250 m² building change at S2 resolution were found.
- The TerraMind, AnySat, Galileo and SatMAE licences were not verified in this pass.
- No LoRA vs linear-probe comparison at 1–2k labels for S2 change was found.
- AlphaEarth's own limitations section (beyond character 100k of the paper) was not read, so its embedding licence name and any small-object caveats are unconfirmed.

## 3. Practical pipeline: chips from GEE without GDAL, CPU and GPU cost

### Takeaway
`ee.data.computePixels` with `fileFormat='NUMPY_NDARRAY'` returns numpy arrays directly, with no GDAL needed, and is suitable for 64×64 or 128×128 chips. Frozen-encoder inference for a few thousand chips with small models is CPU-feasible. Free Kaggle T4 time (about 30 h/week) covers any fine-tuning.

### Cited Findings
- `ee.data.computePixels(request)` takes `expression`, `fileFormat` (`NUMPY_NDARRAY` gives a structured numpy array), `bandIds` and `grid` (`dimensions`, `affineTransform`, `crsCode`). It is subject to interactive request-size and time limits. For large sets the docs recommend batch export. — [ee.data.computePixels docs](https://developers.google.com/earth-engine/apidocs/ee-data-computepixels); [Data Converters tutorial](https://developers.google.com/earth-engine/tutorials/community/data-converters)
- Kaggle: at least 30 GPU-h/week, resetting on Saturday (UTC). Sessions are reported as 9–12 h. One secondary source says the P100 was retired in Sept 2026, leaving 2×T4 (16 GB). Not confirmed with Kaggle. — [aimultiple](https://aimultiple.com/fr/free-cloud-gpu); [ND course page](https://www3.nd.edu/~dchiang/teaching/nlp/2023/kaggle.html); [NVIDIA blog](https://developer.nvidia.com/blog/how-kaggle-makes-gpus-accessible-to-5-million-data-scientists/)
- SEN2SR's full Mamba variant requires a CUDA >12 GPU. SEN2SRLite runs with the CPU fallback in the example code. — [GitHub sen2sr](https://github.com/ESAOpenSR/sen2sr)

### Inferences
- **Chip extraction** (sketch, not tested):

  ```python
  img = s2_median.select(bands).unmask(0)
  req = {'expression': img, 'fileFormat': 'NUMPY_NDARRAY', 'bandIds': bands,
         'grid': {'dimensions': {'width': 64, 'height': 64},
                  'affineTransform': {'scaleX': 10, 'shearX': 0, 'translateX': x0,
                                      'shearY': 0, 'scaleY': -10, 'translateY': y0},
                  'crsCode': 'EPSG:32643'}}
  a = ee.data.computePixels(req)
  arr = np.stack([a[b] for b in bands], 0).astype('float32') / 1e4
  ```

  EPSG:32643 is UTM 43N, which covers Kerala. Run 2 dates × ~1,800 patches ≈ 3,600 calls, threaded at 4–8 in parallel to stay within noncommercial quota. Pull 128×128 chips if the model expects 128 (SEN2SR, Clay).
- **CPU inference (unverified estimate):** a ViT-B-class model (~86M parameters) on 128×128 chips is likely well under one second per chip on an M-series CPU, so about 1 hour for 3,600 chips. Galileo-Tiny (5M) takes minutes. Measure before committing.
- **Cost:** frozen-embedding plus logistic work costs ₹0, on Mac CPU or free Kaggle. LoRA fine-tuning of Prithvi or Clay on ~2k chips fits within a free Kaggle week.

### Gaps
- Current Colab free-tier limits and AWS spot, Lambda or other paid GPU hourly prices were not verified in this pass. No costs are stated because none were sourced.
- No measured CPU latency for Galileo, Clay, Prithvi-EO-2.0 or SEN2SRLite was found.
- The exact current computePixels per-request pixel and byte limits were not extracted.
