# Detection Model Card — FIRELINE Active-Fire SegFormer-B0 v1.1

- **Manifest ID:** `pyro_guard_react_stage1_v1_1`
- **Model Name:** `SegFormerWildfire` (`nvidia/mit-b0` + 6-band stem + `highres_skip_v2`)
- **Experiment:** `v1_1_exp02_skipv2_smallobj_hn` (epoch 16, loss `small_obj_bce_dice`, `pos_weight=20.0`)
- **Parameters:** `3,721,782` (measured from checkpoint tensors)
- **Original Author / Date:** `NaveenKumarG-dev` / `2026-12-18` (extracted unmodified from `D:\Pyro Gaurd`)
- **Artifact Storage (Gitignored):** `artifacts/models/detection/pyro_guard_react_stage1_v1_1/best_checkpoint.pt` (`14,983,495` bytes)
- **SHA-256:** `4c295bae16a3e97dcb6794572ee6faf5ca6daf52f804ed7de9cfdc73d8ee7483`
- **Loading Security:** SHA-256 verified before `torch.load(..., weights_only=True)`; offline `SegformerConfig` embedded in manifest.

## Intended Use & Semantics

- **Task:** Binary optical/SWIR **active-fire** segmentation on 6-band 20 m Sentinel-2 stacks (`[B02, B03, B04, B8A, B11, B12]`).
- **NOT intended for:** Detecting cool burned scars, cumulative affected area, smoke plumes, cloud obstruction, or continuous real-time fire alerting (Sentinel-2 revisit is ~5 days).
- **Output statuses:** `fire_detected`, `no_fire_detected` (**NOT proof that no wildfire exists**), `insufficient_usable_imagery`, `detection_failed`.
- **Operating point:** Temperature `T = 1.0047`, confirmed active fire `p >= 0.60`, watchlist `[0.30, 0.60)`. Probabilities are **not** globally field-calibrated confidence scores (background negatives dominate ECE; `MCE = 0.675`).

## Source-Reported Evaluation (Unchanged — No New Validation Claimed)

| Split | Fire IoU | Fire F1 | Precision | Recall | PR-AUC | Obj. Recall | FP px / 100 km² | Macro Scene IoU |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Validation (5 scenes, 2,305 patches) | 0.6774 | 0.8077 | 0.8647 | 0.7577 | 0.8518* | 0.5591 | 0.40 | 0.5645 ± 0.3147 |
| Locked Test Ref (5 scenes, 2,330 patches) | 0.7361 | 0.8480 | 0.8129 | 0.8862 | 0.9009 | 0.6160 | 1.41 | 0.5218 ± 0.3630 |

*\*`best_v1_1_model_info.json` / checkpoint record `0.8518`; `MODEL_CARD_V1_1.md` printed `0.8512`.*

## Key Limitations

1. Mixed L1C/L2A training without atmospheric-correction tags; L2A-like scenes show higher bright-surface false-positive sensitivity (`test L2A-like IoU = 0.2605`, `precision = 0.2900`).
2. Trained solely on August 2020 global scenes — seasonal and regional (including Indian) generalization lacks manual pixel-level ground-truth validation.
3. Single-pixel (`20×20 m = 400 m²`) active-fire recall on validation is `18.6%`.
4. Band ordering (`[B02, B03, B04, B8A, B11, B12]`) must be strictly enforced by the ingestion pipeline; RGB basemaps are never valid inputs.
