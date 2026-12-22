# Synthetic Multi-Regime Dataset Card & Mathematics

## 1. Nine Independent Continuous-Time Hazard Regimes (`scripts/p91_regime_benchmark.py`)
Generated with **zero BLACKOUT data** and **zero PyroStack `2024`/`D20` exposure** on `64×64`, `100 m`, `10 min` grids with natural rock obstacles (`~5%`), variable fuel & moisture, and independent synthetic sensor corruptions (`SRC_ALPHA/BETA/GAMMA`).

- **5 Development Regimes** (used solely to pick `weight_temp` and `mix_floor`): `slow_backing` (`1.2 m/min`), `moderate_brush` (`4.5 m/min`), `rapid_wind_driven` (`10.5 m/min`), `terrain_upslope` (`4.0 m/min`, `420 m` ridge), `moist_variable_fuel` (`3.2 m/min`, `fuel_var=0.45`).
- **4 Held-Out Regime-Disjoint Validation Regimes** (never used to select hyperparameters): `held_very_rapid_grass` (`14.0 m/min`), `held_abrupt_regime_shift` (`2.0 → 12.0 m/min` @ step `16`), `held_disconnected_fronts` (`6.5 m/min`, 3 ignitions), `held_wind_shift_180` (`7.5 m/min`, `80° → 260°` @ step `15`).

## 2. Literature Scale Provenance
Broad surface wildfire spread velocity ladder (`R1=1.0, R2=2.5, R3=5.0, R4=9.0, R5=15.0 m/min`) spans standard low-intensity litter/timber through wind-driven grass/shrub surface regimes documented in **Rothermel (1972)** (USDA FS INT-115) and **Scott & Burgan (2005)** (USDA FS RMRS-GTR-153). These synthetic regimes are engineering stress scenarios, not calibrated field statistics.
