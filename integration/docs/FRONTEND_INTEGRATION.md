# FIRELINE Frontend Integration Guide (`v1.0.0`)

## 1. Load Mock JSON

Read directly from `mocks/scenarios/<scenario_id>/`:
- `environment.json` — terrain, fuel, masks, roads, water, weather
- `prevent.json` — relative susceptibility (`ignition_probability: null`)
- `react.json` — `12, 24, 36, 48 h` probabilities, masks, entropy, physics arrivals
- `simulation.json` — session state and latest `64×64` fire snapshot
- `history.json` — step-by-step timeline and sparse cell deltas
- `contain.json` *(CONTAIN scenarios only)* — provisional agents, routes, recommendations, metrics

Real model-generated examples live in `mocks/model_generated/` (`ar35846_2019_*`, `co38720_2023_*`).  
WGS84 GeoJSON examples live in `mocks/geojson/*.json`.

## 2. Render `64 × 64` Layers

- Row-major order: `row 0` = north/top, `col 0` = west/left.
- Burn state codes: `0` unburned (transparent), `1` burning (red), `2` burned (dark grey), `3` non-burnable (slate), `4` invalid (transparent).
- Treat `null` cells as transparent/missing — never convert `null` to `0`.
- Overlay WGS84 geometries directly from `*_geojson` fields (`EPSG:4326`, `[lon, lat]`).

## 3. Required UI Disclosures

- Label `relative_percentile` as **Relative Susceptibility (Within-Grid Percentile)**, never as ignition probability.
- Show a badge when `growth_gate_open === false` (persistence forecast).
- Show **MOCK** / **PROVISIONAL** badges when `data_origin` is `synthetic_mock` or `provisional_synthetic`.
- Keep AI horizons (`12/24/36/48 h`) visually separate from the `10-min` simulation clock (`simulation_time_min`).

## 4. Playback & WebSockets

See [`../contracts/websocket.md`](../contracts/websocket.md) and [`../mocks/websocket/simulation_timeline_events.json`](../mocks/websocket/simulation_timeline_events.json) for event format, `seq` deduplication, reconnection (`?last_seq=`), and sparse delta updates.
