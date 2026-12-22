"""Assemble the single-file Phase 6 engineering review from the verified kit and test evidence."""

import base64
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
import markdown
import pandas as pd

R = Path("reports/phase_6")
D = Path("integration/phase6")
X = D / "examples"
BASE = "4aad08d6d6d1cfef82a6fc8c0277f436ee10711d"
TITLE = "PHASE_6_CONSOLIDATED_REPORT"


def raw(path):
    return Path(path).read_text(encoding="utf-8-sig").strip()


def read(path):
    return json.loads(raw(path))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf8").strip()


def block(text, lang="text"):
    return "```" + lang + "\n" + "\n".join(line.rstrip() for line in text.splitlines()) + "\n```"


def table(rows):
    return pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f")


def section(name, s):
    s = s.strip()
    (R / (name + ".md")).write_text(s + "\n", encoding="utf8")
    return s


def measurements():
    b = read(X / "benchmark.json")
    cases = []
    speed = []
    ticks = []
    sizes = []
    ops = []
    for a in b["scenarios"]:
        control = a["comparison"]
        m = control["metrics"]
        p = control["treated"]
        t = a["timing"]
        label = a["scenario"]
        data = read(D / "inputs" / (label + ".json"))
        env = data["weather_sequence"][0]
        mean = lambda x: sum(sum(row) for row in x) / 4096
        cases.append(
            dict(
                input=label,
                wind=mean(env["wind_speed_ms"]),
                slope=mean(data["slope_deg"]),
                valid=a["valid_ranks"],
                forecast_cells=" / ".join(map(str, a["forecast_new_cells"])),
            )
        )
        ops.append(
            dict(
                input=label,
                baseline=m["baseline_burned_area_km2"],
                treated=m["intervention_burned_area_km2"],
                avoided=m["burned_area_avoided_km2"],
                moves=a["agent_position_changes"],
                treatments=a["applied"],
                water_L=p["water_l"],
                retardant_L=p["retardant_l"],
                line_m=p["line_m"],
                travel_km=p["travel_km"],
                exhausted=m["resource_exhausted"],
            )
        )
        speed.append(
            dict(
                input=label,
                register=a["register_ms"],
                PREVENT=t["prevent"]["median_ms"],
                first_REACT=a["first_react_ms"],
                warm_REACT=t["react48"]["median_ms"],
                encode=t["encode_react"]["median_ms"],
                create=t["create"]["median_ms"],
                RSS_MiB=a["rss_mib"],
            )
        )
        ticks.append(
            dict(
                input=label,
                median=t["paired_step"]["median_ms"],
                p95=t["paired_step"]["p95_ms"],
                max=t["paired_step"]["max_ms"],
                scheduled_median=t["planning_tick"]["median_ms"],
                sum_72=a["steps_ms"],
                planner_sum=p["planner_s"] * 1000,
            )
        )
        sizes.append(dict(input=label, environment=a["input_bytes"], **a["bytes"]))
        assert p["contained"] == p["violations"] == p["fallbacks"] == p["escape"] == 0
    return section(
        "benchmarks",
        f"""
## Demonstrations and measurements

All four scenarios ran PREVENT, a four-lead REACT prediction and paired simulation with combined dispatch. The Arkansas case reuses the prior release's historical example. The slow, rapid and firefighting examples come from the original synthetic integration fixtures. These were selected by scenario purpose before execution. All outcomes are shown. A fifth registered input, high_susceptibility, exercises the original POST request in regression testing. The comparison between slow and rapid illustrates differing inputs. It does not isolate a causal weather or terrain effect.

**Issue data and predictions.** Wind is the grid mean in m/s and slope in degrees. Valid is the count of ranked cells. Forecast cells are cumulative predicted additions at 12, 24, 36 and 48 h relative to the initial footprint. Zero additions remain meaningful. A run can predict no new area at 12 h even when the independent simulator spreads.

{table(cases)}

**Simulated endpoints.** Area columns are km² after 72 paired ticks. Moves count changes in agent grid position per tick. Treatments count executed actions. Exhaustion indicates at least one exhausted agent. It can occur while other resources remain available.

{table(ops)}

None of these four runs reached the strict containment endpoint. They recorded no active-fire contact removals, boundary contacts or mixed-integer fallback. A positive avoided-area difference in a paired simulation is not evidence of field effectiveness. These cases demonstrate integration. They cannot measure forecast accuracy or validate intervention policy.

### CPU timing protocol

Windows, 64-bit CPython {b['python']}, torch {b['torch']}, two torch threads, one OpenBLAS and OpenMP thread. CUDA devices were hidden before torch import and availability was checked. The demonstration blocks Python socket connection, DNS and datagram audit events and disables PROJ networking. This demonstrates a CPU execution path with local assets. It is not a firewall audit or a test of every dependency build. The package verification repeats with an extracted source tree and the existing environment, without development caches.

The process took **{b['wall_s']:.3f} seconds** including imports, repeated calls, extra exports and four paired simulations. Import and startup before model loading took {b['import_ms']:.3f} ms. Archive verification, extraction and model loading took **{b['init_ms']:.3f} ms**. Working set measured {b['import_rss_mib']:.2f} MiB after imports and {b['init_rss_mib']:.2f} MiB after initialization. Peak process working set was **{b['peak_rss_mib']:.2f} MiB**, including retained results and Python overhead. Multiple worker processes can multiply this cost.

**Per-case milliseconds.** Registration excludes disk read. PREVENT and warm 48-hour REACT use three-call medians. First REACT is the first invocation on each input in the same process. Only the first Arkansas call sees a cold predictor. Encoding is the five-call median for compact UTF-8 JSON. Session creation uses the median of two calls including a 12-hour forecast and both episode initializations. Times exclude HTTP and UI. These small samples describe local performance, not service-level guarantees.

{table(speed)}

**Paired step milliseconds.** Each measurement includes control, reference and a state response. Scheduled is the median across the 12 six-tick planning opportunities. p95 uses nearest rank over 72 steps. Sum_72 excludes separate plan and map requests. Planner sum is the treated simulator's internal planning and agent advance counter. Never treat the scheduler's wall interval as simulation time.

{table(ticks)}

**Uncompressed payload bytes.** Forecast here excludes optional geometry and physical arrival fields. Delta is the first step event. The last state and complete session snapshot differ in metadata and intervention content. Retain a snapshot for reconnect and refresh treatment grids since sparse deltas cover state and arrival only.

{table(sizes)}

Budget for warm inference on a CPU worker, keep a single initialized model set per process, avoid putting model execution on the ASGI event loop and send static rasters once. Separate repeated forecast requests by full scenario, timestamp, options and release identity. No cross-user caching or performance extrapolation is assumed.
""",
    )


def assessment():
    meta = read("reports/phase_5_2/model_selection.json")
    one = read("reports/phase_5_1/model_selection.json")
    assert one["defaults"] == meta["defaults"] and meta["locked_test_authorized"] is False
    assert sha("reports/phase_1_1/split_manifest_v2.json") == meta["split_sha256"]
    previous = read("reports/phase_5_2/release.json")
    assert previous["sha256"] == sha("releases/phase52_v4.zip")
    with zipfile.ZipFile("releases/phase52_v4.zip") as z:
        assert json.loads(z.read("model_selection.json")) == meta
    return section(
        "architecture",
        f"""
## Starting point and preservation

The clean checkout started at {BASE}. The unmodified suite passed all 153 tests in 31.84 s. The review covered the Phase 1 through 5.2 consolidated record, the shared interface and mock inventory, model selection, prior control and forecast benchmarks, the frozen protocol, the previous release manifest and the archive itself. No training, retuning, new performance comparison for model selection or holdout execution was undertaken.

- Phases 1 and 1.1 established the canonical, masked geospatial grid, the chronological registry and separation of source resolution from resampled rasters. Reuse issue-only data. Never offer arbitrary path access through HTTP.
- Phases 2 and 2.1 established directed travel-time propagation, fuel and terrain validity, progressive arrival and treatment buffers. Save the complete dynamic state, including partially traversed edges. A colored grid alone is insufficient to restore a simulation.
- Phase 3 supplied calibrated first-issue forecasts and a within-grid susceptibility ranking. The v1 mock guide predates the later implementation. The new interface calls the frozen numerical routines, avoiding mock substitution.
- Phase 4 provided the resource-constrained simulation, inventory accounting, travel and work delays. The later 1.1 CONTAIN schema permits simulated origin. Version 1.0 restricts this endpoint to synthetic examples.
- Phases 5, 5.1 and 5.2 investigated changes to weather, masking and resource use. On the previously inspected 2023 registry, the training-selected native rank alternative changed growth IoU from 0.17995 to 0.17035 and recall from 0.79860 to 0.72287. The constrained controller gained about 0.405 ha per 12-hour fixed-weather case but increased planning cost and lost some protections under changed weather. These are historical selection findings. The present demonstrations never choose models from their outcomes.

**Frozen configuration.** The archive contains 33 inference files and its manifest. At startup the loader verifies the trusted ZIP digest before extraction, checks membership and every internal file hash, requires the locked flag to remain false, and loads the stable model on CPU. The model archive is unchanged. Opt-in heads are cached per pipeline. Each worker owns a temporary extraction cleaned up at shutdown.

{block(json.dumps(dict(defaults=meta["defaults"],physics=meta["physics"],input=meta["input"],
    settings=meta["simulation"]["settings"],fleet=meta["simulation"]["assumed_specs"],
    depot=meta["simulation"]["assumed_depot"],half_life_min=meta["simulation"]["assumed_half_life_min"],
    gate=meta["versions"]["phase3_v1"]["parameters"]["logistic"],
    spatial=meta["versions"]["phase3_v1"]["parameters"]["guided_net"]),indent=2),"json")}

Phase 2.1 uses metres per second for empirical base rates. Grouped spread uses relative scale parameters and canopy wind adjustment. Travel follows 16 neighbors with 10-minute ticks and 120-minute active duration. Each agent's speed is free cells per tick. Work, cooldown and refill are ticks. Line supply is 100 m cells. Liquid supplies are litres. Contact, blocking and treatment assumptions remain research approximations.

**Integrity boundary.** SHA-256 of the split inventory is {meta["split_sha256"]}. SHA-256 of the frozen authorization protocol is {sha("reports/phase_5_1/locked_protocol.md")}. The reader accepts explicit development views, rejects locked IDs, test splits and 2024 issue timestamps, and has no public path resolver. Historical conversion used only the prior Arkansas 2019 release input. No 2024 data was loaded or evaluated. Metadata validation cannot detect a deliberately mislabeled upload. Restrict registry writes to trusted operators and keep the evaluation archive outside the serving environment.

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
""",
    )


def quality():
    release = read(R / "release.json")
    assert sha(release["archive"]) == release["sha256"]
    kit = raw(R / "kit_check.txt")
    assert "Verified standalone kit" in kit
    r = raw(R / "regression.txt")
    prior = raw("reports/phase_5_2/regression.txt")

    def tests(log):
        return {s.split(" PASSED")[0] for s in log.splitlines() if " PASSED" in s}

    a, b = tests(prior), tests(r)
    assert len(a) == 153 and len(b) == 195 and a < b
    assert all(x.startswith("tests/test_phase6.py::") for x in b - a)
    with zipfile.ZipFile(release["archive"]) as z:
        index = json.loads(z.read("SHA256SUMS.json"))
        assert all(sha(k) == v and hashlib.sha256(z.read(k)).hexdigest() == v for k, v in index.items())
    return section(
        "qa",
        f"""
## Verification and distribution

**Regression.** The pre-change rerun passed 153 tests. The complete post-change run passed **195 tests in 33.90 seconds**. Matching exact test node IDs confirmed all 153 existing tests plus 42 new integration cases. The standalone archive repeated the 42 integration cases using only packaged files and installed libraries. The brief redirected test log on this Windows host also shows an ignored pyreadline3 console-handle exception after pytest exited successfully. The full suite and extracted-kit tests ended cleanly.

**Checks.** The new tests cover archive corruption and shutdown, required inputs, coordinate limits, malformed or missing grids, future times, forbidden identifiers, nullability, historical forecast parity, explicit models, late forecast availability, simultaneous session requests, weather rotation, resource bounds, manual work and outages. They also cover seeded substeps on all three engines, consistent time labels, invalid transitions, strict JSON, checkpoint limits, restored inventory and deterministic outcomes. Arkansas masks matched the Phase 5.2 release example at all four leads and probability arrays matched at 1e−6 absolute tolerance. WGS84 agent positions round-trip to the projected cell centers within 0.05 m. Tests of the proxy and recorded-start routes use independent synthetic inputs.

**Payload audit.** Reconstructing both complete histories from sparse updates reproduced the final fire states and arrival grids. Coordinates in the no-action maps rasterized back to the same burned counts as the comparison. Control arms matched the treated clock in every replay. The benchmark and model assertions are recorded below.

{block(raw(R/'verification.txt'))}

**Release artifact.** Calculate the outer hash before extracting the kit. SHA256SUMS.json then covers every other file inside, including the source and model ZIP. The handover and API reference are under integration/phase6. The full repository has the consolidated report, earlier history, benchmark scripts and release verification logs. The portable kit is a runtime and integration-test subset. It carries no raw data archive, credential, production application or locked evaluation runner.

{block(json.dumps(release,indent=2),"json")}

The first offline wheel build was blocked when pip tried to rename a file in its Windows cache. Retrying with --no-cache-dir and a temporary installation target succeeded. We checked the imported module's installed path, executed the handover code, verified the kit schemas and weights, ran the 42 tests and repeated all four scenarios. All recorded per-arm metrics other than runtime and every comparison metric matched. The source package was installed using the local interpreter's existing dependencies. No fresh network installation of a CPU-only PyTorch wheel was performed.

{block(kit)}

**Reproduction from the full source tree.** Use the same Python environment and working directory as the handover. For a non-destructive check use scripts.p6_verify, pytest and a fresh demo output folder. The following commands are for maintainers in a separate copy. Regeneration can change timestamps, session IDs, timings and file digests. The input conversion step requires the original unlocked 2019 sample. It is unnecessary in the portable kit.

{block('''& $py -m scripts.p6_inputs
& $py -m scripts.p6_contracts
& $py -m scripts.p6_demo --output new-demo
& $py -m scripts.p6_verify
& $py -m pytest -v -o "addopts="
& $py -m scripts.p6_preview
& $py -m scripts.p6_package
& $py -m scripts.p6_report''',"powershell")}

The versioned examples are the recorded benchmark input to verification and reporting. The fresh new-demo directory allows a separate replay. The package builder requires all included files to be tracked and emits its own release record. Re-run reporting after package verification only with the matching evidence logs.
""",
    )


def generate():
    end = git("log", "-1", "--format=%H", "--", "scripts/p6_report.py") or git("rev-parse", "HEAD")
    assert not git("diff", "--name-only", "--diff-filter=MD", BASE, end)
    assert not git("diff", "--name-only", BASE, end, "--", "frontend", "backend")
    schema_files = sorted((D / "contracts").glob("*.json"))
    assert len(schema_files) == 40
    title = """# FIRELINE • Phase 6 integration readiness

**22 December 2026 · Engineering checkpoint**

## Verdict and scope

**GO for offline integration and demonstration. CONDITIONAL GO for the shared application.** The library can now serve the FastAPI team and the frontend team can consume verified fixtures. The HTTP and WebSocket transports, browser rendering and end-to-end application load have not been tested here. The application owners still need to wire and exercise those components. This checkpoint grants no operational, public deployment or locked evaluation approval.

- All 195 repository tests passed. The extracted kit passed all 42 integration tests. All 40 schema definitions and 53 payloads passed validation.
- Stable defaults remain within_grid_rank_v1, phase3_v1 logistic + guided network, frozen Phase 2.1 anisotropic propagation, combined rolling MILP dispatch and issue persistence. Phase 5.2 supplies the archive. Its research variants remain explicit.
- Four paired offline workflows completed. Warm per-case median 48 h forecast times ranged from 257 to 288 ms. The initial benchmark peak was 659.77 MiB. The independent extraction peaked at 663.1 MiB. No hardware acceleration or model download was required at runtime.
- No production frontend or backend changes, retraining, holdout access or deployment occurred. The deadline supplied by the team is 24 December 2026.

![Saved issue ranks, 12-hour growth scores and paired simulation results][workflow]

The left two columns show computed issue-time products. The right two show matched simulations. The historical input comes from [Kondur et al., PyroStack v1](https://zenodo.org/records/20434804), CC BY 4.0. The kit redistributes derived issue fields with attribution and transformation notes. It contains no future perimeters. Arkansas denotes the input location. All agent movements and outcomes are simulated, including those on the historical input.
"""
    final = """## Remaining work and acceptance conditions

| Owner | Action before the shared demo | Check |
|---|---|---|
| FastAPI | Initialize and health-check the release in lifespan startup. Install bounded worker execution and owner-scoped session routing. Map exceptions and lifecycle codes. | A bad archive gives 503. An unknown scenario gives 404. Repeated final-step requests cannot advance twice. |
| FastAPI and transport | Implement the routes, request-size and concurrency bounds, checkpoint expiry, scheduled playback and full resynchronization after a gap. | A restarted worker invalidates in-memory sessions. Reconnect from current snapshot. Never accept serialized Python state from a client. |
| Vite and React | Render the two complete fixture sets first. Verify orientation, null colors, forecast tabs, resource labels, intervention timestamps and the baseline comparison. | Confirm north-west pixel position and agent placement. One simulated hour equals six advances at every playback speed. |
| Joint QA | Repeat Arkansas and the three synthetic workflows through the actual HTTP and WebSocket paths. Verify UI latency and failure recovery on the target laptop. | Compare numeric masks, counts and outcomes while ignoring unique IDs, timestamps of execution and latency. |

The system uses local session state, a single default forcing field, simplified fuel and treatment behavior, synthetic staging and incomplete exposure information. The archive contains no validated absolute ignition model or operational suppression model. A relative score is local to its grid. Do not compare it as an absolute probability across regions. None of the four demonstration outcomes establishes field safety. Keep the 2024 protocol locked. Further experiments, deployment and scientific validation are outside this checkpoint.
"""
    parts = [
        title,
        assessment(),
        measurements(),
        raw(D / "HANDOVER.md").replace(
            "# FIRELINE • FastAPI and React handover", "## FastAPI and React handover"
        ),
        "### Tested integration dependencies\n\n" + block(raw(D / "requirements.txt")),
        raw(D / "INTERFACE.md").replace("# Phase 6 integration reference", "## Integration reference"),
        quality(),
        final,
        "## Response error examples\n\n"
        + block(
            json.dumps({p.stem: read(p) for p in sorted((X / "errors").glob("*.json"))}, indent=2), "json"
        ),
        "## Git audit\n\nSource checkpoint "
        + BASE
        + ". Phase 6 added files without changing previous tracked files. The following history runs through the report generator. The documentation-only publication commit necessarily follows the report it contains. Identify it with git log -1 --format=%H -- reports/phase_6/"
        + TITLE
        + ".md.\n\n"
        + block(git("log", "--reverse", "--format=%H %s", BASE + ".." + end)),
        "## Complete regression log\n\n" + block(raw(R / "regression.txt")),
        "## Full contract appendix\n\nEach section is a complete standalone JSON Schema 2020-12 document. Required arrays specify mandatory fields. Defaults and null options are distinct. Additional validation is described in the reference above. The schemas for Timeline and ForecastLayers describe multi-step demonstration exports. The independently reproduced v1 forecast and v1.0 and v1.1 CONTAIN contracts preserve their original wire definitions.",
    ]
    for p in schema_files:
        parts.append(
            "### " + p.stem + "\n\n" + block(json.dumps(read(p), indent=2, ensure_ascii=False), "json")
        )
    uri = base64.b64encode((R / "workflow.png").read_bytes()).decode("ascii")
    body = (
        "\n\n".join(part.strip() for part in parts) + "\n\n[workflow]: data:image/png;base64," + uri + "\n"
    )
    parser = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc"], extension_configs={"toc": {"toc_depth": "2-2"}}
    )
    content = parser.convert(body)
    assert 'src="data:image/png;base64,' in content
    web = (
        """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FIRELINE | Phase 6 integration readiness</title><style>
*{box-sizing:border-box}body{margin:auto;max-width:1600px;color:#19324a;font:16px/1.6 system-ui,sans-serif;background:#f2f6f6}
main{min-width:0;padding:2rem 4%;background:white}nav{padding:2rem 1rem;font-size:.84rem}nav strong{letter-spacing:.12em}
nav a{text-decoration:none}nav li{margin:.35rem 0}nav ul{padding-left:.1rem;list-style:none}a{color:#10675e}
h1{font-size:2.4rem;letter-spacing:-.035em;line-height:1.14}h2{margin-top:2.8rem;color:#10675e;border-top:2px solid #0b8276;padding-top:1rem}
p,li{max-width:88ch;overflow-wrap:anywhere}img{width:100%;height:auto}pre{font-size:12px;max-height:32rem;background:#172e44;color:#f1f8f8;padding:1rem}
.scroller,pre{overflow:auto;border-radius:.4rem}table{border-collapse:collapse;font-size:.83rem;font-variant-numeric:tabular-nums}
th{background:#19324a;color:white}td,th{text-align:left;border-bottom:1px solid #d7e2e3;padding:.45rem .65rem;min-width:80px}
tr:nth-child(even){background:#eef5f5}td:first-child{font-weight:600}
@media(min-width:1050px){body{display:grid;grid-template-columns:252px minmax(0,1fr)}nav{position:sticky;height:100vh;overflow:auto;top:0}}
</style></head><body><nav><strong>FIRELINE / 06</strong>"""
        + parser.toc
        + "</nav><main>"
        + content.replace("<table>", '<div class="scroller"><table>').replace("</table>", "</table></div>")
        + "</main></body></html>"
    )
    for ext, text in [("md", body), ("html", web)]:
        p = R / (TITLE + "." + ext)
        p.write_text(text, encoding="utf8", newline="\n")
        print(p, sha(p))


if __name__ == "__main__":
    generate()
