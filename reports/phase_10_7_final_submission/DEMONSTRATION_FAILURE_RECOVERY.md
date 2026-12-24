# FIRELINE — Demonstration Failure & Recovery Playbook

Keep this guide open or printed beside the demo laptop. **Never modify application code during a demo** to force a view to appear successful.

---

## 1. Quick Recovery Matrix

| Symptom | Likely Cause | Immediate Recovery Action (<30 s) | Fallback Evidence |
|---|---|---|---|
| Sidebar shows **`API disconnected`** | Backend stopped or crashed | In Terminal 1 run `py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000`, wait for `Uvicorn running`, refresh Chrome (`F5`). | Show curated screenshots (`screenshots/`). |
| **`Errno 10048` / port `8000` already in use** | Stale Python process holding port | Find PID: `Get-NetTCPConnection -LocalPort 8000 \| Select OwningProcess`, stop it: `Stop-Process -Id <PID> -Force`, restart Terminal 1. | Restart frontend on `5173` if needed. |
| **Blank map background / missing satellite tiles** | Venue Wi-Fi offline or Esri/OSM blocked | Click the **`Grid`** basemap button on **PREVENT**, **REACT**, or **CONTAIN** (100% offline, zero tile requests). | Mention `OFFLINE_REHEARSAL_OK` (`114` blocked external requests). |
| **Handover expired (`HTTP 422`) when opening CONTAIN** | Backend restarted (in-memory `ho-*` / `sho-*` store cleared) | Return to **REACT (`#forecast`)**, re-run detection/forecast (`~1–2 s`), select **`T0`**, click **`Open in CONTAIN`**. | `screenshots/20_contain_after_overview_1920x1080.png`. |
| **New uncached Sentinel-2 scene or Open-Meteo region fails** | No internet / STAC timeout | Switch immediately back to the cached default **Kelly Fire (`2023-08-15`)** or **Mudumalai** BBOX (`Cached raw source · Live inference`). | Do not retry external network in front of judges. |
| **`insufficient_usable_imagery` shown in REACT** | Selected a cloudy date (e.g., `2023-08-18`) | Turn it into a strength! *"That's our SCL cloud gate refusing to hallucinate fire."* Then switch back to **`2023-08-15`**. | `screenshots/34_react_sat_cloud_rejected_20230818_1440x900.png`. |
| **Browser UI frozen or stale React state** | Cached state / accidental zoom | Press `Ctrl+Shift+R` hard reload (or reset browser zoom `Ctrl+0`). Ensure viewport is `1920×1080` or `1440×900` (`F11`). | — |
| **Total laptop failure / power loss** | Hardware issue | Switch to backup slide deck (`PRESENTATION_CONTENT.md`) containing real verified Phase 10.6.2 screenshots. | Clearly label slides/screenshots as *recorded verified evidence, NOT live inference*. |

---

## 2. Backup Recorded Walkthrough (Verified Screenshot Sequence)

If live execution cannot run, step through `reports/phase_10_7_final_submission/screenshots/` in numeric order (explicitly informing judges these are **verified recorded captures from Phase 10.6.2**, not live inference):

1. `01_overview_default_1920x1080.png` — Operations Overview
2. `04_prevent_after_1920x1080.png` — PREVENT Mudumalai FWI (`ignition_prob = null`)
3. `13_react_sat_after_detect_1920x1080.png` — Kelly Fire detection (`34 px · 1.36 ha`)
4. `15_react_sat_rgb_close_1920x1080.png` — Authentic side-by-side RGB + zero-dilation mask
5. `34_react_sat_cloud_rejected_20230818_1440x900.png` — `2023-08-18` SCL cloud rejection
6. `16_react_sat_env_compat_1920x1080.png` — `validated_conus_fbfm40` compatibility check
7. `17_react_sat_forecast_48h_1920x1080.png` — `+48h` hybrid forecast (`4.62 km²`)
8. `20_contain_after_overview_1920x1080.png` — CONTAIN side-by-side (`0.30 vs 0.17 km²`)
9. `21_contain_diff_1920x1080.png` — CONTAIN diff overlay (`+0.13 km²`, `56.5%`)
10. `22_contain_agents_1920x1080.png` — 5-type fleet telemetry & lifecycle
11. `23_contain_effect_1920x1080.png` — Effectiveness charts & strict warning
12. `27_blackout_cal01_1920x1080.png` — BLACKOUT `CAL01 ck42` (`16` wind arrows)
13. `29_blackout_tactical_1920x1080.png` — Tactical `U1–U6` routes (`60 min`)
14. `30_blackout_unobserved_1920x1080.png` — Unobserved / stale mask
15. `31_blackout_blind01_1920x1080.png` — `BLIND01` honest hidden-label state
16. `33_contain_offline_notice_1440x900.png` — Offline `Grid` fallback verification

---

## 3. Accidental Data-Tampering Guardrails
- **Never** run scripts that overwrite `outputs/blackout/blackout_submission.csv`.
- **Never** delete `artifacts/react_satellite_cache/` before the demo.
- **Never** open or access `datasets/PyroStack/fires_2024/`.
