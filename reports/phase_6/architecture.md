## Starting point and preservation

The clean checkout started at 4aad08d6d6d1cfef82a6fc8c0277f436ee10711d. The unmodified suite passed all 153 tests in 31.84 s. The review covered the Phase 1 through 5.2 consolidated record, the shared interface and mock inventory, model selection, prior control and forecast benchmarks, the frozen protocol, the previous release manifest and the archive itself. No training, retuning, new performance comparison for model selection or holdout execution was undertaken.

- Phases 1 and 1.1 established the canonical, masked geospatial grid, the chronological registry and separation of source resolution from resampled rasters. Reuse issue-only data. Never offer arbitrary path access through HTTP.
- Phases 2 and 2.1 established directed travel-time propagation, fuel and terrain validity, progressive arrival and treatment buffers. Save the complete dynamic state, including partially traversed edges. A colored grid alone is insufficient to restore a simulation.
- Phase 3 supplied calibrated first-issue forecasts and a within-grid susceptibility ranking. The v1 mock guide predates the later implementation. The new interface calls the frozen numerical routines, avoiding mock substitution.
- Phase 4 provided the resource-constrained simulation, inventory accounting, travel and work delays. The later 1.1 CONTAIN schema permits simulated origin. Version 1.0 restricts this endpoint to synthetic examples.
- Phases 5, 5.1 and 5.2 investigated changes to weather, masking and resource use. On the previously inspected 2023 registry, the training-selected native rank alternative changed growth IoU from 0.17995 to 0.17035 and recall from 0.79860 to 0.72287. The constrained controller gained about 0.405 ha per 12-hour fixed-weather case but increased planning cost and lost some protections under changed weather. These are historical selection findings. The present demonstrations never choose models from their outcomes.

**Frozen configuration.** The archive contains 33 inference files and its manifest. At startup the loader verifies the trusted ZIP digest before extraction, checks membership and every internal file hash, requires the locked flag to remain false, and loads the stable model on CPU. The model archive is unchanged. Opt-in heads are cached per pipeline. Each worker owns a temporary extraction cleaned up at shutdown.

```json
{
  "defaults": {
    "react": "phase3_v1",
    "model": "logistic+guided_net",
    "prevent": "within_grid_rank_v1",
    "ignition_probability": null,
    "contain": "both",
    "physics": "aniso",
    "weather": "issue_persistence"
  },
  "physics": {
    "aniso": {
      "rate": 0.005,
      "wind": 0.08
    },
    "iso": {
      "rate": 0.004
    },
    "grouped": {
      "rate": 0.2,
      "waf": 0.7,
      "grass": 0.25,
      "woody": 2.0
    }
  },
  "input": {
    "grid": [
      64,
      64
    ],
    "resolution_m": 100,
    "tick_minutes": 10,
    "first_issue_hours": [
      12,
      24,
      36,
      48
    ],
    "second_issue_hours": [
      12,
      24,
      36
    ],
    "history_spacing_h": 12,
    "native_scoring_m": 300
  },
  "settings": {
    "withdrawal_ticks": 24,
    "horizon": 72,
    "interval": 6,
    "preview": 18,
    "margin": 1,
    "top": 18,
    "budget": 220,
    "timeout": 0.3,
    "confirm": 3
  },
  "fleet": {
    "hand_crew": {
      "action": "control_line",
      "speed": 2,
      "capacity": 6,
      "dose": 1,
      "work": 3,
      "cooldown": 1,
      "slope_limit": 42,
      "strength": 1,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "dozer": {
      "action": "control_line",
      "speed": 3,
      "capacity": 10,
      "dose": 1,
      "work": 2,
      "cooldown": 1,
      "slope_limit": 25,
      "strength": 1,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "engine": {
      "action": "water",
      "speed": 4,
      "capacity": 3000,
      "dose": 1000,
      "work": 1,
      "cooldown": 1,
      "slope_limit": 20,
      "strength": 65,
      "aerial": false,
      "refill": 2,
      "roads_only": false
    },
    "helicopter": {
      "action": "water",
      "speed": 12,
      "capacity": 1600,
      "dose": 800,
      "work": 1,
      "cooldown": 2,
      "slope_limit": 90,
      "strength": 52,
      "aerial": true,
      "refill": 2,
      "roads_only": false
    },
    "air_tanker": {
      "action": "retardant",
      "speed": 20,
      "capacity": 4000,
      "dose": 2000,
      "work": 1,
      "cooldown": 3,
      "slope_limit": 90,
      "strength": 0.91,
      "aerial": true,
      "refill": 2,
      "roads_only": false
    }
  },
  "depot": {
    "control_line": 12,
    "water": 8000,
    "retardant": 4000
  },
  "half_life_min": {
    "water": 90,
    "retardant": 240
  },
  "gate": {
    "cal": [
      0.42227990250726755,
      0.5779862840199086
    ],
    "threshold": 0.6700000000000004,
    "oof_logloss": 0.5840868116698298
  },
  "spatial": {
    "cal": [
      0.8453571911399906,
      -0.17562737881307502
    ],
    "threshold": 0.2,
    "oof_J": 0.2920504769487195
  }
}
```

Phase 2.1 uses metres per second for empirical base rates. Grouped spread uses relative scale parameters and canopy wind adjustment. Travel follows 16 neighbors with 10-minute ticks and 120-minute active duration. Each agent's speed is free cells per tick. Work, cooldown and refill are ticks. Line supply is 100 m cells. Liquid supplies are litres. Contact, blocking and treatment assumptions remain research approximations.

**Integrity boundary.** SHA-256 of the split inventory is a393d4a301784145828c538fe14c5a0e3f18bc91f2f1c674466dfc4134bad085. SHA-256 of the frozen authorization protocol is 77014b11b6311b702e4d2110416442410f7d98b44b0fb2a5bc5a3bfbcf37b5c6. The reader accepts explicit development views, rejects locked IDs, test splits and 2024 issue timestamps, and has no public path resolver. Historical conversion used only the prior Arkansas 2019 release input. No 2024 data was loaded or evaluated. Metadata validation cannot detect a deliberately mislabeled upload. Restrict registry writes to trusted operators and keep the evaluation archive outside the serving environment.

## Architecture and integration repairs

The new fireline.integration package is independent of FastAPI and React. Its public boundary exposes Pipeline, Settings and IntegrationError. Pipeline.simulation returns a session object. Schema generation uses typed Pydantic request definitions and the authoritative earlier REACT and CONTAIN result schemas. Ordinary responses are JSON-compatible dictionaries. Schemas for the versioned result shapes ship as standalone files. Model output and simulation evidence are tested independently of the original development caches.

| Risk found in the earlier handoff | Implemented behavior |
|---|---|
| Older guide called implemented CONTAIN methods placeholders | Publish actual generated plans, 1.1 simulated origin and a gated legacy synthetic adapter. |
| Legacy forecast metadata could refer to a different incident | Build fresh timestamps, coordinates, initial footprint, cutoffs and optional polygons per request, then use the original serializer. |
| A scenario file can include future fields and final-area metadata | Use only the declared latest eligible weather. Suppress outcome summaries and later weather on export. Require availability and timestamps for hourly forecast input. |
| True and grid north differ on CONUS Albers | Recalculate the true-north correction and geographic bounds from affine geometry. Preserve true-north input on the wire. |
| Model and engine selection used different names and file roots | Pin the release, map public names explicitly, and support all three physics engines with the selected parameters. |
| Instant intervention mocks could bypass stock or travel limits | Separate unstaffed physics placement from scheduled work. Debit initial loads from total supply and reject infeasible staging or assignments. |
| A lone treated checkpoint leaves an unmatched control | Capture both arms, timing, agent state and playback history. Keep event sequence monotone across branches. Reject cross-session keys. |
| Concurrent advance requests can overshoot an endpoint | Serialize session mutation, check remaining ticks before advancing, and keep failed sessions out of normal state reads. |
| Missing JSON and numerical conventions | Require finite inputs, distinguish missing values from valid zeros, use null for unreached arrivals and unsupported cell ignition, and serialize exported evidence with nonfinite values forbidden. |

**Examples.** The underlying forecast adapter applies cumulative masking. Source input origin appears in the registered summary and forecast notes. PREVENT uses relative percentiles without allocating an Oregon or UCI score to a cell. Intervention timestamps reflect execution boundaries. Display recommendations separately from executed actions. The unstaffed no-action trajectory always retains the same issue, forcing, tick, physics parameters, substeps and seed.
