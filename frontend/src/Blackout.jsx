import React, { useEffect, useMemo, useState } from "react";
import {
  Radio,
  ShieldCheck,
  AlertTriangle,
  Wind,
  Layers,
  Clock3,
  Eye,
  Activity,
  Navigation,
  RefreshCw,
  Play,
  Pause,
  RotateCcw,
  SkipBack,
  SkipForward,
  Info,
} from "lucide-react";
import { api } from "./data";
import { WindArrowLegendIcon } from "./windVectors";

const PLANNER_MODES = [
  {
    id: "fast_v2",
    label: "Tactical · 60 min (v2_candidate_gen_only)",
    policy: "v2_candidate_gen_only",
    horizon_ticks: 6,
    allow_multiperiod: false,
    note: "Official-horizon tactical planner (fixed U1–U6, 0 replenishment, 6 ticks / 60 min).",
  },
  {
    id: "strategic_v2",
    label: "Strategic · 120 min (v2_marginal_expected)",
    policy: "v2_marginal_expected",
    horizon_ticks: 12,
    allow_multiperiod: true,
    note: "Multi-period 12 ticks / 120-min planning horizon — DISTINCT from official +30/+60-min forecast targets.",
  },
  {
    id: "default_compat",
    label: "Compat default (predictive_uncertainty_aware)",
    policy: "predictive_uncertainty_aware",
    horizon_ticks: 6,
    allow_multiperiod: false,
    note: "Retained backend compatibility default (fixed U1–U6, 0 replenishment, 60 min).",
  },
];

const LAYERS = [
  ["affected", "Affected"],
  ["burning", "Burning"],
  ["new3", "New +30m"],
  ["new6", "New +60m"],
  ["uncertainty", "Uncertainty"],
  ["entropy", "Entropy"],
  ["observed", "Observed"],
  ["unobserved", "Unobserved"],
  ["conflicts", "Conflicts"],
];

const pct = (v) => (100 * Number(v || 0)).toFixed(1) + "%";
const num = (v, d = 1) => Number(v || 0).toFixed(d);
const sumGrid = (g) =>
  g ? g.reduce((acc, row) => acc + row.reduce((s, v) => s + v, 0), 0) : 0;

function cellColor(layer, val, isRock) {
  if (isRock) return "#36404d";
  if (layer === "observed") {
    if (val <= 0) return "rgba(15, 25, 38, 0.72)";
    const a = Math.min(0.92, 0.22 + val * 0.14);
    return `rgba(66, 216, 190, ${a.toFixed(2)})`;
  }
  if (layer === "unobserved") {
    // val is time_since_obs_steps (-1 or large when never observed, 0 when fresh)
    if (val == null || val < 0 || val >= 999) return "rgba(105, 122, 148, 0.72)"; // never observed
    if (val === 0) return "rgba(46, 230, 182, 0.35)"; // freshly observed at cutoff
    const a = Math.min(0.75, 0.18 + Math.min(val, 24) * 0.024);
    return `rgba(180, 152, 92, ${a.toFixed(2)})`; // stale
  }
  if (layer === "conflicts") {
    if (val <= 0) return "transparent";
    const a = Math.min(0.95, 0.45 + val * 0.2);
    return `rgba(255, 84, 130, ${a.toFixed(2)})`;
  }
  if (layer === "uncertainty") {
    if (val <= 0.01) return "transparent";
    const a = Math.min(0.92, val * 2.1);
    return `rgba(171, 154, 255, ${a.toFixed(2)})`;
  }
  if (layer === "entropy") {
    if (val <= 0.02) return "transparent";
    const a = Math.min(0.92, val * 0.95);
    return `rgba(116, 192, 255, ${a.toFixed(2)})`;
  }
  if (layer === "new3" || layer === "new6") {
    if (val <= 0.01) return "transparent";
    const a = Math.min(0.92, 0.18 + val * 0.8);
    return layer === "new3"
      ? `rgba(255, 198, 72, ${a.toFixed(2)})`
      : `rgba(255, 136, 40, ${a.toFixed(2)})`;
  }
  if (layer === "burning") {
    if (val <= 0.01) return "transparent";
    const a = Math.min(0.95, 0.2 + val * 0.82);
    return `rgba(255, 62, 36, ${a.toFixed(2)})`;
  }
  if (val <= 0.01) return "transparent";
  const a = Math.min(0.9, 0.16 + val * 0.78);
  return `rgba(244, 102, 50, ${a.toFixed(2)})`;
}

function BlackoutMap({
  terrain,
  state,
  forecast,
  layer,
  baseUnits,
  postUnits,
  assignments,
  selectedCell,
  onSelectCell,
}) {
  const [showGrid, setShowGrid] = useState(false);
  const [showWind, setShowWind] = useState(true);
  const grid = useMemo(() => {
    if (!state || !forecast) return null;
    switch (layer) {
      case "burning":
        return state.burning_now;
      case "new3":
        return forecast.new_affected_3;
      case "new6":
        return forecast.new_affected_6;
      case "uncertainty":
        return forecast.uncertainty_new6_std;
      case "entropy":
        return forecast.entropy_new6;
      case "observed":
        return state.observation_coverage_count;
      case "unobserved":
        return state.time_since_last_obs_steps;
      case "conflicts":
        return state.conflict_count;
      default:
        return state.affected_now;
    }
  }, [state, forecast, layer]);

  if (!grid || !terrain) return null;

  // BLACKOUT uses row 0 = SOUTH (y_m = row * 100), so flip Y (displayRow = 63 - row)
  // to render North-up matching the compass rose and local Cartesian coordinates.
  const toTopPct = (row) => ((63 - row + 0.5) / 64) * 100;
  const toLeftPct = (col) => ((col + 0.5) / 64) * 100;

  const rects = [];
  for (let row = 0; row < 64; row++) {
    const dy = 63 - row;
    for (let col = 0; col < 64; col++) {
      const isRock = !terrain.burnable[row][col];
      const val = grid[row][col];
      const fill = cellColor(layer, val, isRock);
      if (fill === "transparent") continue;
      rects.push(
        <rect
          key={row * 64 + col}
          x={col}
          y={dy}
          width="1.02"
          height="1.02"
          fill={fill}
        />,
      );
    }
  }

  const targetCoords = Object.entries(assignments || {}).map(
    ([unitId, cellId]) => {
      const idx = Number(String(cellId).slice(1));
      return { unitId, cellId, row: Math.floor(idx / 64), col: idx % 64 };
    },
  );

  // Use baseUnits (origin) for route start so arrows never collapse to zero length!
  const unitsToDraw = baseUnits || [];
  const windVectors = state.wind_vectors || [];

  const layerLegend = {
    affected: ["Inferred affected P(A)", "#f46632"],
    burning: ["Inferred burning P(B)", "#ff3e24"],
    new3: ["Predicted new +30 min", "#ffc648"],
    new6: ["Predicted new +60 min", "#ff8828"],
    uncertainty: ["Forecast std (new 60m)", "#ab9aff"],
    entropy: ["Forecast entropy (bits)", "#74c0ff"],
    observed: ["Observed sensor hits", "#42d8be"],
    unobserved: ["Never observed / stale (not confirmed safe)", "#697a94"],
    conflicts: ["Conflicting measurements", "#ff5482"],
  }[layer];

  return (
    <div className="map bo-map">
      <div className="bo-stage">
        <div
          className="land bo-land"
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const col = Math.floor(((e.clientX - rect.left) * 64) / rect.width);
            const dy = Math.floor(((e.clientY - rect.top) * 64) / rect.height);
            const row = 63 - dy;
            if (row >= 0 && row < 64 && col >= 0 && col < 64)
              onSelectCell([row, col]);
          }}
        >
          <svg viewBox="0 0 64 64" width="100%" height="100%">
            <rect width="64" height="64" fill="#101d28" />
            {rects}
            {showGrid && (
              <>
                <defs>
                  <pattern
                    width="1"
                    height="1"
                    id="bo-grid"
                    patternUnits="userSpaceOnUse"
                  >
                    <path
                      d="M0 1V0H1"
                      stroke="white"
                      fill="none"
                      opacity=".22"
                      strokeWidth=".05"
                    />
                  </pattern>
                </defs>
                <rect width="64" height="64" fill="url(#bo-grid)" />
              </>
            )}

            {/* Directional wind arrows in BLACKOUT Cartesian coords (+u East = +x, +v North = -y) */}
            {showWind &&
              windVectors.map((w, idx) => {
                const x0 = w.col + 0.5;
                const y0 = 63 - w.row + 0.5;
                const spd = Math.max(0.1, w.speed_ms);
                const len = Math.min(5.2, Math.max(2.0, spd * 0.45));
                const ux = w.u_ms / spd;
                const uy = -w.v_ms / spd; // flip North (+v) to SVG up (-y)
                const x1 = x0 + ux * len;
                const y1 = y0 + uy * len;
                const ang = (Math.atan2(uy, ux) * 180) / Math.PI;
                return (
                  <g key={`wind-${idx}`} className="bo-wind-arrow">
                    <title>{`Wind ${w.speed_ms} m/s · FROM ${w.from_deg}° → TO ${w.to_deg}°`}</title>
                    <line
                      x1={x0}
                      y1={y0}
                      x2={x1}
                      y2={y1}
                      stroke="#7fd4ff"
                      strokeWidth="0.42"
                      strokeLinecap="round"
                      opacity="0.92"
                    />
                    <path
                      d="M-1.55,-0.82 L0.15,0 L-1.55,0.82 L-1.08,0 Z"
                      fill="#7fd4ff"
                      stroke="#09111c"
                      strokeWidth="0.16"
                      strokeLinejoin="round"
                      transform={`translate(${x1.toFixed(2)}, ${y1.toFixed(2)}) rotate(${ang.toFixed(1)})`}
                    />
                  </g>
                );
              })}

            {/* Planned routes from base origin -> assigned target */}
            {targetCoords.map((t) => {
              const u = unitsToDraw.find((x) => x.unit_id === t.unitId);
              if (!u) return null;
              return (
                <line
                  key={"route-" + t.unitId}
                  x1={u.col + 0.5}
                  y1={63 - u.row + 0.5}
                  x2={t.col + 0.5}
                  y2={63 - t.row + 0.5}
                  stroke="#6ae7d6"
                  strokeWidth="0.34"
                  strokeDasharray="0.9 0.55"
                  opacity="0.92"
                />
              );
            })}

            {selectedCell && (
              <rect
                x={selectedCell[1]}
                y={63 - selectedCell[0]}
                width="1"
                height="1"
                fill="none"
                stroke="white"
                strokeWidth="0.22"
              />
            )}
          </svg>

          {/* Official U1–U6 starting positions */}
          {unitsToDraw.map((u) => {
            const post = postUnits?.find((p) => p.unit_id === u.unit_id);
            const cap = post ? `${post.remaining_capacity}/${post.capacity_cells}` : `${u.remaining_capacity}/${u.capacity_cells}`;
            return (
              <span
                key={u.unit_id}
                className="unit bo-unit"
                title={`${u.unit_id} start ${u.start_cell} (R${u.row} C${u.col}) · Cap ${cap} (0 refill)`}
                style={{
                  left: toLeftPct(u.col) + "%",
                  top: toTopPct(u.row) + "%",
                }}
              >
                {u.unit_id.replace("U", "")}
              </span>
            );
          })}

          {/* Counterfactual planned/executed intervention target markers */}
          {targetCoords.map((t) => (
            <span
              key={"tgt-" + t.unitId}
              className="bo-target"
              title={`Simulated target ${t.cellId} (R${t.row} C${t.col}) for ${t.unitId}`}
              style={{
                left: toLeftPct(t.col) + "%",
                top: toTopPct(t.row) + "%",
              }}
            />
          ))}
        </div>
      </div>

      <div className="layer bo-layer-btns">
        <button onClick={() => setShowWind((v) => !v)} aria-pressed={showWind}>
          <Wind size={14} />
          {showWind ? "Hide wind" : "Show wind"}
        </button>
        <button onClick={() => setShowGrid(!showGrid)} aria-pressed={showGrid}>
          <Layers size={14} />
          {showGrid ? "Hide grid" : "Show grid"}
        </button>
      </div>

      {selectedCell && (
        <button className="cell" onClick={() => onSelectCell(null)}>
          C{String(selectedCell[0] * 64 + selectedCell[1]).padStart(4, "0")} (R
          {selectedCell[0]} C{selectedCell[1]}) ·{" "}
          {Math.round(terrain.elevation_m[selectedCell[0]][selectedCell[1]])}m{" "}
          {terrain.land_cover[selectedCell[0]][selectedCell[1]]} · P(aff){" "}
          {pct(state.affected_now[selectedCell[0]][selectedCell[1]])} · P(new6){" "}
          {pct(forecast.new_affected_6[selectedCell[0]][selectedCell[1]])} · obs{" "}
          {state.observation_coverage_count[selectedCell[0]][selectedCell[1]]} ·
          conf {state.conflict_count[selectedCell[0]][selectedCell[1]]} ×
        </button>
      )}

      <div className="legend">
        <span>
          <i style={{ background: layerLegend[1] }} />
          {layerLegend[0]}
        </span>
        <span>
          <i style={{ background: "#36404d" }} />
          Rock
        </span>
        <span>
          <i style={{ background: "#153f79" }} />
          U1–U6 origin
        </span>
        {showWind && windVectors.length > 0 && (
          <span>
            <WindArrowLegendIcon color="#7fd4ff" />
            Wind (blowing toward)
          </span>
        )}
        {targetCoords.length > 0 && (
          <span>
            <i style={{ background: "#6ae7d6" }} />
            Simulated target
          </span>
        )}
      </div>

      <div className="scale bo-scale">
        <Navigation size={14} fill="white" style={{ transform: "rotate(-45deg)" }} />{" "}
        N · row 0 = S <span>6.4 km</span>
      </div>
    </div>
  );
}

export default function Blackout({ online }) {
  const [profiles, setProfiles] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [terrain, setTerrain] = useState(null);
  const [baseUnits, setBaseUnits] = useState([]);
  const [scenarioId, setScenarioId] = useState("CAL01");
  const [cutoff, setCutoff] = useState(42);
  const [layer, setLayer] = useState("affected");
  const [plannerId, setPlannerId] = useState("fast_v2");
  const [stateData, setStateData] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [diagData, setDiagData] = useState(null);
  const [plan, setPlan] = useState(null);
  const [selectedCell, setSelectedCell] = useState(null);
  const [loading, setLoading] = useState(false);
  const [planning, setPlanning] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!online) return;
    let active = true;
    Promise.all([
      api("blackout/release-profiles"),
      api("blackout/scenarios"),
      api("blackout/terrain"),
      api("blackout/resources"),
    ])
      .then(([rp, sc, ter, res]) => {
        if (!active) return;
        setProfiles(rp);
        setScenarios(sc.scenarios || []);
        setTerrain(ter);
        setBaseUnits(res.units || []);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [online]);

  useEffect(() => {
    if (!online) return;
    let active = true;
    setLoading(true);
    setError("");
    setPlan(null);
    setSelectedCell(null);
    setStateData(null);
    setForecastData(null);
    setDiagData(null);
    (async () => {
      try {
        const st = await api(`blackout/state/${scenarioId}/${cutoff}`);
        if (!active) return;
        const fc = await api(`blackout/forecast/${scenarioId}/${cutoff}`);
        if (!active) return;
        const dg = await api(`blackout/diagnostics/${scenarioId}/${cutoff}`);
        if (!active) return;
        setStateData(st);
        setForecastData(fc);
        setDiagData(dg);
      } catch (e) {
        if (active) setError(e.message);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [online, scenarioId, cutoff]);

  const currentScen = scenarios.find((s) => s.scenario_id === scenarioId);
  const checkpoints = currentScen?.checkpoints || [18, 30, 42, 54, 66];
  const ckIdx = Math.max(0, checkpoints.indexOf(cutoff));

  // Causal checkpoint playback strictly across actual checkpoints (no invented intermediate frames)
  useEffect(() => {
    if (!playing || loading) return;
    const id = setTimeout(() => {
      if (ckIdx >= checkpoints.length - 1) {
        setPlaying(false);
        return;
      }
      setCutoff(checkpoints[ckIdx + 1]);
    }, 1600);
    return () => clearTimeout(id);
  }, [playing, loading, ckIdx, checkpoints]);

  async function runPlan() {
    const mode = PLANNER_MODES.find((m) => m.id === plannerId) || PLANNER_MODES[0];
    setPlanning(true);
    setError("");
    try {
      const resp = await api("blackout/contain/plan", {
        scenario_id: scenarioId,
        cutoff_step: cutoff,
        policy: mode.policy,
        horizon_ticks: mode.horizon_ticks,
        allow_multiperiod: mode.allow_multiperiod,
      });
      setPlan(resp);
    } catch (e) {
      setError(e.message);
    } finally {
      setPlanning(false);
    }
  }

  if (!online) {
    return (
      <article className="panel ct-offline-card" role="alert">
        <h2><Radio size={18} /> BLACKOUT live backend required</h2>
        <div className="ct-offline-grid">
          <div>
            <small>Unavailable</small>
            <span>Causal Bayesian assimilation, uncertainty forecasts, wind-shift diagnostics, and fixed-6 containment plans.</span>
          </div>
          <div>
            <small>Why</small>
            <span>Local FastAPI server is not reachable. No mock blind predictions are substituted.</span>
          </div>
          <div>
            <small>Next step</small>
            <span>Start the offline FastAPI backend, then refresh or reconnect via Settings.</span>
          </div>
        </div>
        <code className="ct-offline-cmd">py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000</code>
      </article>
    );
  }

  const postUnits = plan?.unit_states_after || null;
  const displayUnits = postUnits || baseUnits;
  const assimDiag = diagData?.assimilation_diagnostics || {};
  const sensorRel = diagData?.sensor_reliability || {};
  const sensorDiag = diagData?.sensor_diagnostics || {};
  const windShifts = diagData?.detected_wind_shifts || [];
  const windSum = stateData?.wind_summary || null;
  const plannerMode =
    PLANNER_MODES.find((m) => m.id === plannerId) || PLANNER_MODES[0];
  const calMetrics =
    profiles?.profiles?.mission_calibrated_blackout?.forecasting?.cal01_metrics || null;

  const eBurn = sumGrid(stateData?.burning_now);
  const eAff = sumGrid(stateData?.affected_now);
  const eNew3 = sumGrid(forecastData?.new_affected_3);
  const eNew6 = sumGrid(forecastData?.new_affected_6);
  const conflicts = sumGrid(stateData?.conflict_count);

  const obsPct =
    stateData?.burnable_total_cells > 0
      ? (100 * stateData.burnable_observed_cells) / stateData.burnable_total_cells
      : null;

  return (
    <>
      <section className="bo-badges" aria-label="Execution profile badges">
        <span className="bo-badge accent">
          Profile: {stateData?.execution_profile || profiles?.selected_blackout_profile || "mission_calibrated_blackout"}
        </span>
        <span className="bo-badge">
          Model: {stateData?.model_id || "phase1_F_full_uncertainty"}
        </span>
        <span className="bo-badge">
          Scenario type: {scenarioId === "CAL01" ? "Calibration (dev)" : "Blind (hidden labels)"}
        </span>
        <span className="bo-badge">
          Resources: {plan?.resource_semantics || "fixed_official_U1_U6_no_replenishment"}
        </span>
      </section>

      <div className="bo-toolbar">
        <div className="tabs" role="group" aria-label="BLACKOUT scenario">
          {["CAL01", "BLIND01", "BLIND02"].map((sc) => (
            <button
              key={sc}
              className={scenarioId === sc ? "active" : ""}
              onClick={() => {
                setPlaying(false);
                setScenarioId(sc);
              }}
            >
              {sc} {sc === "CAL01" ? "(cal)" : "(blind)"}
            </button>
          ))}
        </div>

        {/* Causal checkpoint timeline playback */}
        <div className="bo-playback" role="group" aria-label="Checkpoint playback">
          <button
            aria-label="Restart checkpoints"
            onClick={() => {
              setPlaying(false);
              setCutoff(checkpoints[0]);
            }}
          >
            <RotateCcw size={13} />
          </button>
          <button
            aria-label="Previous checkpoint"
            disabled={ckIdx <= 0}
            onClick={() => {
              setPlaying(false);
              setCutoff(checkpoints[Math.max(0, ckIdx - 1)]);
            }}
          >
            <SkipBack size={13} />
          </button>
          <button
            className="bo-play"
            aria-label={playing ? "Pause playback" : "Play checkpoints"}
            onClick={() => {
              if (ckIdx >= checkpoints.length - 1) setCutoff(checkpoints[0]);
              setPlaying((v) => !v);
            }}
          >
            {playing ? <Pause size={13} /> : <Play size={13} />}
          </button>
          <button
            aria-label="Next checkpoint"
            disabled={ckIdx >= checkpoints.length - 1}
            onClick={() => {
              setPlaying(false);
              setCutoff(checkpoints[Math.min(checkpoints.length - 1, ckIdx + 1)]);
            }}
          >
            <SkipForward size={13} />
          </button>
          <div className="tabs" role="group" aria-label="BLACKOUT checkpoint">
            {checkpoints.map((ck) => (
              <button
                key={ck}
                className={cutoff === ck ? "active" : ""}
                onClick={() => {
                  setPlaying(false);
                  setCutoff(ck);
                }}
              >
                ck{ck} ({ck * 10}m)
              </button>
            ))}
          </div>
        </div>
      </div>

      {error && (
        <article className="panel" role="alert">
          {error}
        </article>
      )}

      <section className="metrics">
        <article className="metric red">
          <small>
            <Radio size={16} />
            E[burning now]
          </small>
          <strong>
            {stateData ? num(eBurn, 1) : "—"} <em>cells</em>
          </strong>
          <small className="note">Inferred posterior (not observed)</small>
        </article>
        <article className="metric orange">
          <small>
            <Eye size={16} />
            E[affected now]
          </small>
          <strong>
            {stateData ? num(eAff, 1) : "—"} <em>cells</em>
          </strong>
          <small className="note">
            {obsPct != null
              ? `${stateData.burnable_observed_cells}/${stateData.burnable_total_cells} burnable observed (${obsPct.toFixed(1)}%)`
              : "Cumulative posterior"}
          </small>
        </article>
        <article className="metric teal">
          <small>
            <Clock3 size={16} />
            E[new spread]
          </small>
          <strong className="bo-spread-val">
            {forecastData ? (
              <>
                <span>{num(eNew3, 1)} <em>+30m</em></span>
                <span className="bo-sep">/</span>
                <span>{num(eNew6, 1)} <em>+60m</em></span>
              </>
            ) : "—"}
          </strong>
          <small className="note">Expected new cells (official horizons)</small>
        </article>
        <article className="metric purple">
          <small>
            <AlertTriangle size={16} />
            Sensor conflicts
          </small>
          <strong>
            {stateData ? Math.round(conflicts) : "—"} <em>flags</em>
          </strong>
          <small className="note">
            {assimDiag.n_delayed_used ?? "—"} delayed pkts used causally
          </small>
        </article>
      </section>

      <div className="layout">
        <article className="mapCard bo-map-card">
          <h2 className="bo-card-head">
            <span>
              <Activity size={18} />
              Partial-observability state &amp; forecast
            </span>
            <div className="tabs bo-layer-tabs">
              {LAYERS.map(([key, label]) => (
                <button
                  key={key}
                  className={layer === key ? "active" : ""}
                  onClick={() => setLayer(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </h2>
          {loading && !stateData ? (
            <div className="loading">Running causal assimilation…</div>
          ) : (
            <BlackoutMap
              terrain={terrain}
              state={stateData}
              forecast={forecastData}
              layer={layer}
              baseUnits={baseUnits}
              postUnits={postUnits}
              assignments={plan?.assignments}
              selectedCell={selectedCell}
              onSelectCell={setSelectedCell}
            />
          )}
          <div className="caption bo-caption">
            <span>
              64 × 64 local Cartesian · 100 m · 10-min ticks · row 0 = SOUTH (flipped North-up)
            </span>
            <span className="bo-sem-line">
              <span>Observed ≠ Inferred ≠ Predicted</span>
              <span>·</span>
              <span>Unobserved ≠ Safe</span>
            </span>
          </div>
        </article>

        <div className="bo-right-stack">
          {/* Honest Evaluation Context Card */}
          <article className="panel bo-eval-card">
            <h2>
              <span>
                <Info size={16} />
                Evaluation status
              </span>
              <small>{scenarioId === "CAL01" ? "Calibration ref" : "Blind holdout"}</small>
            </h2>
            {scenarioId === "CAL01" && calMetrics ? (
              <>
                <div className="bo-eval-grid">
                  <div><small>ROC-AUC</small><b>{calMetrics.mean_roc_auc.toFixed(4)}</b></div>
                  <div><small>Brier</small><b>{calMetrics.mean_brier.toFixed(4)}</b></div>
                  <div><small>Log loss</small><b>{calMetrics.mean_log_loss.toFixed(4)}</b></div>
                  <div><small>AP</small><b>{calMetrics.mean_ap.toFixed(4)}</b></div>
                </div>
                <p className="bo-note">
                  Historical <code>CAL01</code> LOCO calibration benchmark (<code>M=128</code>,{" "}
                  <code>F_full_uncertainty</code>). Not a live run score or universal wildfire metric.
                </p>
              </>
            ) : (
              <p className="bo-note">
                <strong>Evaluation unavailable.</strong> <code>{scenarioId}</code> is a blind
                scenario with hidden ground-truth labels. Causal inference only — no accuracy score
                is claimed or displayed.
              </p>
            )}
          </article>

          <article className="panel">
            <h2>
              <span>
                <ShieldCheck size={18} />
                Fixed-6 containment
              </span>
              <small>U1–U6 · 0 refill</small>
            </h2>
            <p className="bo-note" style={{ marginBottom: 8 }}>{plannerMode.note}</p>
            <select
              aria-label="BLACKOUT planner"
              value={plannerId}
              disabled={planning}
              onChange={(e) => {
                setPlannerId(e.target.value);
                setPlan(null);
              }}
              style={{ width: "100%", marginBottom: 10 }}
            >
              {PLANNER_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
            <button
              className="primary"
              disabled={planning || loading}
              onClick={runPlan}
              style={{ width: "100%" }}
            >
              <RefreshCw size={15} />
              {planning ? "Planning…" : "Run simulated plan"}
            </button>

            {plan && (
              <>
                <div className="item">
                  Policy <b>{plan.policy}</b>
                </div>
                <div className="item">
                  Tier <b>{plan.planner_tier}</b>
                </div>
                <div className="item">
                  Violations <b>{plan.constraint_violations}</b>
                </div>
                <div className="item">
                  Solver latency <b>{num(plan.planning_latency_ms, 1)} ms</b>
                </div>
                <div className="item">
                  Assigned targets <b>{Object.keys(plan.assignments || {}).length} / 6 units</b>
                </div>
                <p className="bo-note">
                  Counterfactual U1–U6 plan only; does NOT alter official blind forecast targets or{" "}
                  <code>outputs/blackout/blackout_submission.csv</code>.
                </p>
              </>
            )}
          </article>

          <article className="panel">
            <h2>
              <span>
                <Wind size={18} />
                Causal weather &amp; sensors
              </span>
              <small>
                {windShifts.length} wind shift{windShifts.length === 1 ? "" : "s"}
              </small>
            </h2>
            {windSum && (
              <div className="item">
                Wind @ ck{cutoff}{" "}
                <b>
                  {num(windSum.speed_ms, 1)} m/s from {num(windSum.wind_from_deg, 0)}°
                  {windSum.is_missing_fallback ? " (fallback)" : ""}
                </b>
              </div>
            )}
            <div className="item">
              Thermal avail / valid used{" "}
              <b>
                {assimDiag.n_thermal_available ?? "—"} / {assimDiag.n_thermal_valid_used ?? "—"}
              </b>
            </div>
            <div className="item">
              Delayed packets used <b>{assimDiag.n_delayed_used ?? "—"}</b>
            </div>
            {windShifts.slice(0, 3).map((ws, i) => (
              <div className="item" key={i}>
                Shift @ step {ws.step}{" "}
                <b>
                  {num(ws.angle_change_deg, 1)}° ({num(ws.vector_diff_ms, 1)} m/s)
                </b>
              </div>
            ))}
          </article>
        </div>
      </div>

      {/* Sensor Reliability + Official U1–U6 Fleet Tables */}
      <div className="bo-tables-row">
        <article className="panel details">
          <h2>
            Sensor reliability &amp; packet quality{" "}
            <small>CAL01 empirical weights</small>
          </h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Weight</th>
                  <th>Valid %</th>
                  <th>Delay med/p95</th>
                  <th>Conflicts %</th>
                </tr>
              </thead>
              <tbody>
                {Object.keys(sensorRel).map((src) => {
                  const d = sensorDiag[src] || {};
                  return (
                    <tr key={src}>
                      <td><code>{src}</code></td>
                      <td>{num(sensorRel[src], 3)}</td>
                      <td>{d.valid_fraction != null ? pct(d.valid_fraction) : "—"}</td>
                      <td>{d.delay_median ?? "—"} / {d.delay_p95 ?? "—"} ticks</td>
                      <td>{d.conflict_fraction != null ? pct(d.conflict_fraction) : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </article>

        <article className="panel details">
          <h2>
            Official fleet U1–U6 (0 replenishment){" "}
            <small>{plan ? `After ${plan.policy}` : "Initial mission state"}</small>
          </h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Unit</th>
                  <th>Origin → Target</th>
                  <th>Cap (rem/max)</th>
                  <th>Travel (m)</th>
                  <th>Feasible / Late</th>
                </tr>
              </thead>
              <tbody>
                {displayUnits.map((u) => {
                  const rej = plan?.rejection_diagnostics?.[u.unit_id];
                  const tgt = plan?.assignments?.[u.unit_id];
                  return (
                    <tr key={u.unit_id}>
                      <td><b>{u.unit_id}</b></td>
                      <td><code>{u.start_cell}</code> → <code>{tgt || "idle"}</code></td>
                      <td>{u.remaining_capacity} / {u.capacity_cells}</td>
                      <td>{Math.round(u.travel_m || 0)}</td>
                      <td>{rej ? `${rej.timely_feasible_cells} / ${rej.rejected_late_cells}` : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </article>
      </div>

      {profiles && (
        <article className="panel details">
          <h2>
            Release profile registry{" "}
            <small>GET /api/v1/blackout/release-profiles</small>
          </h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Profile ID</th>
                  <th>Status</th>
                  <th>Separation rule</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(profiles.profiles || {}).map(([pid, info]) => (
                  <tr key={pid}>
                    <td>
                      <code>{pid}</code>
                    </td>
                    <td>{info.status}</td>
                    <td>
                      {pid === "mission_calibrated_blackout"
                        ? "Selected submission (U1–U6 fixed, Phase 1 + Phase 2)"
                        : pid === "generalized_observability"
                          ? "Phase 9.2 zero-BLACKOUT-fitting (never mix with U1–U6)"
                          : pid === "production_core_fireline"
                            ? "Unchanged core PREVENT/REACT/CONTAIN defaults"
                            : "Preserved archives — do not mix as primary"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="bo-note">
            {profiles.disclaimer} Selected submission SHA-256:{" "}
            <code>
              {profiles.profiles?.mission_calibrated_blackout?.submission_artifact?.sha256}
            </code>
          </p>
        </article>
      )}
    </>
  );
}
