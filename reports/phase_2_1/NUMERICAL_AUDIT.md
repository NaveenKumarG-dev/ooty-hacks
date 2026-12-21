## Numerical and geospatial audit

### Time and initialization

**Critical, verified.** At baseline commit `3e8d973`, pandas 3.0.1 exposed microsecond `wx_ts.asi8` values while `cur_ts.value` was in nanoseconds. Binary search ran off the right end and clamped to the last retained hour, sometimes beyond the target. The last hour varied with forecast length. Across 437 development inputs the old logic selected one distinct weather sample per incident, later than simulation time on all 40,680 training, 44,784 wildfire validation and 20,520 prescribed validation ticks. This is future weather exposure even within a reanalysis hindcast. Phase 2’s causal-weather interpretation fails. The revised lookup used 6,780, 7,464 and 3,420 distinct incident-hours respectively. Every selected timestamp satisfied 0 ≤ t − twx < 1 hour. The hindcast continues to use weather as it evolves, which would require forecast fields in a live application.

```python
idx = int(times.searchsorted(current, side="right")) - 1
if idx < 0:
    raise ValueError("No weather available at issue time")
```

The previous field cache omitted 10-hour, 100-hour and live moistures, relied on reusable object IDs, and could return stale fields. It now keys on the data including moisture, fuel, terrain, mask, canopy and parameters. Tests mutate live herb moisture in place. Stochastic and treated fields bypass the cache. Native FEDS comparisons remain 12 hours apart and off-tick target times are rejected.

**Critical, verified for CA4185912384020230815.** The Phase 2 explanation blaming fuel is rejected for this incident. The first native 300 m raster had seven positives in rows 41–44 and five in rows 78–80. A 6.4 km tile centered between these clusters contained **zero** initial positives. All five original engines started empty. The archived target grew to 840 cells by 48 hours. A causal, contiguous simulation cannot create this ignition. The primary paired comparison retains this empty case for every model.

For future processing, if a centroid window contains no positive center, use the closest observed first-band pixel to that centroid with deterministic raster-order ties. The separate regenerated tile centered at (−2263294.38, 2439345.43) m in EPSG:5070 retained 63 cells at issue. Its observed sequence was 63, 522, 1,377, 2,043, 2,484 cells. At 48 h the grouped engine reached 427 cells (4.27 versus 24.84 km², IoU 0.172). This restores a seed and leaves a severe growth miss. A single tile cannot represent both clusters. Never splice that result into the original cohort. The original NPZ files are unchanged.

**High severity, independently verified.** The old reset intersected the observed mask with terrain validity. Nonburnable yet valid cells were retained but could be labeled active. Across 178 validation wildfires, 108 had fewer initial burnable fuel cells than initial observations. None lost initial cells to the operational terrain mask, and only California started empty. A synthetic case demonstrates the reset defect. Now every observed positive has arrival zero, even on invalid or inert fuel. Such conflicts remain cumulative history and cannot launch edges. The displayed active front is a four-connected subset of currently burning cells adjacent to eligible unburned cells.

### Travel time

**Rejected.** The prior report printed a reverse-direction endpoint in its equation. Both code paths used the same forward vector at source and destination. For length d metres and directional speeds Ri and Rj in m/s, travel time in minutes is d(1/Ri + 1/Rj)/120. The reversed edge uses a different bearing. With speeds 0.5 and 0.25 m/s and e = 0.6, an eastward 100 m crossing takes 5 min and the reverse 20 min. The 1-, 3- and 60-part integrations over an hour all returned [40,20,0,5,10] min on five cells.

**Critical, verified.** Old fractional progress belonged to the destination. At a wind change or when a new source arrived, it could transfer to a different edge. Old fast and slow paths also combined partial work differently. A single chronological heap now integrates float64 distance fractions per directed edge. Each source contributes from max(start, arrival), taking the earliest candidate. Completed cells enqueue immediately and can continue within the same step. A fraction earned on an edge stays with that edge. A negative first slot removes exhausted sources from later searches. Old 2D-progress checkpoints cannot encode this information and are rejected.

```python
dot = min(1.0, max(-1.0, du * head_u[row, col] + dv * head_v[row, col]))
inverse_speed += (1.0 - e * dot) / (speed * (1.0 - e))
```

After summing both endpoints, `travel = dist * resolution_m * inverse_speed / 120.0` and `candidate = t + (1.0 - fraction) * travel`. At the step boundary a partial edge gains (end − t)/travel. The nominal burning interval is 120 minutes. Only an active source starts a new edge. A launched edge may finish after its source is consumed, so slow fronts can traverse 100 m. Transient zero speeds pause progress and permanent barriers invalidate it. This subcell assumption permits a moving front even with no cell currently labeled burning. It lacks an independent physical extinction model. The active mask alone is insufficient for episode termination.

**Critical, verified.** A knight segment checks both crossed intermediate cells along the long dimension. Diagonals conservatively require both corner-touching flank cells. Both endpoints must be eligible. Positive intermediate speeds are required, although finite nonzero intermediate slowness is not integrated. This prevents wall tunnelling, with a possible cost of overblocking narrow diagonal openings.

| Synthetic probe | Original | Revised | Reference |
|---|---:|---:|---:|
| 15² tile, full one-cell control line, 0.5 m/s, cells reached beyond it at 60 min | 90 | 0 | 0 |
| 33² tile, 0.23 m/s, one vs seven substeps, different burned cells at 60 min | 172 | 0 | 0 |
| Maximum shared arrival discrepancy there, minutes | 12.9231 | 3.55×10⁻¹⁴ | 0 |
| Incoming speeds swap at 1 min, competing arrival in minutes | 1.66667 | 2.64686 | 1 + (1 − 60/5050)100/60 |

Offsets are cardinal, diagonal and 1:2, giving intermediate angles 26.565° and 63.435°. At 1 m/s, 2,820 cell centers within 30 cells had mean delay 1.403% and maximum 2.749% against Euclidean time. The worst angular bound of the ideal homogeneous stencil is sec(atan(1/2)/2) − 1 ≈ 2.75%. Discretization remains visible. This bound does not cover heterogeneous wind-driven fronts. The tests also check nine 100 m cells per tick at 1.5 m/s. No evidence required replacing the graph solver with a different method.

![Grid delay and signed errors by fuel](diagnostics.png)
