# Phase 10.2.2 — Historical Spin-Up Convergence Validation

**Objective:** Test the proposed `120`-day spin-up against shorter (`15–90 d`) and longer (`180–365 d`) runs on **real Mudumalai ERA5 reanalysis weather** (`11.58°N, 76.57°E`, snapped to `(11.6344°N, 76.5684°E, 910 m)`, 12:00 LST = `07:00 UTC`, `init = 85 / 6 / 15`).

---

## 1. Dry-Season Peak (`2026-03-15`, Single ERA5 Cell)

| Spin-Up (Days) | Start Date | FFMC | DMC | DC | ISI | BUI | FWI | EFFIS Class | ΔFWI vs 365 d | ΔDC vs 365 d | ΔBUI vs 365 d |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| **`15 d`** | `2026-02-28` | `95.747` | `68.47` | `121.64` | `17.198` | `68.20` | `37.472` | High | `−16.617` | `−742.08` | `−113.64` |
| **`30 d`** | `2026-02-13` | `95.747` | `88.26` | `210.86` | `17.198` | `88.22` | `42.363` | Very High | `−11.726` | `−652.85` | `−93.62` |
| **`60 d`** | `2026-01-14` | `95.747` | `116.14` | `383.34` | `17.198` | `132.17` | `50.048` | Extreme | `−4.041` | `−480.38` | `−49.67` |
| **`90 d`** | `2025-12-15` | `95.747` | `122.10` | `549.11` | `17.198` | `156.95` | `52.535` | Extreme | `−1.554` | `−314.60` | `−24.89` |
| **`120 d`** *(default)* | `2025-11-15` | `95.747` | `123.26` | `686.81` | `17.198` | `170.17` | **`53.456`** | **Extreme** | **`−0.633` (`−1.2%`)** | **`−176.90` (`−20.5%`)** | `−11.67` |
| **`180 d`** | `2025-09-16` | `95.747` | `123.39` | `836.48` | `17.198` | `180.30` | `54.014` | Extreme | `−0.075` | `−27.23` | `−1.55` |
| **`240 d`** | `2025-07-18` | `95.747` | `123.39` | `863.71` | `17.198` | `181.84` | **`54.089`** | **Extreme** | **`0.000`** | **`0.00`** | **`0.00`** |
| **`365 d`** | `2025-03-15` | `95.747` | `123.39` | `863.71` | `17.198` | `181.84` | **`54.089`** | **Extreme** | `0.000` | `0.00` | `0.00` |

---

## 2. Wet Rain-Shadow Break (`2026-07-15`, Single ERA5 Cell)

| Spin-Up (Days) | FWI | DMC | DC | ΔFWI vs 365 d | ΔDC vs 365 d |
|---:|---:|---:|---:|---:|---:|
| `15 d` | `12.778` | — | `63.11` | `−2.723` | `−286.42` |
| `30 d` | `13.866` | — | `100.13` | `−1.635` | `−249.40` |
| `60 d` | `14.258` | — | `124.46` | `−1.243` | `−225.07` |
| `90 d` | `14.887` | — | `190.43` | `−0.614` | `−159.10` |
| **`120 d`** | **`15.203`** | — | **`250.91`** | **`−0.298`** | **`−98.62`** |
| `180 d` | `15.417` | — | `315.56` | `−0.084` | `−33.97` |
| `365 d` | `15.501` | — | `349.53` | `0.000` | `0.00` |

---

## 3. Key Scientific Conclusions (Why 120 Days Is NOT Universally Sufficient)

1. **`FFMC` & `ISI`** converge completely within **`≤ 15 days`** (`95.747` / `17.198` identical from `15 d` to `365 d`).
2. **`DMC`** converges to within `0.13` (`0.1%`) by **`120 days`** (`123.26` vs `123.39`).
3. **`FWI`** converges to within **`−0.633` (`−1.2%`)** on dry peak `2026-03-15` and **`−0.298` (`−1.9%`)** on `2026-07-15` at `120 days` — preserving the exact EFFIS severity class (`Extreme` and `Moderate`, respectively).
4. **`DC` (`~52 d` lag) is NOT converged at `120 days`!** During dry-season Mudumalai, `DC` retains a **`−176.9` (`−20.5%`)** deficit relative to `240–365 d` (`686.8` vs `863.7`), which even flips the standalone DC EFFIS class boundary (`600–749.4` Extreme vs `≥ 749.4` Very Extreme!).
5. Full convergence (`Δ = 0.00` on ALL six components) occurs by **`240 days`** (`2025-07-18`, post-monsoon saturated soil memory).
6. **Product decision:** Keep `spinup_days = 120` as the fast operational default (configurable up to `365 d` via `RegionAnalyzeRequest.spinup_days`) **and explicitly surface this DC convergence limitation in `spinup_metadata.note` and `KNOWN_LIMITATIONS.md`**.

*Note on the `53.456` vs `58.634` difference on `2026-03-15`:* The spin-up table probed `(11.58, 76.57)` (snapped to the lower northern ERA5 cell `910 m`), whereas the multi-point pipeline run selected center-nearest cell `(11.5641, 76.5804, 1083 m)` (`ΔFWI = 5.18` between the two adjacent native ERA5 cells).

**Verdict: `CONDITIONAL GO`** — `120 d` is accurate for `FFMC`, `DMC`, `ISI`, and `FWI` (`≤ 1.9%` error vs `365 d`), but deep `DC` drought assessments require `180–240 d` (supported via API parameter).
