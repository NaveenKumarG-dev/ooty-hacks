## Demonstrations and measurements

All four scenarios ran PREVENT, a four-lead REACT prediction and paired simulation with combined dispatch. The Arkansas case reuses the prior release's historical example. The slow, rapid and firefighting examples come from the original synthetic integration fixtures. These were selected by scenario purpose before execution. All outcomes are shown. A fifth registered input, high_susceptibility, exercises the original POST request in regression testing. The comparison between slow and rapid illustrates differing inputs. It does not isolate a causal weather or terrain effect.

**Issue data and predictions.** Wind is the grid mean in m/s and slope in degrees. Valid is the count of ranked cells. Forecast cells are cumulative predicted additions at 12, 24, 36 and 48 h relative to the initial footprint. Zero additions remain meaningful. A run can predict no new area at 12 h even when the independent simulator spreads.

| input                     |   wind |   slope |   valid | forecast_cells        |
|:--------------------------|-------:|--------:|--------:|:----------------------|
| model_ar35846_2019        |  2.554 |  11.388 |    4010 | 0 / 315 / 407 / 516   |
| active_slow_fire          |  3.194 |   2.188 |    4051 | 229 / 280 / 316 / 362 |
| rapid_propagation         | 13.992 |   5.172 |    4051 | 0 / 356 / 548 / 756   |
| firefighting_intervention |  8.495 |   3.843 |    4051 | 226 / 325 / 459 / 611 |

**Simulated endpoints.** Area columns are km² after 72 paired ticks. Moves count changes in agent grid position per tick. Treatments count executed actions. Exhaustion indicates at least one exhausted agent. It can occur while other resources remain available.

| input                     |   baseline |   treated |   avoided |   moves |   treatments |   water_L |   retardant_L |   line_m |   travel_km | exhausted   |
|:--------------------------|-----------:|----------:|----------:|--------:|-------------:|----------:|--------------:|---------:|------------:|:------------|
| model_ar35846_2019        |      1.490 |     1.350 |     0.140 |      93 |           30 |     10800 |          8000 |     1400 |      30.600 | True        |
| active_slow_fire          |      0.550 |     0.400 |     0.150 |      71 |           36 |     11800 |          8000 |     1900 |      22.100 | True        |
| rapid_propagation         |      1.050 |     0.470 |     0.580 |      92 |           30 |     10800 |          8000 |     1400 |      30.700 | True        |
| firefighting_intervention |      0.850 |     0.500 |     0.350 |      94 |           31 |     10800 |          8000 |     1500 |      32.400 | True        |

None of these four runs reached the strict containment endpoint. They recorded no active-fire contact removals, boundary contacts or mixed-integer fallback. A positive avoided-area difference in a paired simulation is not evidence of field effectiveness. These cases demonstrate integration. They cannot measure forecast accuracy or validate intervention policy.

### CPU timing protocol

Windows, 64-bit CPython 3.11.9, torch 2.5.1+cu121, two torch threads, one OpenBLAS and OpenMP thread. CUDA devices were hidden before torch import and availability was checked. The demonstration blocks Python socket connection, DNS and datagram audit events and disables PROJ networking. This demonstrates a CPU execution path with local assets. It is not a firewall audit or a test of every dependency build. The package verification repeats with an extracted source tree and the existing environment, without development caches.

The process took **17.176 seconds** including imports, repeated calls, extra exports and four paired simulations. Import and startup before model loading took 7355.166 ms. Archive verification, extraction and model loading took **418.930 ms**. Working set measured 547.79 MiB after imports and 549.88 MiB after initialization. Peak process working set was **659.77 MiB**, including retained results and Python overhead. Multiple worker processes can multiply this cost.

**Per-case milliseconds.** Registration excludes disk read. PREVENT and warm 48-hour REACT use three-call medians. First REACT is the first invocation on each input in the same process. Only the first Arkansas call sees a cold predictor. Encoding is the five-call median for compact UTF-8 JSON. Session creation uses the median of two calls including a 12-hour forecast and both episode initializations. Times exclude HTTP and UI. These small samples describe local performance, not service-level guarantees.

| input                     |   register |   PREVENT |   first_REACT |   warm_REACT |   encode |   create |   RSS_MiB |
|:--------------------------|-----------:|----------:|--------------:|-------------:|---------:|---------:|----------:|
| model_ar35846_2019        |     33.384 |    27.171 |       709.726 |      283.432 |   12.262 |   68.666 |   625.360 |
| active_slow_fire          |     41.148 |    41.333 |       286.498 |      279.682 |   14.493 |   80.507 |   646.000 |
| rapid_propagation         |     34.932 |    22.687 |       255.864 |      287.900 |   24.055 |   78.173 |   650.920 |
| firefighting_intervention |     45.210 |    23.842 |       267.408 |      256.817 |   16.849 |   67.380 |   654.240 |

**Paired step milliseconds.** Each measurement includes control, reference and a state response. Scheduled is the median across the 12 six-tick planning opportunities. p95 uses nearest rank over 72 steps. Sum_72 excludes separate plan and map requests. Planner sum is the treated simulator's internal planning and agent advance counter. Never treat the scheduler's wall interval as simulation time.

| input                     |   median |    p95 |     max |   scheduled_median |   sum_72 |   planner_sum |
|:--------------------------|---------:|-------:|--------:|-------------------:|---------:|--------------:|
| model_ar35846_2019        |    2.554 | 39.709 |  72.129 |             32.133 |  587.722 |       433.176 |
| active_slow_fire          |    1.703 | 21.050 |  33.135 |             16.297 |  356.685 |       220.870 |
| rapid_propagation         |    1.887 | 26.528 |  52.457 |             18.676 |  420.438 |       301.720 |
| firefighting_intervention |    3.227 | 28.695 | 127.861 |             21.347 |  574.934 |       425.921 |

**Uncompressed payload bytes.** Forecast here excludes optional geometry and physical arrival fields. Delta is the first step event. The last state and complete session snapshot differ in metadata and intervention content. Retain a snapshot for reconnect and refresh treatment grids since sparse deltas cover state and arrival only.

| input                     |   environment |   prevent |   react |   snapshot |   contain |   history |   delta |   layers |   state |
|:--------------------------|--------------:|----------:|--------:|-----------:|----------:|----------:|--------:|---------:|--------:|
| model_ar35846_2019        |       1028581 |    514131 |  869508 |     143041 |     11335 |     42138 |     941 |    10942 |  136899 |
| active_slow_fire          |        517768 |    570344 |  874640 |     143775 |     12785 |     34940 |     741 |    12184 |  136665 |
| rapid_propagation         |        497195 |    570253 |  868932 |     143057 |     11397 |     36975 |     709 |    11040 |  136926 |
| firefighting_intervention |        493198 |    570434 |  872211 |     143114 |     11630 |     36951 |     741 |    11615 |  136813 |

Budget for warm inference on a CPU worker, keep a single initialized model set per process, avoid putting model execution on the ASGI event loop and send static rasters once. Separate repeated forecast requests by full scenario, timestamp, options and release identity. No cross-user caching or performance extrapolation is assumed.
