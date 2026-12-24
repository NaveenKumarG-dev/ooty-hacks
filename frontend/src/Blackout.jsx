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
} from "lucide-react";
import { api } from "./data";
import submissionUrl from "../../outputs/blackout/blackout_submission.csv?url";

const PLANNER_MODES = [
  {
    id: "fast_v2",
    label: "Fast Demo · v2_candidate_gen_only (6 ticks / 60 min)",
    policy: "v2_candidate_gen_only",
    horizon_ticks: 6,
    allow_multiperiod: false,
    note: "Selected Phase 2 fast containment planner (fixed official U1–U6, 0 replenishment).",
  },
  {
    id: "strategic_v2",
    label: "Strategic Experiment · v2_marginal_expected (12 ticks / 120 min)",
    policy: "v2_marginal_expected",
    horizon_ticks: 12,
    allow_multiperiod: true,
    note: "Optional 120-min multi-period planning experiment — distinct from official 30/60-min forecast targets.",
  },
  {
    id: "default_compat",
    label: "Backend Default Compat · predictive_uncertainty_aware",
    policy: "predictive_uncertainty_aware",
    horizon_ticks: 6,
    allow_multiperiod: false,
    note: "Retained backend default for backward compatibility.",
  },
];

const LAYERS = [
  ["affected", "Reconstructed affected"],
  ["burning", "Reconstructed burning"],
  ["new3", "Forecast +30 min"],
  ["new6", "Forecast +60 min"],
  ["uncertainty", "Uncertainty (std)"],
  ["observed", "Sensor coverage"],
  ["conflicts", "Sensor conflicts"],
];

const pct = (v) => (100 * Number(v || 0)).toFixed(1) + "%";
const num = (v, d = 1) => Number(v || 0).toFixed(d);
const sumGrid = (g) =>
  g ? g.reduce((acc, row) => acc + row.reduce((s, v) => s + v, 0), 0) : 0;

function cellColor(layer, val, isRock) {
  if (isRock) return "#36404d";
  if (layer === "observed") {
    if (val <= 0) return "rgba(18, 31, 46, 0.55)";
    const a = Math.min(0.9, 0.2 + val * 0.14);
    return `rgba(66, 216, 190, ${a.toFixed(2)})`;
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
  units,
  assignments,
  selectedCell,
  onSelectCell,
}) {
  const [showGrid, setShowGrid] = useState(false);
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
      case "observed":
        return state.observation_coverage_count;
      case "conflicts":
        return state.conflict_count;
      default:
        return state.affected_now;
    }
  }, [state, forecast, layer]);

  if (!grid) return null;

  // BLACKOUT uses row 0 = SOUTH (y_m = row * 100), so flip Y (displayRow = 63 - row)
  // to render North-up matching the compass rose and terrain coordinates.
  const toTopPct = (row) => ((63 - row + 0.5) / 64) * 100;
  const toLeftPct = (col) => ((col + 0.5) / 64) * 100;

  const rects = [];
  for (let row = 0; row < 64; row++) {
    const dy = 63 - row;
    for (let col = 0; col < 64; col++) {
      const isRock = terrain && !terrain.burnable[row][col];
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

  const layerLegend = {
    affected: ["Inferred affected P(A)", "#f46632"],
    burning: ["Inferred burning P(B)", "#ff3e24"],
    new3: ["Predicted new +30 min", "#ffc648"],
    new6: ["Predicted new +60 min", "#ff8828"],
    uncertainty: ["Forecast std (new 60m)", "#ab9aff"],
    observed: ["Observed sensor hits", "#42d8be"],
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
          {targetCoords.map((t) => {
            const u = units.find((x) => x.unit_id === t.unitId);
            if (!u) return null;
            return (
              <line
                key={"route-" + t.unitId}
                x1={u.col + 0.5}
                y1={63 - u.row + 0.5}
                x2={t.col + 0.5}
                y2={63 - t.row + 0.5}
                stroke="#6ae7d6"
                strokeWidth="0.28"
                strokeDasharray="0.7 0.5"
                opacity="0.9"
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
              strokeWidth="0.18"
            />
          )}
        </svg>

        {units.map((u) => (
          <span
            key={u.unit_id}
            className="unit bo-unit"
            title={`${u.unit_id} (${u.current_cell || u.start_cell}) · Cap ${u.remaining_capacity}/${u.capacity_cells}`}
            style={{
              left: toLeftPct(u.col) + "%",
              top: toTopPct(u.row) + "%",
            }}
          >
            {u.unit_id.replace("U", "")}
          </span>
        ))}
        {targetCoords.map((t) => (
          <span
            key={"tgt-" + t.unitId}
            className="bo-target"
            title={`Planned target ${t.cellId} for ${t.unitId}`}
            style={{
              left: toLeftPct(t.col) + "%",
              top: toTopPct(t.row) + "%",
            }}
          />
        ))}
        </div>
      </div>

      <div className="layer">
        <button onClick={() => setShowGrid(!showGrid)}>
          <Layers size={15} />
          {showGrid ? "Hide grid" : "Show grid"}
        </button>
      </div>

      {selectedCell && (
        <button className="cell" onClick={() => onSelectCell(null)}>
          C{String(selectedCell[0] * 64 + selectedCell[1]).padStart(4, "0")} (R
          {selectedCell[0]} C{selectedCell[1]}) ·{" "}
          {terrain ? <>{Math.round(terrain.elevation_m[selectedCell[0]][selectedCell[1]])}m{" "}
          {terrain.land_cover[selectedCell[0]][selectedCell[1]]} · P(aff){" "}
          {pct(state.affected_now[selectedCell[0]][selectedCell[1]])} · obs{" "}
          {state.observation_coverage_count[selectedCell[0]][selectedCell[1]]} ·
          conf {state.conflict_count[selectedCell[0]][selectedCell[1]]}</> : pct(grid[selectedCell[0]][selectedCell[1]])} ×
        </button>
      )}

      <div className="legend">
        <span>
          <i style={{ background: layerLegend[1] }} />
          {layerLegend[0]}
        </span>
        {terrain && <><span>
          <i style={{ background: "#36404d" }} />
          Non-burnable rock
        </span>
        <span>
          <i style={{ background: "#153f79" }} />
          Units U1–U6
        </span></>}
        {targetCoords.length > 0 && (
          <span>
            <i style={{ background: "#6ae7d6" }} />
            Simulated intervention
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

// The released CSV contains predictions only. No terrain, sensor data or
// resource assignments can be inferred from it.
function RecordedMission({ reason }) {
  const [csv,setCsv]=useState("");
  const [failed,setFailed]=useState(false);
  const [scenario,setScenario]=useState("BLIND01");
  const [step,setStep]=useState(42);
  const [layer,setLayer]=useState("affected");
  const [cell,setCell]=useState(null);
  useEffect(()=>{
    const controller=new AbortController();
    fetch(submissionUrl,{signal:controller.signal}).then(r=>{
      if(!r.ok) throw Error();
      return r.text();
    }).then(setCsv).catch(()=>{if(!controller.signal.aborted)setFailed(true)});
    return ()=>controller.abort();
  },[]);
  const grids=useMemo(()=>{
    if(!csv)return null;
    const names=["burning_now","affected_now","new_affected_3","new_affected_6"];
    const result=Object.fromEntries(names.map(name=>[name,Array.from({length:64},()=>Array(64))]));
    const cells=new Set();
    for(const line of csv.split(/\r?\n/)){
      if(!line.startsWith(scenario+","+step+","))continue;
      const [,,id,...fields]=line.split(",");
      const idx=Number(id.slice(1));
      if(!/^C\d{4}$/.test(id)||idx>=4096||cells.has(idx)||fields.length!==4||
        fields.some(v=>!v||!Number.isFinite(+v)||+v<0||+v>1))return null;
      cells.add(idx);
      names.forEach((name,i)=>{result[name][Math.floor(idx/64)][idx%64]=Number(fields[i])});
    }
    return cells.size===4096?result:null;
  },[csv,scenario,step]);
  return <section className="mission-recording">
    <article className="panel"><h2>Recorded BLACKOUT predictions</h2>
      <p>{reason} These are the published model estimates. Live planning and sensor diagnostics require the mission inputs.</p>
      <div className="bo-toolbar">
        <select aria-label="Mission scenario" value={scenario} onChange={e=>setScenario(e.target.value)}>
          <option>BLIND01</option><option>BLIND02</option>
        </select>
        <select aria-label="Mission checkpoint" value={step} onChange={e=>setStep(Number(e.target.value))}>
          {[18,30,42,54,66].map(n=><option key={n} value={n}>Checkpoint {n} · {n*10} min</option>)}
        </select>
      </div>
    </article>
    {grids?<div className="layout">
      <article className="mapCard"><h2 className="bo-card-head">Cell probabilities
        <div className="tabs bo-layer-tabs">{LAYERS.slice(0,4).map(([key,name])=><button key={key} className={layer===key?"active":""} onClick={()=>setLayer(key)}>{name}</button>)}</div>
      </h2><BlackoutMap state={grids} forecast={grids} units={[]} layer={layer} selectedCell={cell} onSelectCell={setCell}/></article>
      <article className="panel"><h2>Expected cell counts</h2>
        {["affected_now","burning_now","new_affected_3","new_affected_6"].map((name,i)=><div className="item" key={name}>{LAYERS[i][1]}<b>{num(sumGrid(grids[name]))}</b></div>)}
        <p>Choose a layer and select a cell to inspect its probability. The map faces north. Row zero is the southern edge.</p>
      </article>
    </div>:failed||csv?<p role="alert">Unable to load a complete prediction grid for this checkpoint.</p>:<div className="loading">Opening predictions…</div>}
  </section>;
}

export default function Blackout({online}){
  if(!online || __LOCAL_MISSION_MISSING__) return <RecordedMission reason={online?"The local BLACKOUT dataset is missing.":"The API is disconnected."}/>;
  return <LiveMission/>;
}

function LiveMission() {
  const [setupError,setSetupError]=useState("");
  const [profiles, setProfiles] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [terrain, setTerrain] = useState(null);
  const [baseUnits, setBaseUnits] = useState([]);
  const [scenarioId, setScenarioId] = useState("BLIND01");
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
  const [error, setError] = useState("");

  useEffect(() => {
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
        if (active) setSetupError(e.message);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!terrain) return;
    let active = true;
    setLoading(true);
    setError("");
    setPlan(null);
    setSelectedCell(null);
    setStateData(null);
    setForecastData(null);
    setDiagData(null);
    // Load sequentially so first request warms the backend checkpoint cache cleanly.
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
  }, [terrain, scenarioId, cutoff]);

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

  if(setupError) return <RecordedMission reason={"Mission API unavailable. "+setupError}/>;
  if(!terrain)return <div className="loading">Loading mission inputs…</div>;

  const activeUnits = plan?.unit_states_after || baseUnits;
  const currentScen = scenarios.find((s) => s.scenario_id === scenarioId);
  const checkpoints = currentScen?.checkpoints || [18, 30, 42, 54, 66];
  const assimDiag = diagData?.assimilation_diagnostics || {};
  const windShifts = diagData?.detected_wind_shifts || [];
  const plannerMode =
    PLANNER_MODES.find((m) => m.id === plannerId) || PLANNER_MODES[0];

  const eBurn = sumGrid(stateData?.burning_now);
  const eAff = sumGrid(stateData?.affected_now);
  const eNew3 = sumGrid(forecastData?.new_affected_3);
  const eNew6 = sumGrid(forecastData?.new_affected_6);
  const conflicts = sumGrid(stateData?.conflict_count);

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
          Planner tier: {plan?.planner_tier || (plannerId === "fast_v2" ? "fast_containment" : plannerId === "strategic_v2" ? "strategic_planning" : "default_compat")}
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
              disabled={planning}
              className={scenarioId === sc ? "active" : ""}
              onClick={() => setScenarioId(sc)}
            >
              {sc} {sc === "CAL01" ? "(cal)" : "(blind)"}
            </button>
          ))}
        </div>
        <div className="tabs" role="group" aria-label="BLACKOUT checkpoint">
          {checkpoints.map((ck) => (
            <button
              key={ck}
              disabled={planning}
              className={cutoff === ck ? "active" : ""}
              onClick={() => setCutoff(ck)}
            >
              ck{ck} ({ck * 10}m)
            </button>
          ))}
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
          <small className="note">Inferred (not observed)</small>
        </article>
        <article className="metric orange">
          <small>
            <Eye size={16} />
            E[affected now]
          </small>
          <strong>
            {stateData ? num(eAff, 1) : "—"} <em>cells</em>
          </strong>
          <small className="note">Cumulative posterior</small>
        </article>
        <article className="metric teal">
          <small>
            <Clock3 size={16} />
            E[new spread]
          </small>
          <strong>
            {forecastData ? `${num(eNew3, 1)} / ${num(eNew6, 1)}` : "—"}
          </strong>
          <small className="note">Official +30m / +60m targets</small>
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
        <article className="mapCard">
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
              units={activeUnits}
              assignments={plan?.assignments}
              selectedCell={selectedCell}
              onSelectCell={setSelectedCell}
            />
          )}
          <div className="caption">
            <span>
              64 × 64 · 100 m · 10-min ticks · row 0 = SOUTH (flipped North-up)
            </span>
            <span>
              Reconstructed probabilities ≠ confirmed observations
            </span>
          </div>
        </article>

        <div className="stack">
          <article className="panel">
            <h2>
              <span>
                <ShieldCheck size={18} />
                Fixed-6 containment
              </span>
              <small>U1–U6 · 0 refill</small>
            </h2>
            <p>{plannerMode.note}</p>
            <select
              aria-label="BLACKOUT planner"
              value={plannerId}
              disabled={planning}
              onChange={(e) => {
                setPlannerId(e.target.value);
                setPlan(null);
              }}
              style={{ width: "100%", marginBottom: 12 }}
            >
              {PLANNER_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
            <button
              className="primary"
              disabled={planning || loading || !stateData}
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
                  Constraint violations{" "}
                  <b>{plan.constraint_violations}</b>
                </div>
                <div className="item">
                  Solver latency{" "}
                  <b>{num(plan.planning_latency_ms, 1)} ms</b>
                </div>
                {Object.entries(plan.assignments || {}).map(([uid, cid]) => (
                  <div className="item" key={uid}>
                    {uid} → target <b>{cid}</b>
                  </div>
                ))}
                <p className="bo-note">
                  Simulated counterfactual plan only; does NOT alter official
                  blind forecast targets.
                </p>
              </>
            )}
          </article>

          <article className="panel">
            <h2>
              <span>
                <Wind size={18} />
                Causal diagnostics
              </span>
              <small>
                {windShifts.length} wind shift{windShifts.length === 1 ? "" : "s"}
              </small>
            </h2>
            <div className="item">
              Thermal available{" "}
              <b>{assimDiag.n_thermal_available ?? "—"}</b>
            </div>
            <div className="item">
              Thermal valid used{" "}
              <b>{assimDiag.n_thermal_valid_used ?? "—"}</b>
            </div>
            <div className="item">
              Delayed packets used{" "}
              <b>{assimDiag.n_delayed_used ?? "—"}</b>
            </div>
            {windShifts.map((ws, i) => (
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
