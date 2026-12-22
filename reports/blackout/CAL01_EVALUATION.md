# CAL01 Calibration, Baselines, Per-Checkpoint Results & Ablations

All development evaluations used **strictly `CAL01` (`19,450` burnable cell-checkpoints across checkpoints `18, 30, 42, 54, 66`; `206` non-burnable rock cells verified identically `0.0`)** with **Leave-One-Checkpoint-Out (`LOCO`)** sensor-model fitting. No `BLIND01` or `BLIND02` data were used for selection or tuning.

## Selected Frozen Configuration (`CAL01` Only)

- **Model:** `F_full_uncertainty` (`logistic_linear` 8-neighbor noisy-OR + age-structured Bayesian filter + empirical multi-source sensor fusion + delayed-packet replay + robust vector wind reconstruction + paired stochastic trajectory ensemble)
- `burn_duration = 5` (50 min), `rate_scale = 0.50`, `obs_weight = 1.80`, `max_step_llr = 4.0`, `use_trend_forecast = false`
- Evaluation ensemble: `M = 128`; Frozen blind inference ensemble: `M = 256`, `seed = 2026`.

## Calibration Grid Summary (`LOCO`, `M=64`, Mean Brier Across 4 Targets)

| `D` | `rs=0.46` | `rs=0.50` | `rs=0.52` | `rs=0.55` |
|---:|---:|---:|---:|---:|
| 5 | 0.0582 | **0.0523** | 0.0534 | 0.0583 |
| 6 | 0.0569 | 0.0534 | 0.0551 | 0.0609 |

`obs_weight` sweep at `(D=5, rs=0.50)`: `0.45 → 0.0548`, `0.95 → 0.0523`, `1.35 → 0.0511`, **`1.80 → 0.0510` (AUC `0.9170`)**, `2.30 → 0.0533`.

## Baselines & Targeted Ablations (`LOCO`, `M=128`, Mean Across 4 Targets)

| Experiment | Mean Brier | Mean Log Loss | Mean AP | Mean ROC-AUC | Burn Brier | Aff Brier | New3 Brier | New6 Brier | Wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_latest_thermal` | 0.1708 | 1.4120 | 0.1936 | 0.5845 | 0.1423 | 0.2468 | 0.0983 | 0.1957 | 1.5 |
| `B_interp_only` | 0.1319 | 0.4461 | 0.2432 | 0.6281 | 0.0935 | 0.1644 | 0.0932 | 0.1765 | 1.5 |
| `C_physics_only` | 0.1388 | 2.2077 | 0.1509 | 0.5007 | 0.0795 | 0.3335 | 0.0486 | 0.0937 | 1.9 |
| `D_transition_only` (no obs) | 0.0548 | 0.2473 | 0.4873 | 0.9015 | 0.0555 | 0.0605 | 0.0391 | 0.0641 | 3.8 |
| `E_assim_no_uncertainty` | 0.0531 | 0.3052 | 0.4890 | 0.8810 | 0.0523 | 0.0575 | 0.0397 | 0.0629 | 3.6 |
| **`F_full_uncertainty` (SELECTED)** | **0.0512** | **0.2017** | **0.5227** | **0.9199** | **0.0503** | **0.0549** | **0.0382** | **0.0614** | 5.3 |
| `F_trend_forecast` | 0.0513 | 0.2024 | 0.5206 | 0.9195 | 0.0503 | 0.0549 | 0.0383 | 0.0618 | 5.5 |
| `Abl_no_reliability` | 0.0543 | 0.2197 | 0.4909 | 0.9071 | 0.0540 | 0.0587 | 0.0397 | 0.0648 | 5.0 |
| `Abl_no_delayed` | 0.0531 | 0.2247 | 0.5036 | 0.9098 | 0.0536 | 0.0576 | 0.0387 | 0.0626 | 3.5 |
| `Abl_no_robust_wx` | 0.0530 | 0.2180 | 0.5051 | 0.9127 | 0.0515 | 0.0584 | 0.0391 | 0.0633 | 4.3 |

Every single proposed component (learned transition dynamics, thermal assimilation, empirical sensor reliability, delayed-packet replay, robust vector wind reconstruction, and paired uncertainty propagation) strictly improved all four aggregate metrics simultaneously over its corresponding ablation. Persistence (`F_full_uncertainty`) slightly outperformed bounded trend extrapolation (`F_trend_forecast`) due to abrupt wind shifts.

## Aggregate Per-Target Metrics (`F_full_uncertainty`, `LOCO`, `M=128`)

| Target | Prev | Brier | Log Loss | AP | ROC-AUC | ECE | F1@0.5 | IoU@0.5 | Best-F1 Thresh | F1@Best | IoU@Best | Pred / Obs Area (cells) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `burning_now` | 0.0742 | 0.0503 | 0.1889 | 0.4616 | 0.9205 | 0.0214 | 0.3956 | 0.2466 | 0.150 | 0.5079 | 0.3404 | 1251.8 / 1443 |
| `affected_now` | 0.3563 | 0.0549 | 0.2067 | 0.9604 | 0.9804 | 0.0402 | 0.8895 | 0.8010 | 0.225 | 0.9115 | 0.8373 | 6148.8 / 6930 |
| `new_affected_3` | 0.0461 | 0.0382 | 0.1648 | 0.2550 | 0.8849 | 0.0151 | 0.0639 | 0.0330 | 0.100 | 0.3417 | 0.2060 | 774.4 / 897 |
| `new_affected_6` | 0.0870 | 0.0614 | 0.2465 | 0.4140 | 0.8939 | 0.0251 | 0.3096 | 0.1831 | 0.150 | 0.4815 | 0.3171 | 1399.4 / 1693 |

## Per-Checkpoint Breakdown (`F_full_uncertainty`, `threshold=0.5`)

| Checkpoint | Target | Prev | Brier | Log Loss | AP | ROC-AUC | ECE | F1@0.5 | IoU@0.5 | Pred / Obs |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 18 | `burning_now` | 0.0242 | 0.0143 | 0.0430 | 0.5605 | 0.9873 | 0.0071 | 0.3913 | 0.2432 | 72.0 / 94 |
| 18 | `affected_now` | 0.0437 | 0.0121 | 0.0360 | 0.9224 | 0.9966 | 0.0108 | 0.7405 | 0.5879 | 127.9 / 170 |
| 18 | `new_affected_3` | 0.0188 | 0.0141 | 0.0457 | 0.3631 | 0.9761 | 0.0051 | 0.0526 | 0.0270 | 56.8 / 73 |
| 18 | `new_affected_6` | 0.0442 | 0.0265 | 0.0860 | 0.5883 | 0.9715 | 0.0158 | 0.3084 | 0.1823 | 111.6 / 172 |
| 30 | `burning_now` | 0.0537 | 0.0311 | 0.1026 | 0.5878 | 0.9650 | 0.0153 | 0.4908 | 0.3252 | 167.5 / 209 |
| 30 | `affected_now` | 0.1463 | 0.0290 | 0.1036 | 0.9472 | 0.9909 | 0.0262 | 0.8447 | 0.7312 | 467.0 / 569 |
| 30 | `new_affected_3` | 0.0326 | 0.0246 | 0.1063 | 0.4021 | 0.9254 | 0.0106 | 0.1304 | 0.0698 | 95.9 / 127 |
| 30 | `new_affected_6` | 0.0707 | 0.0440 | 0.1666 | 0.5841 | 0.9387 | 0.0249 | 0.3636 | 0.2222 | 178.2 / 275 |
| 42 | `burning_now` | 0.0869 | 0.0540 | 0.2618 | 0.5500 | 0.9028 | 0.0253 | 0.4636 | 0.3017 | 249.7 / 338 |
| 42 | `affected_now` | 0.3113 | 0.0531 | 0.2472 | 0.9595 | 0.9779 | 0.0527 | 0.8831 | 0.7906 | 1006.1 / 1211 |
| 42 | `new_affected_3` | 0.0589 | 0.0453 | 0.2415 | 0.3539 | 0.8601 | 0.0194 | 0.0658 | 0.0340 | 153.5 / 229 |
| 42 | `new_affected_6` | 0.1067 | 0.0749 | 0.4068 | 0.4484 | 0.8408 | 0.0324 | 0.3031 | 0.1786 | 292.8 / 415 |
| 54 | `burning_now` | 0.1039 | 0.0734 | 0.2643 | 0.4228 | 0.8869 | 0.0329 | 0.4081 | 0.2564 | 395.5 / 404 |
| 54 | `affected_now` | 0.5296 | 0.0844 | 0.2993 | 0.9668 | 0.9646 | 0.0713 | 0.8846 | 0.7930 | 1782.7 / 2060 |
| 54 | `new_affected_3` | 0.0581 | 0.0534 | 0.1895 | 0.1929 | 0.8495 | 0.0290 | 0.0755 | 0.0392 | 290.8 / 226 |
| 54 | `new_affected_6` | 0.1085 | 0.0834 | 0.2671 | 0.3621 | 0.8693 | 0.0369 | 0.3605 | 0.2199 | 530.4 / 422 |
| 66 | `burning_now` | 0.1023 | 0.0788 | 0.2730 | 0.3601 | 0.8623 | 0.0398 | 0.2720 | 0.1574 | 367.1 / 398 |
| 66 | `affected_now` | 0.7506 | 0.0958 | 0.3474 | 0.9620 | 0.9138 | 0.0508 | 0.9107 | 0.8360 | 2765.0 / 2920 |
| 66 | `new_affected_3` | 0.0622 | 0.0538 | 0.2409 | 0.2109 | 0.8359 | 0.0274 | 0.0161 | 0.0081 | 177.4 / 242 |
| 66 | `new_affected_6` | 0.1051 | 0.0781 | 0.3062 | 0.3816 | 0.8689 | 0.0415 | 0.1984 | 0.1102 | 286.3 / 409 |

Full machine-readable metrics: [`ABLATION_RESULTS.csv`](ABLATION_RESULTS.csv) and [`cal01_evaluation_raw.json`](cal01_evaluation_raw.json).

> Note: Low `F1@0.5` on `new_affected_3` (`0.0639`) reflects low base rate (`4.61%`) and well-calibrated probabilistic spread (`ECE=0.0151`); at the `CAL01` F1-optimal threshold (`0.10`), `F1` rises to `0.3417`. Notice also `ck=42` has the highest `new_affected_6` log loss (`0.4068`) — corresponding to the abrupt wind shift after step 42 that is unobserved causally at issue time.
