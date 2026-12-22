# Resource Feasibility Report — Official Fixed 6-Unit Fleet (`CAL01`)

Computed via [`scripts/blackout_p2_gate2_feasibility.py`](../../scripts/blackout_p2_gate2_feasibility.py) (`feasibility_results.json`). Strictly separates **causal feasibility estimates** from **retrospective non-causal `CAL01`-truth oracle diagnostics**.

## 1. Per-Checkpoint Causal Temporal Feasibility (60-Min Horizon, Initial Corner Positions)

| Checkpoint | `E[new 60m]` (cells) | Threatened (`P ≥ 0.25`) | Timely Reachable (`P_timely ≥ 0.50`) | Best Single Reachable Cell Saved | Relaxed 6-Cell Head Barrier @ `t=1` (0 travel) | Growth / 6-Cell Ratio |
|---:|---:|---:|---:|---:|---:|---:|
| 18 | 102.1 | 173 | 68 | +0.41 | **+8.56** (8.4%) | 17.0× |
| 30 | 195.5 | 330 | 112 | +0.47 | **+11.47** (5.9%) | 32.6× |
| 42 | 254.8 | 435 | 196 | +0.53 | **+10.53** (4.1%) | 42.5× |
| 54 | 444.3 | 780 | 391 | +1.06 | **+8.38** (1.9%) | 74.1× |
| 66 | 268.9 | 472 | 233 | +0.91 | **+7.06** (2.6%) | 44.8× |
| **Total** | **1,265.6** | — | — | **+3.38** | **+46.00** | **42.2×** |

*Note:* Each unit's minimum travel time from its official corner starting cell to the `t=18` active front is: `U6=3`, `U5=4`, `U1=5`, `U4=6`, `U2=7`, `U3=8` ticks (`30–80 min`). Thus **only `U1`, `U5`, and `U6` can reach the `t=18` fire within 60 minutes**; `U2`, `U3`, and `U4` are physically unreachable from their starting corners at `ck=18`.

## 2. Exact Small-Instance Reference (`CAL01`, `ck=18`, `U5 + U6`)

Exhaustive enumeration of all `56` ordered pairs across the top-8 timely threatened cells (`16` CRN worlds):
- **Exact optimum:** `U5 → C2132`, `U6 → C1940` → **`+0.500` cells saved**
- **Sum of solo gains:** `+0.500` cells (`synergy = +0.000` — separated single-cell dots do not block diagonal 8-neighbor bypass).

## 3. Retrospective Non-Causal `CAL01`-Truth Oracle Diagnosis (NOT Deployable!)

Using exact `CAL01` ground truth at `t=18` (`170` affected, `94` burning) and causal `t=18..66` weather history (`1` deterministic trajectory, `rate_scale=0.50`, `1,136` new burned cells over `48` ticks — note: slower than `CAL01`'s `2,750` observed new cells because all `t=18` burning cells were initialized to age `1` without age staggering; treat purely as relative timing sensitivity, **not** an upper bound!):

| Non-Causal Diagnostic Configuration | Cells Used | Saved Cells (`18→66`) | % Reduction |
|---|---:|---:|---:|
| Full `d1` 8-connected ring placed **instantaneously at `t=19`** | 93 *(exceeds 59 cap)* | 492 | 43.3% |
| Same `d1` ring placed **3 ticks later at `t=22`** (travel delay!) | 93 *(exceeds 59 cap)* | **33** *(93% loss!)* | 2.9% |
| Partial `d1` arc (`59` cells = fleet total cap) at `t=19` | 59 | 308 | 27.1% |
| Partial `d2` arc (`59` cells) at `t=19` | 59 | **576** | **50.7%** |
| Partial `d3` arc (`59` cells) at `t=19` | 59 | 516 | 45.4% |
| Partial `d4` arc (`59` cells) at `t=19` | 59 | 288 | 25.4% |

## 4. Conclusion: Optimizer vs Resource Insufficiency

**BOTH matter — at sharply different magnitudes:**
1. **Within the strict 60-min single-task-per-checkpoint protocol:** Phase 1's `0.17` cells avoided was severely suboptimal due to **90.8% late arrival** and **cooldown over-charging**; fixing feasibility filtering and counterfactual selection can recover meaningful **multi-fold relative gains** (on the order of several cells, verified in Gate 4).
2. **At the strategic wildfire scale (`1,285+` new burned cells):** **Resource insufficiency and corner-start travel delay dominate.** Six units with `59` total cells starting `3–8` ticks away simply cannot enclose an `83–97`-cell perimeter fast enough before the fire escapes (`93%` of containment leverage vanishes in a 30-minute delay). Even a **relaxed zero-travel 6-cell head barrier** saves only `+46.0` cells (`3.6%`) across the 5 windows — confirming that large-scale strict containment is physically infeasible with the authorized fleet.
