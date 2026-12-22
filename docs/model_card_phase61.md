# Model Card — Phase 6.1 Experimental Learned PREVENT (`phase61_prevent_v1`)

> **CRITICAL SCIENTIFIC & INTEGRATION DISCLOSURE:**
> - **`within_grid_rank_v1` REMAINS the frozen Phase 6 default.** This release is **strictly opt-in / experimental**.
> - **`ignition_probability` IS ALWAYS `None`.** These models estimate **conditional burn susceptibility inside active-fire event cubes** — **NOT** unconditional ignition probability for arbitrary locations or fire-free days.
> - **Release Archive:** `releases/phase61_prevent_v1.zip` (`2,432,906 bytes`, SHA-256 `d34ed9740b7d7cdcfee48b750461e727575c9c10ec966a0166167e926217088d`).

## Packaged Models (All Trained Strictly on 2019 CONUS, Zero 2024 Access)

| Model ID | Architecture | Features | Deployable on 100 m Phase 6 Grid? | CPU Latency (64×64) | Key Strength / Caveat |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **`unet_core_sp`** *(Primary Deployable)* | 2-level U-Net (`PreventUNet`, GroupNorm, replicate pad, ~135k params) | `CORE_SPATIAL` (`48`) | **Yes** | `29.0 ms` | Strongest generalization across 2023 & 2014 (`+0.085 to +0.134` Δ AUC); `crop_corr = 0.869` |
| **`dilated_net_core_sp`** *(Low-bias CNN)* | 3-block Dilated ResNet (`PreventDilatedNet`, ~65k params) | `CORE_SPATIAL` (`48`) | **Yes** | `26.9 ms` | Strong shift invariance (`crop_corr = 0.958`, lower `cDC = −0.111`); `+0.037 to +0.069` Δ AUC |
| **`lgbm_core_sp_wf`** *(Interpretable Tabular)* | Shallow LightGBM (`depth=4, leaves=15`, wildfire-only) | `CORE_SPATIAL` (`48`) | **Yes** | `26.1 ms` | Exact TreeSHAP, best 2023 ECE (`0.0130`), ultra-low `cDC = −0.079`; `+0.038` Δ AUC on 2023 |
| **`logistic_core_sp`** *(Linear Baseline)* | L2 Logistic Regression (`C=0.05`, incident-balanced) | `CORE_SPATIAL` (`48`) | **Yes** | `21.2 ms` | Fastest load (`0.41 ms`), transparent linear weights, `cDC = −0.088` |
| **`unet_ext_sp`** *(Native 300 m Research)* | 2-level U-Net (`PreventUNet`) | `EXT_SPATIAL` (`66`) | **No** *(refuses 100 m grids explicitly)* | — | Strongest 2019 CV & 2023 WF (`0.6350`, `crop_corr = 0.951`) |

## Key Limitations & Out-of-Scope Uses

1. **Event-conditioned training population:** Trained solely on PyroStack active-fire cubes (`~13.7%` base rate). Do not interpret conditional scores as annual/daily ignition probability.
2. **Base-rate calibration shift:** Monotone Platt calibration (`a > 0`) transfers cleanly to 2023 (`16.4%` rate, `unet_core_sp` ECE `0.0258`) but under-predicts higher-prevalence 2014 (`20.1%`, ECE `0.0765`) and active-front rings (`exp<=1.2km`, ECE `0.24–0.26`).
3. **Regional transfer failure (`plains_south`):** Leave-macro-region-out testing improved **7/8** macro-regions (`+0.004 to +0.111` Δ AUC) but dropped **`−0.0616`** in `plains_south` (flat, homogeneous grass/cropland where terrain/fuel variation is weak).
4. **OOD guard:** Each prediction reports `ood_feature_fraction` (fraction of valid features outside training `[p01, p99]`) and `ood_flag` (`>= 0.15`).
5. **No operational authorization:** Research/prototype use only; not validated for real dispatch, evacuation, or suppression planning.
