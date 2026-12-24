# Prototype BBOX Architecture vs. Proposed Production Scaling Architecture

*(Clear distinction between **currently implemented** prototype capabilities and **proposed future** deployment architecture. None of the proposed distributed scanning services are implemented in Phase 10.8.)*

---

## 1. Current Implemented Prototype (Phase 10.8)

FIRELINE is currently an **interactive, single-incident BBOX prototype** running locally on CPU:
1. User selects a bounded WGS84 BBOX (default: Kelly Fire `6.48 × 6.52 km`; secondary: Mudumalai; or custom drawn BBOX).
2. Geospatial inputs are acquired/cached on demand for that BBOX (ERA5/Open-Meteo weather, Copernicus DEM `30 m`, WorldCover `10 m`, Sentinel-2 L2A COGs, static US `FBFM40` inside CONUS).
3. **PREVENT** computes CFFDRS/FWI v3 danger indices and separate landscape layers.
4. **REACT** executes live CPU SegFormerWildfire v1.1 inference on an available Sentinel-2 scene and forecasts spread within a bounded `6.4 × 6.4 km` computation window.
5. **CONTAIN** performs resource-constrained matched simulations over that window for authorized demonstration/research review.
6. **BLACKOUT** processes the supplied synthetic partial-observability mission stream.

> **What is NOT implemented today:** Global autonomous scanning, continuous real-time satellite monitoring, distributed worker clusters, automated emergency dispatch, or operational agency alerting.

---

## 2. Proposed Production Scaling Architecture (Future Engineering Roadmap)

To scale from a single-BBOX research prototype to regional wildfire monitoring:
1. **Indexed Spatial Tiling:** Partition managed jurisdictions into fixed spatial tiles (e.g., H3 / UTM-aligned `6.4 km` or `12.8 km` indexed tiles) stored in PostGIS + object storage.
2. **Periodic Fire-Weather Refresh:** Schedule regular CFFDRS/FWI updates across tiles using operational NWP feeds (storing exact model issuance timestamps rather than retrospective reanalysis).
3. **Risk-Prioritized Compute Allocation:** Prioritize high/extreme-danger tiles and WUI zones for higher-frequency observation checks and pre-staged environmental caches.
4. **Multi-Sensor Ingestion Listeners:** Monitor incoming acquisitions from Sentinel-2 **paired with higher-cadence sensors** (VIIRS, MODIS, geostationary GOES/INSAT, aerial/UAV feeds) to close the ~5-day optical revisit gap.
5. **Event-Triggered Detection & Forecasting:** Run active-fire detection when cloud-screened imagery arrives, automatically triggering spread forecasting only on validated detections passing quality gates.
6. **Neighboring-Detection Merging & Tile Reconciliation:** Merge multi-tile fire clusters, deduplicate overlapping forecast edges, and handle fires exceeding a single `6.4 × 6.4 km` window.
7. **Automated Incident Reporting & Human-in-the-Loop Review:** Publish provenance-stamped situational briefings and counterfactual resource recommendations **solely for authorized human incident-command review** — never unsupervised autonomous dispatch.
