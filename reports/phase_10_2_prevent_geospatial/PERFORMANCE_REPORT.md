# Phase 10.2 — Performance Report

Measured live on Windows (Python 3.11 CPU, `64 × 64` grid):

| Phase / Run | Validate (ms) | Acquisition (ms) | Preprocess (ms) | PREVENT Inference (ms) | Overlay PNG (ms) | Total (ms) |
|---|---:|---:|---:|---:|---:|---:|
| **Mudumalai live (cold)** | `2.1` | `34,299.7` | `0.0` | **`11.4`** | `5.8` | `34,339.1` |
| **Ooty / Nilgiris live (cold)** | `1.0` | `15,239.0` | `0.0` | **`9.7`** | `7.9` | `15,268.9` |
| **Mudumalai offline cached recompute** | `0.8` | **`0.0`** | `0.0` | **`7.6`** | `3.1` | **`54.0`** |

- **Overlay Payload Size:** Base64 PNG `64 × 64` susceptibility raster is **`~2.0–2.9 KB`** (vs thousands of SVG/DOM nodes), rendering instantaneously in Leaflet with `image-rendering: pixelated`.
- **Bottleneck:** Cold AWS S3 COG + Sentinel-2 STAC network latency (`15–34 s`). Mitigated via non-blocking async background jobs (`202 Accepted` + stage polling) and deterministic disk caching (`54 ms` repeat / offline runs).
