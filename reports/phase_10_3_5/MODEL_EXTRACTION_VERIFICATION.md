# Model Extraction Equivalence Verification

**Date:** 2026-12-23  
**Original Runtime:** `D:\Pyro Gaurd\.venv` (`torch 2.14.1+cu126`, `transformers 5.27.1`) running `src/fireline_react_stage1/inference.py`  
**Extracted Runtime:** System `py -3.11` (`torch 2.5.1+cu121`, `transformers 5.5.4`) running `fireline.detection.ActiveFireDetector` (`CPU`, `weights_only=True`)

---

## 1. Artifact Integrity

| File | Size (bytes) | Source SHA-256 | Extracted SHA-256 | Match |
|---|---:|---|---|---|
| `best_checkpoint.pt` | `14,983,495` | `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` | `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483` | **EXACT** |
| `norm_stats.json` | `466` | `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659` | `a7092fa4971483cfab331b2caeb62ce6a31cd3c85b2acc5b1764bd488986d659` | **EXACT** |

Bijective `transformers` key remapping verified: **`208 / 208` keys matched, `0` missing, `0` unexpected, `0` shape mismatches**. Zero weight values modified.

---

## 2. Numerical Equivalence Results (Identical Real Sentinel-2 Inputs)

| Case | File | Shape | GT Fire px | Preprocess Max \|Δ\| | Valid Mask Exact | Prob Max \|Δ\| | Prob Mean \|Δ\| | Fire Mask Exact | Orig / Ext Fire px | Orig / Ext Regions | Extracted CPU Time | Status |
|---|---|---|---:|---:|---|---:|---:|---|---|---|---|---|
| `neg_clean` (all-NoData border) | `T36LWL_20200821T073621_20m_stack_p00001.tif` | `(6, 256, 256)` | 0 | `0.0` | `true` | `0.0` | `0.0` | **`true`** | `0 / 0` | `0 / 0` | `0.4 ms` | `insufficient_usable_imagery` |
| `fire_small` | `T36LWL_20200821T073621_20m_stack_p00062.tif` | `(6, 256, 256)` | 2 | `0.0` | `true` | `1.36e-12` | `4.29e-16` | **`true`** | `0 / 0` | `0 / 0` | `130.8 ms` | `no_fire_detected` |
| `fire_large` | `T36LWL_20200821T073621_20m_stack_p00143.tif` | `(6, 256, 256)` | 41 | `0.0` | `true` | `1.19e-07` | `4.04e-11` | **`true`** | `46 / 46` | `3 / 3` | `71.5 ms` | `fire_detected` |
| `india_tiled_12km` (tiled) | `EVT_IND_2021_22b3878183_during_12km.tif` | `(6, 600, 600)` | — | `0.0` | `true` | `4.17e-07` | `6.81e-11` | **`true`** | `433 / 433` | `16 / 16` | `389.2 ms` | `fire_detected` |

**Interpretation:** Maximum probability delta across single-patch and overlapping Hann-blended tiled inference is `≤ 4.17e-7` (standard `float32` cross-PyTorch/transformers rounding noise). Preprocessing tensors, valid masks, binary fire masks, pixel counts, and connected-component region counts are **100% identical** across all 4 test cases.

> **Disclosure:** Inference equivalence confirms faithful model extraction only — it is **not** new out-of-sample validation accuracy. Note also that `fire_small` (`2` GT pixels) was missed identically by both pipelines, reflecting the documented 1–2 px small-fire recall limit.
