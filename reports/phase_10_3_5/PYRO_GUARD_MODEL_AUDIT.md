# Pyro Gaurd Wildfire Detection Model Audit

**Audit Date:** 2026-12-23  
**Source Repository (Read-Only):** `D:\Pyro Gaurd`  
**Source Git HEAD at Audit:** `bcdca0c` (`docs(audit): add independent hackathon qualification assessment`)  
**Working Tree Status of Source Repo:** Clean (zero files modified, moved, or deleted)

---

## 1. Authoritative Production Model Identified

Of the two active-fire segmentation iterations under `D:\Pyro Gaurd\models\`:
- `models/react_stage1/` (`v1.0`, best: `exp09_b0_6band_highres_skip_800`, val IoU `0.5432`, locked test IoU `0.5522`)
- **`models/react_stage1_v1_1/` (`v1.1`, best: `v1_1_exp02_skipv2_smallobj_hn`, val IoU `0.6774`, locked test IoU `0.7361`)**

The authoritative verified production checkpoint is:
- **Path:** `D:\Pyro Gaurd\models\react_stage1_v1_1\v1_1_exp02_skipv2_smallobj_hn\best_checkpoint.pt`
- **Size:** `14,983,495` bytes (`14.29 MiB`)
- **SHA-256:** `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483`
- **Normalization Sidecar:** `norm_stats.json` (`466` bytes, SHA-256 `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659`)
- **Format:** PyTorch checkpoint dict with keys `['config', 'epoch', 'model_state', 'val_metrics']` — verified loadable safely with `torch.load(..., weights_only=True)`!
- **Authorship & Original History:** `NaveenKumarG-dev <naveen13524g@gmail.com>`, trained on `2026-12-18` (commits `4919528`, `368478c`, `98f3e3d`, `ba7610b`, `6c3d6a6`, `456c288`). Source `pyproject.toml` declares `MIT` license for `fireline-dataset`; no root `LICENSE` file exists in `D:\Pyro Gaurd`.

---

## 2. Actual Architecture (Verified from Code & Checkpoint)

- **Class:** `SegFormerWildfire` (`src/fireline_react_stage1/models.py`)
- **Backbone:** `nvidia/mit-b0` (`SegformerForSemanticSegmentation`, 4 MiT encoder stages, `depths=[2,2,2,2]`, `hidden_sizes=[32,64,160,256]`, `decoder_hidden_size=256`, `num_labels=1`)
- **Stem Adaptation:** First patch-embedding Conv2d adapted from 3 RGB channels to **6 multispectral channels** (RGB initialized from pretrained weights × `3/6`, NIR/SWIR1/SWIR2 initialized from channel-mean × `3/6`).
- **Full-Resolution Residual Skip Head (`highres_skip_v2=True`):**
  - 9 input channels formed on-the-fly: 6 normalized bands + `B12 - B11` + `B12 - B8A` + `(B12 - avg_pool_5x5(B12))`.
  - Parallel `1×1` pointwise branch (zero blurring for 1-px fires) + `3×3` contextual branch, fused via `1×1 → BN → GELU → 1×1` residual head.
- **Measured Parameter Count:** **`3,721,782`** parameters summed directly from `checkpoint["model_state"]`.

### Audit Discrepancies Found in Source Documentation
1. `MODEL_CARD_V1_1.md` states `3,724,146` parameters; actual measured checkpoint tensor count is **`3,721,782`**.
2. `MODEL_CARD_V1_1.md` reports `val_pr_auc = 0.8512`; `best_v1_1_model_info.json` and `checkpoint["val_metrics"]` report **`0.8518`**.
3. `reports/react_stage1_v1_1/RELEASE_CHECKSUMS.json` hashed v1.0 (`exp09`) and PREVENT artifacts (`18/18`) — it did **not** include a SHA-256 entry for v1.1 (`exp02`). Phase 10.3.5 pins v1.1's exact SHA-256 in `fireline/detection/manifests/pyro_guard_react_stage1_v1_1.json`.
4. **Transformers module layout shift:** Source `.venv` ran `torch 2.14.1+cu126` / **`transformers 5.27.1`** (`model.segformer.stages.*`, `q_proj/k_proj/v_proj/o_proj`, `mlp.fc1/fc2`, `decode_head.linear_projections.*`), whereas FIRELINE's system `py -3.11` runs `torch 2.5.1+cu121` / **`transformers 5.5.4`** (`model.segformer.encoder.*`, `attention.self.query/key/value/sr`, `mlp.dense1/dense2`, `decode_head.linear_c.*`). Resolved deterministically via bijective `208/208`-key remapping (`remap_segformer_state_dict_keys`).
5. **Silent `rio_transform` / `Affine @` bug in source `inference.py`:** `tr @ (col, row)` is not supported by `rasterio.transform.Affine` (it requires `*`), and Windows GDAL PROJ conflicts fail `rio_transform`; both were swallowed silently in `except Exception: pass`, returning `None` centroids/bboxes. Fixed in `fireline/detection/predictor.py` using `tr * (col, row)` and `pyproj.Transformer.from_crs(..., "EPSG:4326", always_xy=True)`.

---

## 3. Input, Spectral & Output Semantics

| Property | Verified Value |
|---|---|
| **Dataset** | `sentinel2_manual_annotated_croped_and_scene` (26 global scenes, Aug 2020, 12,584 raw / 11,962 eligible 256×256 patches) |
| **Training split** | `train_v1_1_hardneg_1099.csv` (16 scenes: 221 fire-positive + 350 mined hard-negatives + 528 diverse backgrounds) |
| **Evaluation splits** | `val` (5 scenes, 2,305 patches) & `test_locked` (5 scenes, 2,330 patches); 0 scene/event/MD5 overlap |
| **Supported bands (order)** | **`[B02, B03, B04, B8A, B11, B12]`** (Blue, Green, Red, Narrow NIR, SWIR-1, SWIR-2) |
| **Native resolution** | `20.0 m × 20.0 m` (`400 m² = 0.04 ha / pixel`) |
| **Patch dimensions** | `256 × 256` (`5.12 × 5.12 km`); tiled full scenes use `stride=192` + 2D Hann blend (`min 1e-3`) |
| **Radiometric scaling** | Integer Sentinel-2 DN (`reflectance × 10000`), `clip_max = 25000.0`, `nodata = 0` |
| **Normalization (train-only)** | `mean = [1946.4393, 2580.164, 2907.2467, 3138.1897, 2555.5367, 1748.8855]`, `std = [1554.7855, 1466.4718, 1520.0852, 1558.6197, 1348.3926, 1167.2596]` |
| **Postprocessing** | Temperature `T = 1.0047` (val NLL fit), operating threshold **`0.60`**, low-conf watchlist `[0.30, 0.60)`, 8-connected components |
| **Predicted classes** | **Active fire only** (`0 = background`, `1 = active fire`). Burn scars, smoke, and clouds are background (`0`). |
| **Product regime** | Mixed L1C TOA-like (`Ch1_min >= 100`) and L2A BOA-like (`Ch1_min ~ 0–50`) with **no embedded atmospheric tags** |

---

## 4. Source Radiometric & Generalization Limitations

- **L1C vs L2A performance gap** (from `INDEPENDENT_VALIDATION_REPORT.md`):
  - Val: `L1C-like IoU = 0.7136` vs `L2A-like IoU = 0.5092`
  - Test: `L1C-like IoU = 0.8129` vs `L2A-like IoU = 0.2605` (`precision = 0.2900`, `recall = 0.7190`)
- **Non-Indian training/eval splits:** All 26 parent scenes are August 2020 global tiles (Americas/Europe/Africa/Asia/Siberia/Australia); zero manual Indian pixel-level ground truth exists in the repo.
- **No PyroStack 2024 holdout exposure:** Model was developed completely independently of PyroStack; zero 2024 holdout data touched.
- **Hackathon provenance compliance:** Reusing a model previously trained by the project author (`2026-12-18`) is transparently disclosed with full commit hashes, training date, and unchanged weights.
