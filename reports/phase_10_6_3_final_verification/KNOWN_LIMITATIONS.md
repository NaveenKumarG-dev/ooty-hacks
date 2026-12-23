# FIRELINE — Known Limitations (Phase 10.6.3)

1. **Research prototype:** FIRELINE is a research simulation and decision-support prototype, not a validated operational firefighting command system.
2. **In-memory handover & run stores:** `ho-*` and `sho-*` handovers and CONTAIN run histories are kept in backend memory and expire on server restart (recoverable in seconds by re-running).
3. **Weather forcing & resolution:** PREVENT uses coarse `~9–25 km` weather grid cells over the display grid; `ignition_prob` is intentionally `null` (not calibrated). Core CONTAIN uses constant `t0` weather persistence.
4. **Active-fire lower-bound proxy:** Satellite SegFormerWildfire `20 m` detections represent active fire pixels, not full cumulative burned area; `100 m` REACT seeds use conservative any-hit aggregation (`34 px / 1.36 ha → 7 cells / 0.07 km²`).
5. **Offline dependencies:** Cached source imagery, weather, fuels, and model checkpoints are local to the demonstration laptop (gitignored). Live fetching of uncached regions and external Esri/OSM map tiles requires internet (`Grid` fallback works offline).
6. **Laptop viewport:** On `1366×768` laptops, modest vertical scrolling is required on CONTAIN's timeline bottom edge and BLACKOUT's lower tables so maps and typography remain legible. Mobile/tablet optimization is out of scope.
7. **BLACKOUT separation:** `CAL01` metrics (`ROC-AUC 0.9199`) are historical calibration benchmarks, not live run scores or universal wildfire accuracy; `BLIND01` and `BLIND02` labels remain hidden.
8. **CRLF/LF manifest hashes:** 68 text files in historical manifests match after LF/CRLF line-ending normalization due to Windows checkout settings; all binary artifacts match byte-for-byte.
