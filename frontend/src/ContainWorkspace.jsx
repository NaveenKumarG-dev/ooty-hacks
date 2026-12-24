import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Crosshair,
  Flame,
  Info,
  Pause,
  Play,
  RotateCcw,
  Satellite,
  Settings2,
  ShieldCheck,
  SkipBack,
  SkipForward,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { api } from "./data";
import ContainMaps from "./ContainMaps";
import { CONTAIN_COLORS, RESOURCE_META, ResourceIcon } from "./containVisuals";

const fmt = (n, d = 2) => (n == null || !Number.isFinite(Number(n)) ? "—" : Number(n).toFixed(d));
const pctFmt = (n) => (n == null || !Number.isFinite(Number(n)) ? "N/A" : `${Number(n).toFixed(1)}%`);

const ENGINE_LABELS = {
  aniso: "Anisotropic CA",
  grouped: "Grouped Rothermel",
};
const STRATEGY_LABELS = {
  rolling: "Rolling-horizon MILP",
  none: "No intervention",
  greedy: "Greedy dispatch",
  constrained: "Constrained planner",
};
const FLEET_LABELS = [
  ["limited", "Limited"],
  ["standard", "Standard"],
  ["expanded", "Expanded"],
  ["no_intervention", "None"],
  ["custom", "Custom"],
];

function DualTrajectoryChart({ frames, currentStep, onSeek }) {
  if (!frames?.length) return null;
  const W = 340;
  const H = 148;
  const P = { l: 36, r: 10, t: 12, b: 22 };
  const iw = W - P.l - P.r;
  const ih = H - P.t - P.b;
  const maxStep = Math.max(1, frames.length - 1);
  const maxArea = Math.max(
    0.05,
    ...frames.map((f) => Math.max(f.uncontrolled_area_km2, f.controlled_area_km2)),
  );
  const x = (i) => P.l + (i / maxStep) * iw;
  const y = (v) => P.t + ih - (v / maxArea) * ih;
  const uncPath = frames.map((f, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(f.uncontrolled_area_km2).toFixed(1)}`).join(" ");
  const ctrlPath = frames.map((f, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(f.controlled_area_km2).toFixed(1)}`).join(" ");

  return (
    <div className="ct-chart-box">
      <div className="ct-chart-head">
        <span>Affected area progression (km²)</span>
        <span className="ct-chart-leg">
          <em><i style={{ background: CONTAIN_COLORS.activeFire }} /> Uncontrolled</em>
          <em><i style={{ background: CONTAIN_COLORS.avoided }} /> Controlled</em>
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="ct-svg-chart"
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const frac = (e.clientX - rect.left - (P.l / W) * rect.width) / ((iw / W) * rect.width);
          onSeek?.(Math.round(Math.max(0, Math.min(1, frac)) * maxStep));
        }}
      >
        {[0, 0.5, 1].map((t) => {
          const yy = P.t + ih - t * ih;
          return (
            <g key={t}>
              <line x1={P.l} y1={yy} x2={W - P.r} y2={yy} stroke="#233447" strokeWidth="1" />
              <text x={P.l - 5} y={yy + 3} textAnchor="end" fill="#8ea1b8" fontSize="9.5">
                {(t * maxArea).toFixed(2)}
              </text>
            </g>
          );
        })}
        <path d={uncPath} fill="none" stroke={CONTAIN_COLORS.activeFire} strokeWidth="2.2" />
        <path d={ctrlPath} fill="none" stroke={CONTAIN_COLORS.avoided} strokeWidth="2.2" />
        <line
          x1={x(currentStep)}
          y1={P.t}
          x2={x(currentStep)}
          y2={P.t + ih}
          stroke="#ff804a"
          strokeWidth="1.2"
          strokeDasharray="3 2"
        />
        <circle cx={x(currentStep)} cy={y(frames[currentStep].uncontrolled_area_km2)} r="3.4" fill={CONTAIN_COLORS.activeFire} />
        <circle cx={x(currentStep)} cy={y(frames[currentStep].controlled_area_km2)} r="3.4" fill={CONTAIN_COLORS.avoided} />
        <text x={P.l} y={H - 5} fill="#8ea1b8" fontSize="9.5">t0</text>
        <text x={W / 2} y={H - 5} textAnchor="middle" fill="#8ea1b8" fontSize="9.5">
          +{(maxStep * 10 / 120).toFixed(1)}h
        </text>
        <text x={W - P.r} y={H - 5} textAnchor="end" fill="#8ea1b8" fontSize="9.5">
          +{(maxStep * 10 / 60).toFixed(1)}h
        </text>
      </svg>
    </div>
  );
}

function AvoidedAreaChart({ frames, currentStep, onSeek }) {
  if (!frames?.length) return null;
  const W = 340;
  const H = 120;
  const P = { l: 36, r: 10, t: 10, b: 20 };
  const iw = W - P.l - P.r;
  const ih = H - P.t - P.b;
  const maxStep = Math.max(1, frames.length - 1);
  const vals = frames.map((f) => f.net_avoided_area_km2);
  const minV = Math.min(0, ...vals);
  const maxV = Math.max(0.02, ...vals);
  const span = Math.max(0.02, maxV - minV);
  const x = (i) => P.l + (i / maxStep) * iw;
  const y = (v) => P.t + ih - ((v - minV) / span) * ih;
  const y0 = y(0);
  const d = frames.map((f, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(f.net_avoided_area_km2).toFixed(1)}`).join(" ");
  const hasNeg = minV < -1e-6;
  const strokeCol = vals[currentStep] < 0 ? CONTAIN_COLORS.worse : CONTAIN_COLORS.avoided;

  return (
    <div className="ct-chart-box">
      <div className="ct-chart-head">
        <span>Net simulated avoided area (km²)</span>
        <span className="ct-chart-val" style={{ color: strokeCol }}>
          {vals[currentStep] >= 0 ? "+" : ""}{vals[currentStep].toFixed(2)} km²
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="ct-svg-chart"
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const frac = (e.clientX - rect.left - (P.l / W) * rect.width) / ((iw / W) * rect.width);
          onSeek?.(Math.round(Math.max(0, Math.min(1, frac)) * maxStep));
        }}
      >
        <line x1={P.l} y1={y0} x2={W - P.r} y2={y0} stroke="#44586f" strokeWidth="1" strokeDasharray="3 2" />
        <text x={P.l - 5} y={y(maxV) + 3} textAnchor="end" fill="#8ea1b8" fontSize="9.5">{maxV.toFixed(2)}</text>
        <text x={P.l - 5} y={y0 + 3} textAnchor="end" fill="#8ea1b8" fontSize="9.5">0</text>
        {hasNeg && <text x={P.l - 5} y={y(minV) + 3} textAnchor="end" fill={CONTAIN_COLORS.worse} fontSize="9.5">{minV.toFixed(2)}</text>}
        <path d={d} fill="none" stroke={strokeCol} strokeWidth="2.2" />
        <line x1={x(currentStep)} y1={P.t} x2={x(currentStep)} y2={P.t + ih} stroke="#ff804a" strokeWidth="1.2" strokeDasharray="3 2" />
        <circle cx={x(currentStep)} cy={y(vals[currentStep])} r="3.4" fill={strokeCol} />
        <text x={P.l} y={H - 5} fill="#8ea1b8" fontSize="9.5">t0</text>
        <text x={W - P.r} y={H - 5} textAnchor="end" fill="#8ea1b8" fontSize="9.5">+{(maxStep * 10 / 60).toFixed(1)}h</text>
      </svg>
    </div>
  );
}

export default function ContainWorkspace({ online, handover, onClearHandover }) {
  const [caps, setCaps] = useState(null);
  const [synthList, setSynthList] = useState([]);
  const [histList, setHistList] = useState([]);
  const [sourceMode, setSourceMode] = useState(handover?.handover_id ? "handover" : "synthetic"); // handover | historical | synthetic
  const [advOpen, setAdvOpen] = useState(false);

  const [scenario, setScenario] = useState(null);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [scenarioErr, setScenarioErr] = useState("");

  // Resource & optimizer config
  const [fleet, setFleet] = useState({ preset: "standard", units: [], depot: { control_line: 12, water: 8000, retardant: 4000 } });
  const [validation, setValidation] = useState(null);
  const [strategy, setStrategy] = useState("rolling");
  const [engine, setEngine] = useState("aniso");
  const [horizonTicks, setHorizonTicks] = useState(72);
  const [seed, setSeed] = useState(2026);
  const [plannerAdv, setPlannerAdv] = useState({
    interval_ticks: 6,
    preview_ticks: 18,
    safety_margin_ticks: 1,
    top_candidates: 18,
    dispatch_budget_ticks: 220,
    solver_timeout_s: 0.3,
    withdrawal_ticks: 24,
  });
  const [showDepotAdv, setShowDepotAdv] = useState(false);
  const [expandedUnitId, setExpandedUnitId] = useState(null);

  // Map deployment mode
  const [deployMode, setDeployMode] = useState(false);
  const [deployKind, setDeployKind] = useState("engine");
  const [deployMsg, setDeployMsg] = useState("");
  const [basemap, setBasemap] = useState("satellite");
  const [selectedAgentId, setSelectedAgentId] = useState(null);

  // Execution lifecycle
  const [runStatus, setRunStatus] = useState(null);
  const [runResult, setRunResult] = useState(null);
  const [runErr, setRunErr] = useState("");
  const wsRef = useRef(null);
  const pollRef = useRef(null);
  const runGenRef = useRef(0);

  // Timeline
  const [currentStep, setCurrentStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);

  // Tabs
  const [tab, setTab] = useState("resources");
  const [assignFilter, setAssignFilter] = useState("all");
  const sideBodyRef = useRef(null);

  useEffect(() => {
    if (sideBodyRef.current) sideBodyRef.current.scrollTop = 0;
  }, [tab, runResult?.run_id]);

  // Sync source selector when arriving with a handover
  useEffect(() => {
    if (handover?.handover_id) setSourceMode("handover");
  }, [handover?.handover_id]);

  // Load capabilities + scenario catalogues
  useEffect(() => {
    if (!online) return;
    let active = true;
    Promise.all([
      api("contain/interactive/capabilities"),
      api("contain/interactive/scenarios/synthetic"),
      api("react/historical/incidents?eligible_only=true&page_size=25").catch(() => ({ items: [] })),
    ])
      .then(([c, s, h]) => {
        if (!active) return;
        setCaps(c);
        setSynthList(s.items || []);
        setHistList(h.items || []);
      })
      .catch((e) => {
        if (active) setScenarioErr(e.message);
      });
    return () => { active = false; };
  }, [online]);

  const applyScenario = useCallback((sc) => {
    setScenario(sc);
    setFleet(sc.default_fleet || { preset: "standard", units: [], depot: { control_line: 12, water: 8000, retardant: 4000 } });
    setValidation(sc.default_fleet_validation || null);
    setRunResult(null);
    setRunStatus(null);
    setRunErr("");
    setDeployMsg("");
    setDeployMode(false);
    setPlaying(false);
    setCurrentStep(0);
    setSelectedAgentId(null);
    setTab("resources");
  }, []);

  // Auto-load imported handover or default synthetic scenario once
  useEffect(() => {
    if (!online) return;
    let active = true;
    const init = async () => {
      setScenarioLoading(true);
      setScenarioErr("");
      try {
        if (handover?.handover_id) {
          const sc = await api("contain/interactive/scenarios/import-handover", {
            handover_id: handover.handover_id,
          });
          if (active) {
            setSourceMode("handover");
            applyScenario(sc);
          }
          return;
        }
        if (!scenario) {
          const sc = await api("contain/interactive/scenarios/synthetic", { name: "wind" });
          if (active) {
            setSourceMode("synthetic");
            applyScenario(sc);
          }
        }
      } catch (e) {
        if (active) {
          setScenarioErr(
            handover?.handover_id
              ? `Handover '${handover.handover_id}' could not be loaded (${e.message}). Re-run REACT or choose another source.`
              : e.message,
          );
        }
      } finally {
        if (active) setScenarioLoading(false);
      }
    };
    init();
    return () => { active = false; };
  }, [online, handover?.handover_id]);

  // Debounced resource validation
  useEffect(() => {
    if (!online || !scenario?.scenario_ref) return;
    const t = setTimeout(async () => {
      try {
        const v = await api(`contain/interactive/scenarios/${scenario.scenario_ref}/resources/validate`, { fleet });
        setValidation(v);
      } catch (e) {
        setDeployMsg(e.message);
      }
    }, 180);
    return () => clearTimeout(t);
  }, [online, scenario?.scenario_ref, fleet]);

  useEffect(() => {
    return () => {
      wsRef.current?.close();
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  // Discrete playback timer (zero API JSON calls)
  const maxStep = Math.max(0, (runResult?.frames_metrics?.length || 1) - 1);
  useEffect(() => {
    if (!playing || !runResult) return;
    const ms = Math.max(60, Math.round(360 / speed));
    const id = setInterval(() => {
      setCurrentStep((s) => {
        if (s >= maxStep) {
          setPlaying(false);
          return s;
        }
        return s + 1;
      });
    }, ms);
    return () => clearInterval(id);
  }, [playing, speed, maxStep, runResult]);

  const loadSynthetic = async (name) => {
    setScenarioLoading(true);
    setScenarioErr("");
    try {
      const sc = await api("contain/interactive/scenarios/synthetic", { name });
      onClearHandover?.();
      setSourceMode("synthetic");
      applyScenario(sc);
    } catch (e) {
      setScenarioErr(e.message);
    } finally {
      setScenarioLoading(false);
    }
  };

  const loadHistorical = async (incidentId) => {
    if (!incidentId) return;
    setScenarioLoading(true);
    setScenarioErr("");
    try {
      const sc = await api("contain/interactive/scenarios/historical", {
        incident_id: incidentId,
        checkpoint_index: 0,
      });
      onClearHandover?.();
      setSourceMode("historical");
      applyScenario(sc);
    } catch (e) {
      setScenarioErr(e.message);
    } finally {
      setScenarioLoading(false);
    }
  };

  const applyPreset = async (presetId) => {
    if (!scenario?.scenario_ref) return;
    setDeployMsg("");
    try {
      if (presetId === "custom") {
        setFleet((prev) => ({ ...prev, preset: "custom" }));
        return;
      }
      const res = await api(`contain/interactive/scenarios/${scenario.scenario_ref}/resources/auto-place`, {
        preset: presetId,
      });
      setFleet(res.fleet);
      setValidation(res.validation);
      setRunResult(null);
      if (presetId === "no_intervention") setStrategy("none");
      else if (strategy === "none") setStrategy("rolling");
    } catch (e) {
      setDeployMsg(e.message);
    }
  };

  const handleMapClickDeploy = async (lat, lon, kind) => {
    if (!scenario?.scenario_ref) return;
    setDeployMsg("");
    try {
      const cell = await api(
        `contain/interactive/scenarios/${scenario.scenario_ref}/inspect-cell?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`,
      );
      if (!cell.inside_grid) {
        setDeployMsg("Clicked point is outside the 64×64 computation grid.");
        return;
      }
      const existingNums = fleet.units
        .filter((u) => u.kind === kind)
        .map((u) => Number(u.id.split("-").pop()) || 0);
      const nextNum = existingNums.length ? Math.max(...existingNums) + 1 : 1;
      const newUnit = {
        id: `${kind}-${nextNum}`,
        kind,
        row: cell.row,
        col: cell.col,
        auto_placed: false,
      };
      setFleet((prev) => ({ ...prev, preset: "custom", units: [...prev.units, newUnit] }));
      setDeployMsg(`Added ${newUnit.id} at (${cell.row}, ${cell.col}), slope ${cell.slope_deg ?? "—"}°. Validating…`);
      setRunResult(null);
    } catch (e) {
      setDeployMsg(e.message);
    }
  };

  const removeUnit = (id) => {
    setFleet((prev) => ({ ...prev, preset: "custom", units: prev.units.filter((u) => u.id !== id) }));
    if (selectedAgentId === id) setSelectedAgentId(null);
    setRunResult(null);
  };

  const updateUnitOverride = (id, key, rawVal) => {
    setFleet((prev) => ({
      ...prev,
      preset: "custom",
      units: prev.units.map((u) => {
        if (u.id !== id) return u;
        const ov = { ...(u.overrides || {}) };
        if (rawVal === "" || rawVal == null) delete ov[key];
        else ov[key] = key === "roads_only" ? Boolean(rawVal) : Number(rawVal);
        return { ...u, overrides: Object.keys(ov).length ? ov : undefined };
      }),
    }));
    setRunResult(null);
  };

  const updateUnitCoord = (id, key, rawVal) => {
    const val = Math.max(0, Math.min(63, Math.round(Number(rawVal) || 0)));
    setFleet((prev) => ({
      ...prev,
      preset: "custom",
      units: prev.units.map((u) => (u.id === id ? { ...u, [key]: val, auto_placed: false } : u)),
    }));
    setRunResult(null);
  };

  const runSimulation = async () => {
    if (!scenario?.scenario_ref) return;
    if (strategy !== "none" && validation && !validation.valid) {
      setRunErr("Fix invalid resource deployments before running (or click Auto-place).");
      setTab("resources");
      return;
    }
    const gen = ++runGenRef.current;
    wsRef.current?.close();
    if (pollRef.current) clearInterval(pollRef.current);

    setRunErr("");
    setPlaying(false);
    setCurrentStep(0);
    setRunResult(null);
    setDeployMode(false);
    try {
      const started = await api("contain/interactive/runs", {
        scenario_ref: scenario.scenario_ref,
        strategy,
        engine,
        seed,
        fleet,
        planner: { horizon_ticks: horizonTicks, ...plannerAdv },
      });
      if (gen !== runGenRef.current) return;
      setRunStatus(started);

      const finishRun = async (runId) => {
        if (gen !== runGenRef.current) return;
        const res = await api(`contain/interactive/runs/${runId}/result`);
        if (gen !== runGenRef.current) return;
        setRunResult(res);
        setCurrentStep(Math.max(0, (res.frames_metrics?.length || 1) - 1));
        setTab("overview");
      };

      let done = false;
      const onUpdate = async (st) => {
        if (gen !== runGenRef.current || done) return;
        setRunStatus(st);
        if (st.status === "completed") {
          done = true;
          wsRef.current?.close();
          if (pollRef.current) clearInterval(pollRef.current);
          await finishRun(st.run_id);
        } else if (st.status === "failed" || st.status === "cancelled") {
          done = true;
          wsRef.current?.close();
          if (pollRef.current) clearInterval(pollRef.current);
          if (st.status === "failed") setRunErr(st.error || st.stage_message || "Simulation failed.");
        }
      };

      try {
        const proto = location.protocol === "https:" ? "wss" : "ws";
        const ws = new WebSocket(`${proto}//${location.host}/api/v1/ws/contain/runs/${started.run_id}`);
        wsRef.current = ws;
        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data);
            if (msg?.run_id === started.run_id) onUpdate(msg);
          } catch {}
        };
      } catch {}

      pollRef.current = setInterval(async () => {
        if (done || gen !== runGenRef.current) return;
        try {
          const st = await api(`contain/interactive/runs/${started.run_id}/status`);
          await onUpdate(st);
        } catch (e) {
          if (gen === runGenRef.current && !done) {
            done = true;
            clearInterval(pollRef.current);
            setRunErr(e.message);
          }
        }
      }, 280);
    } catch (e) {
      setRunErr(e.message);
      setRunStatus(null);
    }
  };

  const cancelRun = async () => {
    if (!runStatus?.run_id) return;
    try { await api(`contain/interactive/runs/${runStatus.run_id}/cancel`, {}); } catch {}
  };

  const isRunning = runStatus && (runStatus.status === "queued" || runStatus.status === "running");
  const isFinalFrame = !runResult || currentStep >= maxStep;
  const elapsedHoursStr = `+${((currentStep * 10) / 60).toFixed(1)}h`;
  const curMetrics = runResult?.frames_metrics?.[currentStep] || null;
  const cmp = runResult?.comparison_summary || null;
  const curStepAgents = runResult?.timeline_agents?.[currentStep] || [];
  const selectedAgent = curStepAgents.find((a) => a.id === selectedAgentId) || null;
  const selectedSummary = runResult?.unit_summaries?.find((u) => u.id === selectedAgentId) || null;
  const selectedAgentHistory = useMemo(() => {
    if (!selectedAgentId || !runResult?.interventions) return [];
    return runResult.interventions.filter((ev) => ev.agent_id === selectedAgentId && ev.step_index <= currentStep);
  }, [selectedAgentId, runResult?.interventions, currentStep]);

  const filteredAssignments = useMemo(() => {
    const list = runResult?.assignments || [];
    if (assignFilter === "all") return list;
    return list.filter((a) => a.status === assignFilter);
  }, [runResult?.assignments, assignFilter]);

  const agentTypeMap = useMemo(
    () => Object.fromEntries((caps?.agent_types || []).map((t) => [t.kind, t])),
    [caps?.agent_types],
  );

  if (!online) {
    return (
      <article className="panel ct-offline-card">
        <h2><ShieldCheck size={18} /> Interactive CONTAIN requires the local API server</h2>
        <div className="ct-offline-grid">
          <div><small>Unavailable</small><span>Autonomous multi-agent optimization and matched wildfire simulation.</span></div>
          <div><small>Why</small><span>No connection to the local FastAPI backend. No prerecorded animation is substituted.</span></div>
          <div><small>Next step</small><span>Start the local API server, then refresh or reconnect via bottom-left API status.</span></div>
        </div>
        <code className="ct-offline-cmd">py -3.11 -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000</code>
      </article>
    );
  }

  return (
    <div className="ct-workspace">
      {/* Structured 2-Row Configuration Header */}
      <section className="ct-header-v2">
        {/* Row 1: Single Scenario Source Selector + Relevant Control + Concise Scenario Summary */}
        <div className="ct-hdr-row">
          <div className="ct-source-group">
            <span className="ct-field-lbl">Source</span>
            <div className="ct-seg ct-source-seg" role="tablist" aria-label="Scenario source">
              <button
                type="button"
                role="tab"
                aria-selected={sourceMode === "handover"}
                className={sourceMode === "handover" ? "active" : ""}
                onClick={() => setSourceMode("handover")}
              >
                REACT handover
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={sourceMode === "historical"}
                className={sourceMode === "historical" ? "active" : ""}
                onClick={() => setSourceMode("historical")}
              >
                Historical incident
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={sourceMode === "synthetic"}
                className={sourceMode === "synthetic" ? "active" : ""}
                onClick={() => setSourceMode("synthetic")}
              >
                Synthetic scenario
              </button>
            </div>

            {sourceMode === "handover" && (
              <div className="ct-src-detail">
                {scenario?.source_type === "react_satellite_handover" || scenario?.source_type === "react_historical_handover" ? (
                  <>
                    <span className="ct-sc-pill">
                      <Flame size={13} />
                      <b>{scenario.display_name}</b>
                    </span>
                    <span className={`ct-meta-chip ${scenario.selected_horizon_hours > 0 ? "warn" : "teal"}`}>
                      {scenario.selected_horizon_hours > 0 ? `Simulated +${scenario.selected_horizon_hours}h` : "Observed T0 proxy"}
                    </span>
                    <span className="ct-meta-chip" data-testid="ct-init-summary" title="Effective start time and initial fire state passed to CONTAIN">
                      {scenario.origin_timestamp_utc?.replace("T", " ").slice(0, 16)} UTC · {fmt(scenario.initial_state?.affected_area_km2)} km² ({scenario.initial_state?.affected_cells_100m} cells)
                    </span>
                    <button className="ct-icon-btn" onClick={() => onClearHandover?.()} title="Clear handover">
                      <X size={13} />
                    </button>
                  </>
                ) : (
                  <a className="ct-mini-link" href="#forecast">
                    <Satellite size={13} /> Open Forecast to send a REACT handover →
                  </a>
                )}
              </div>
            )}

            {sourceMode === "historical" && (
              <div className="ct-src-detail">
                <select
                  className="ct-ctrl-select wide"
                  aria-label="Historical incident"
                  value={scenario?.source_type === "historical_incident" ? scenario.incident_id || "" : ""}
                  onChange={(e) => loadHistorical(e.target.value)}
                  disabled={isRunning}
                >
                  <option value="">Choose PyroStack incident (no future GT)…</option>
                  {histList.map((inc) => (
                    <option key={inc.incident_id} value={inc.incident_id}>
                      {inc.display_name} ({inc.year} · {inc.fire_type})
                    </option>
                  ))}
                </select>
                {scenario?.source_type === "historical_incident" && (
                  <span className="ct-meta-chip" data-testid="ct-init-summary">
                    {fmt(scenario.initial_state?.affected_area_km2)} km² ({scenario.initial_state?.affected_cells_100m} cells)
                  </span>
                )}
              </div>
            )}

            {sourceMode === "synthetic" && (
              <div className="ct-src-detail">
                <select
                  className="ct-ctrl-select wide"
                  aria-label="Synthetic scenario"
                  value={scenario?.is_synthetic ? scenario.provenance?.fixture_name || "" : ""}
                  onChange={(e) => e.target.value && loadSynthetic(e.target.value)}
                  disabled={isRunning}
                >
                  <option value="">Choose synthetic scenario…</option>
                  {synthList.map((s) => (
                    <option key={s.name} value={s.name}>
                      {s.label} — {s.description}
                    </option>
                  ))}
                </select>
                {scenario?.is_synthetic && (
                  <span className="ct-meta-chip slate" data-testid="ct-init-summary">
                    Synthetic research scenario · {fmt(scenario.initial_state?.affected_area_km2)} km²
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="ct-status-right">
            {isRunning && (
              <span className="ct-stage-badge running">
                <Activity size={13} /> {runStatus.stage_label} ({runStatus.current_step}/{runStatus.total_steps})
              </span>
            )}
            {runStatus?.status === "completed" && (
              <span className="ct-stage-badge ok">
                <CheckCircle2 size={13} /> Completed in {runStatus.timings_ms?.total_ms?.toFixed(0) ?? "—"} ms
              </span>
            )}
            {runStatus?.status === "cancelled" && <span className="ct-stage-badge warn">Cancelled</span>}
            {runStatus?.status === "failed" && <span className="ct-stage-badge err">Failed</span>}
          </div>
        </div>

        {/* Row 2: Aligned Simulation Configuration + Run Button */}
        <div className="ct-hdr-row config">
          <div className="ct-cfg-grid">
            <label className="ct-cfg-field">
              <span>Physics engine</span>
              <select
                aria-label="Propagation engine"
                value={engine}
                onChange={(e) => { setEngine(e.target.value); setRunResult(null); }}
                disabled={isRunning}
              >
                {(caps?.engines || [{ id: "aniso", label: "Anisotropic CA" }, { id: "grouped", label: "Grouped Rothermel" }]).map((en) => (
                  <option key={en.id} value={en.id} title={en.label}>
                    {ENGINE_LABELS[en.id] || en.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="ct-cfg-field">
              <span>Planning strategy</span>
              <select
                aria-label="Optimization strategy"
                value={strategy}
                onChange={(e) => { setStrategy(e.target.value); setRunResult(null); }}
                disabled={isRunning}
              >
                {(caps?.strategies || [{ id: "rolling", label: "Rolling-Horizon MILP" }]).map((st) => (
                  <option key={st.id} value={st.id} title={st.label}>
                    {STRATEGY_LABELS[st.id] || st.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="ct-cfg-field">
              <span>Resource preset</span>
              <select
                aria-label="Resource preset"
                value={fleet.preset}
                onChange={(e) => applyPreset(e.target.value)}
                disabled={isRunning || !scenario}
              >
                {FLEET_LABELS.map(([id, lbl]) => (
                  <option key={id} value={id}>{lbl}</option>
                ))}
              </select>
            </label>

            <label className="ct-cfg-field">
              <span>Duration</span>
              <select
                aria-label="Simulation duration"
                value={horizonTicks}
                onChange={(e) => { setHorizonTicks(Number(e.target.value)); setRunResult(null); }}
                disabled={isRunning}
              >
                <option value={36}>6 h</option>
                <option value={72}>12 h</option>
                <option value={108}>18 h</option>
                <option value={144}>24 h</option>
              </select>
            </label>

            <button
              type="button"
              className={`ct-adv-btn ${advOpen ? "active" : ""}`}
              onClick={() => setAdvOpen((v) => !v)}
              title="Advanced planner, depot, and seed settings"
            >
              <Settings2 size={14} /> Advanced
            </button>
          </div>

          <div className="ct-run-slot">
            {isRunning ? (
              <button className="ct-btn danger" onClick={cancelRun}>
                <XCircle size={15} /> Cancel
              </button>
            ) : (
              <button
                className="primary ct-run-btn"
                disabled={!scenario || scenarioLoading}
                onClick={runSimulation}
              >
                <Play size={14} /> Run simulation
              </button>
            )}
          </div>
        </div>

        {advOpen && (
          <div className="ct-adv-drawer" aria-label="Advanced planner settings">
            <label>Interval (ticks) <input type="number" min={1} max={24} value={plannerAdv.interval_ticks} onChange={(e) => setPlannerAdv((p) => ({ ...p, interval_ticks: Number(e.target.value) || 6 }))} /></label>
            <label>Preview (ticks) <input type="number" min={6} max={36} value={plannerAdv.preview_ticks} onChange={(e) => setPlannerAdv((p) => ({ ...p, preview_ticks: Number(e.target.value) || 18 }))} /></label>
            <label>Safety margin <input type="number" min={0} max={6} value={plannerAdv.safety_margin_ticks} onChange={(e) => setPlannerAdv((p) => ({ ...p, safety_margin_ticks: Number(e.target.value) || 0 }))} /></label>
            <label>Top candidates <input type="number" min={4} max={64} value={plannerAdv.top_candidates} onChange={(e) => setPlannerAdv((p) => ({ ...p, top_candidates: Number(e.target.value) || 18 }))} /></label>
            <label>Budget (ticks) <input type="number" min={10} max={2000} value={plannerAdv.dispatch_budget_ticks} onChange={(e) => setPlannerAdv((p) => ({ ...p, dispatch_budget_ticks: Number(e.target.value) || 220 }))} /></label>
            <label>Seed <input type="number" min={0} value={seed} onChange={(e) => setSeed(Number(e.target.value) || 0)} /></label>
          </div>
        )}

        {(scenarioErr || runErr) && (
          <div className="ct-alert err" role="alert">
            <AlertTriangle size={14} /> {scenarioErr || runErr}
          </div>
        )}
      </section>

      {/* Main Workspace Grid */}
      <div className="ct-main-grid">
        <div className="ct-center-col">
          <ContainMaps
            scenario={scenario}
            runResult={runResult}
            currentStep={currentStep}
            basemap={basemap}
            onBasemap={setBasemap}
            deployFleet={fleet}
            deployValidation={validation}
            deployMode={deployMode}
            deployKind={deployKind}
            onMapClickDeploy={handleMapClickDeploy}
            selectedAgentId={selectedAgentId}
            onSelectAgent={(aid) => {
              setSelectedAgentId(aid);
              if (runResult) setTab("agents");
            }}
          />

          {/* Refined Timeline Playback Bar */}
          <div className="ct-timeline" aria-label="Simulation timeline">
            <button aria-label="Restart" disabled={!runResult} onClick={() => { setPlaying(false); setCurrentStep(0); }}>
              <RotateCcw size={15} />
            </button>
            <button aria-label="Previous frame" disabled={!runResult || currentStep <= 0} onClick={() => { setPlaying(false); setCurrentStep((s) => Math.max(0, s - 1)); }}>
              <SkipBack size={15} />
            </button>
            <button
              className="primary ct-play-btn"
              disabled={!runResult}
              onClick={() => {
                if (currentStep >= maxStep) setCurrentStep(0);
                setPlaying((v) => !v);
              }}
            >
              {playing ? <Pause size={14} /> : <Play size={14} />}
              {playing ? "Pause" : "Play"}
            </button>
            <button aria-label="Next frame" disabled={!runResult || currentStep >= maxStep} onClick={() => { setPlaying(false); setCurrentStep((s) => Math.min(maxStep, s + 1)); }}>
              <SkipForward size={15} />
            </button>

            <input
              type="range"
              aria-label="Simulation frame scrubber"
              min={0}
              max={maxStep}
              value={currentStep}
              disabled={!runResult}
              onChange={(e) => { setPlaying(false); setCurrentStep(Number(e.target.value)); }}
              className="ct-scrubber"
            />

            <select aria-label="Playback speed" value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="rf-mini-select">
              <option value={0.5}>0.5×</option>
              <option value={1}>1×</option>
              <option value={2}>2×</option>
              <option value={4}>4×</option>
            </select>

            <div className="ct-time-readout">
              <b>+{(currentStep * 10 / 60).toFixed(1)}h / {(maxStep * 10 / 60).toFixed(1)}h</b>
              <small>
                Step {currentStep}/{maxStep}
                {curMetrics?.timestamp_utc ? ` · ${curMetrics.timestamp_utc.replace("T", " ").slice(0, 16)} UTC` : ""}
              </small>
            </div>
          </div>
        </div>

        {/* Clean High-Hierarchy Side Panel */}
        <aside className="ct-side-panel">
          <div className="ct-tabs" role="tablist">
            {[
              ["overview", "Overview"],
              ["resources", "Resources"],
              ["agents", "Agents"],
              ["assignments", "Assign"],
              ["effectiveness", "Effect."],
              ["feasibility", "Feasib."],
            ].map(([k, lbl]) => (
              <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>
                {lbl}
              </button>
            ))}
          </div>

          <div className="ct-side-body" ref={sideBodyRef}>
            {/* TAB: OVERVIEW — High-Hierarchy 4 KPIs + Compact Status + 1 Primary Chart */}
            {tab === "overview" && (
              <div className="ct-tab-pane">
                {!runResult ? (
                  <div className="ct-empty-sm">
                    Select a scenario and click <b>Run simulation</b> to compare uncontrolled vs. controlled fire progression.
                  </div>
                ) : (
                  <>
                    <div className="ct-hero-kpis">
                      <article className={`ct-hero-card ${curMetrics.net_avoided_area_km2 < 0 ? "bad" : "good"}`}>
                        <small>{isFinalFrame ? "Simulated area avoided" : "Net area avoided at this frame"}</small>
                        <strong>
                          {curMetrics.net_avoided_area_km2 >= 0 ? "+" : ""}{fmt(curMetrics.net_avoided_area_km2)} <em>km²</em>
                        </strong>
                        <span>{(curMetrics.net_avoided_area_km2 * 100).toFixed(0)} ha · {isFinalFrame ? `Final (${elapsedHoursStr})` : `${elapsedHoursStr} · Step ${currentStep}/${maxStep}`}</span>
                      </article>
                      <article className={`ct-hero-card ${curMetrics.new_growth_reduction_pct < 0 ? "bad" : ""}`}>
                        <small>{isFinalFrame ? "New-growth reduction" : "New-growth reduction at this frame"}</small>
                        <strong>{pctFmt(curMetrics.new_growth_reduction_pct)}</strong>
                        <span>Init {fmt(cmp.initial_affected_area_km2)} km²</span>
                      </article>
                    </div>

                    <div className="ct-sec-kpis">
                      <div>
                        <small>{isFinalFrame ? "Uncontrolled final" : "Uncontrolled affected area"}</small>
                        <b style={{ color: CONTAIN_COLORS.activeFire }}>{fmt(curMetrics.uncontrolled_area_km2)} km²</b>
                      </div>
                      <div>
                        <small>{isFinalFrame ? "Controlled final" : "Controlled affected area"}</small>
                        <b style={{ color: CONTAIN_COLORS.avoided }}>{fmt(curMetrics.controlled_area_km2)} km²</b>
                      </div>
                    </div>

                    <div className="ct-status-strip">
                      <span title="Cumulative executed interventions up to selected frame / complete-run total">
                        Interventions {isFinalFrame ? "(run)" : `(≤ ${elapsedHoursStr})`} <b>{curMetrics.interventions_so_far} / {cmp.intervention_count}</b>
                      </span>
                      <span title="Total constraint violations recorded across the complete run">
                        Violations (run) <b className={cmp.constraint_violations > 0 ? "red" : ""}>{cmp.constraint_violations}</b>
                      </span>
                    </div>

                    <DualTrajectoryChart frames={runResult.frames_metrics} currentStep={currentStep} onSeek={(s) => { setPlaying(false); setCurrentStep(s); }} />

                    <div className="ct-mini-kpis" title="Cumulative resources used up to selected playback frame">
                      <div><small>Fireline {isFinalFrame ? "" : `(≤${elapsedHoursStr})`}</small><b>{curMetrics.line_built_m} m</b></div>
                      <div><small>Water {isFinalFrame ? "" : `(≤${elapsedHoursStr})`}</small><b>{curMetrics.water_used_l.toLocaleString()} L</b></div>
                      <div><small>Retardant {isFinalFrame ? "" : `(≤${elapsedHoursStr})`}</small><b>{curMetrics.retardant_used_l.toLocaleString()} L</b></div>
                    </div>

                    <div className={`ct-contain-status ${cmp.controlled_contained ? "ok" : "warn"}`}>
                      {cmp.controlled_contained
                        ? `Strict containment confirmed at +${cmp.controlled_contain_min} min (3 settled ticks, zero boundary contact).`
                        : "NOT declared contained: strict 3-tick settled criterion was not satisfied within horizon."}
                    </div>

                    <p className="ct-disclaimer-sm">
                      {ENGINE_LABELS[runResult.configuration.engine] || runResult.configuration.engine} · {STRATEGY_LABELS[runResult.configuration.effective_policy] || runResult.configuration.effective_policy} · Constant t0 weather.
                    </p>
                  </>
                )}
              </div>
            )}

            {/* TAB: RESOURCES */}
            {tab === "resources" && (
              <div className="ct-tab-pane">
                <div className="ct-section-lbl">Fleet presets (simulated research units)</div>
                <div className="ct-preset-row">
                  {FLEET_LABELS.map(([p, lbl]) => (
                    <button key={p} className={`ct-chip ${fleet.preset === p ? "active" : ""}`} onClick={() => applyPreset(p)} disabled={isRunning}>
                      {lbl}
                    </button>
                  ))}
                </div>

                {validation && (
                  <div className={`ct-val-bar ${validation.valid ? "ok" : "err"}`}>
                    {validation.valid ? <CheckCircle2 size={14} /> : <AlertTriangle size={14} />}
                    <span>
                      {validation.valid
                        ? `${validation.valid_units} valid unit${validation.valid_units === 1 ? "" : "s"} configured`
                        : `${validation.invalid_units} invalid deployment${validation.invalid_units === 1 ? "" : "s"}`}
                    </span>
                    <button className="ct-inline-btn" onClick={() => applyPreset(fleet.preset === "custom" ? "standard" : fleet.preset)}>
                      <Sparkles size={12} /> Auto-place
                    </button>
                  </div>
                )}

                {validation?.errors?.length > 0 && (
                  <ul className="ct-err-list">{validation.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
                )}

                {validation && (
                  <div className="ct-mini-kpis">
                    <div><small>Line total</small><b>{validation.total_available_capacity.control_line_cells} cells</b></div>
                    <div><small>Water total</small><b>{validation.total_available_capacity.water_l.toLocaleString()} L</b></div>
                    <div><small>Retardant</small><b>{validation.total_available_capacity.retardant_l.toLocaleString()} L</b></div>
                  </div>
                )}

                <div className="ct-deploy-row">
                  <select aria-label="Agent type to deploy" value={deployKind} onChange={(e) => setDeployKind(e.target.value)}>
                    {(caps?.agent_types || []).map((t) => (
                      <option key={t.kind} value={t.kind}>{RESOURCE_META[t.kind]?.label || t.label} ({t.action.replace("_", " ")})</option>
                    ))}
                  </select>
                  <button className={`ct-mini-btn ${deployMode ? "active-accent" : ""}`} onClick={() => setDeployMode((v) => !v)} disabled={!scenario || isRunning}>
                    <Crosshair size={13} /> {deployMode ? "Deploying…" : "Add on map"}
                  </button>
                </div>
                {deployMsg && <div className="ct-note-small">{deployMsg}</div>}

                <div className="ct-unit-list">
                  {fleet.units.map((u) => {
                    const vu = validation?.units?.find((x) => x.id === u.id);
                    const meta = agentTypeMap[u.kind];
                    const isExp = expandedUnitId === u.id;
                    return (
                      <div key={u.id} className={`ct-unit-card ${vu && !vu.valid ? "invalid" : ""}`}>
                        <div className="ct-unit-top">
                          <ResourceIcon kind={u.kind} size={22} />
                          <div className="ct-unit-name" onClick={() => setSelectedAgentId(u.id)}>
                            <b>{u.id}</b>
                            <small>
                              {RESOURCE_META[u.kind]?.label || u.kind} · ({u.row},{u.col})
                              {vu?.slope_deg != null ? ` · ${vu.slope_deg}°` : ""}
                            </small>
                          </div>
                          <button aria-label={`Edit ${u.id}`} onClick={() => setExpandedUnitId(isExp ? null : u.id)}>
                            {isExp ? <ChevronUp size={13} /> : <SlidersHorizontal size={13} />}
                          </button>
                          <button aria-label={`Remove ${u.id}`} onClick={() => removeUnit(u.id)}>
                            <Trash2 size={13} />
                          </button>
                        </div>
                        {vu && !vu.valid && <div className="ct-unit-err">{vu.issues.join(" ")}</div>}
                        {isExp && meta && (
                          <div className="ct-unit-adv">
                            <label>Row <input type="number" min={0} max={63} value={u.row} onChange={(e) => updateUnitCoord(u.id, "row", e.target.value)} /></label>
                            <label>Col <input type="number" min={0} max={63} value={u.col} onChange={(e) => updateUnitCoord(u.id, "col", e.target.value)} /></label>
                            <label>Speed <input type="number" step="0.5" placeholder={meta.defaults.speed} value={u.overrides?.speed ?? ""} onChange={(e) => updateUnitOverride(u.id, "speed", e.target.value)} /></label>
                            <label>Capacity <input type="number" placeholder={meta.defaults.capacity} value={u.overrides?.capacity ?? ""} onChange={(e) => updateUnitOverride(u.id, "capacity", e.target.value)} /></label>
                            <label>Work <input type="number" placeholder={meta.defaults.work} value={u.overrides?.work ?? ""} onChange={(e) => updateUnitOverride(u.id, "work", e.target.value)} /></label>
                            <label>Cooldown <input type="number" placeholder={meta.defaults.cooldown} value={u.overrides?.cooldown ?? ""} onChange={(e) => updateUnitOverride(u.id, "cooldown", e.target.value)} /></label>
                            <label>Slope° <input type="number" placeholder={meta.defaults.slope_limit} value={u.overrides?.slope_limit ?? ""} onChange={(e) => updateUnitOverride(u.id, "slope_limit", e.target.value)} /></label>
                            <label>Strength <input type="number" step="0.05" placeholder={meta.defaults.strength} value={u.overrides?.strength ?? ""} onChange={(e) => updateUnitOverride(u.id, "strength", e.target.value)} /></label>
                          </div>
                        )}
                      </div>
                    );
                  })}
                  {fleet.units.length === 0 && (
                    <div className="ct-empty-sm">Zero units configured. Run evaluates uncontrolled spread only.</div>
                  )}
                </div>

                <button className="ct-accordion" onClick={() => setShowDepotAdv((v) => !v)}>
                  <span>Depot reserves</span>
                  {showDepotAdv ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                {showDepotAdv && (
                  <div className="ct-adv-grid">
                    <label>Line (cells) <input type="number" min={0} max={500} value={fleet.depot.control_line} onChange={(e) => setFleet((p) => ({ ...p, preset: "custom", depot: { ...p.depot, control_line: Number(e.target.value) || 0 } }))} /></label>
                    <label>Water (L) <input type="number" min={0} max={500000} step={500} value={fleet.depot.water} onChange={(e) => setFleet((p) => ({ ...p, preset: "custom", depot: { ...p.depot, water: Number(e.target.value) || 0 } }))} /></label>
                    <label>Retardant (L) <input type="number" min={0} max={500000} step={500} value={fleet.depot.retardant} onChange={(e) => setFleet((p) => ({ ...p, preset: "custom", depot: { ...p.depot, retardant: Number(e.target.value) || 0 } }))} /></label>
                  </div>
                )}

                <p className="ct-disclaimer-sm">
                  <Info size={12} /> Simulated units — separate from BLACKOUT&apos;s fixed official U1–U6 constraints.
                </p>
              </div>
            )}

            {/* TAB: AGENTS */}
            {tab === "agents" && (
              <div className="ct-tab-pane">
                {!runResult ? (
                  <div className="ct-empty-sm">Run a simulation to inspect agent telemetry and highlight routes.</div>
                ) : (
                  <>
                    {selectedAgent && selectedSummary && (
                      <div className="ct-sel-card" data-testid="ct-selected-agent">
                        <div className="ct-unit-top">
                          <ResourceIcon kind={selectedAgent.kind} size={24} />
                          <div className="ct-unit-name">
                            <b>{selectedAgent.id}</b>
                            <small>{RESOURCE_META[selectedAgent.kind]?.label || selectedAgent.label}</small>
                          </div>
                          <span className="ct-state-pill">{selectedAgent.state}</span>
                          <button aria-label="Clear selected agent" onClick={() => setSelectedAgentId(null)}><X size={13} /></button>
                        </div>
                        <div className="ct-kv">
                          <span>Cell @ step {currentStep}</span><b>({selectedAgent.row}, {selectedAgent.col})</b>
                          <span>Assigned task</span><b>{selectedAgent.active_task ? `${selectedAgent.active_task.action.replace("_", " ")} (${selectedAgent.active_task.progress}/${selectedAgent.active_task.duration})` : "Idle"}</b>
                          <span>Supplies @ frame</span><b>{selectedAgent.stock}/{selectedAgent.capacity} {selectedAgent.action === "control_line" ? "cells" : "L"}</b>
                          <span>Travel dist. (run)</span><b>{selectedSummary.distance_km} km</b>
                          <span>Cooldown</span><b>{selectedAgent.cooldown_remaining_min} min</b>
                          <span>Interventions (≤ {elapsedHoursStr})</span><b>{selectedAgentHistory.length} / {selectedSummary.interventions_executed} run</b>
                          <span>Tasks ok / abort (run)</span><b>{selectedSummary.tasks_completed} / {selectedSummary.tasks_aborted}</b>
                        </div>
                        {selectedSummary.warnings?.length > 0 && (
                          <div className="ct-unit-err">{selectedSummary.warnings.join(" ")}</div>
                        )}
                      </div>
                    )}
                    <div className="ct-unit-list">
                      {runResult.unit_summaries.map((u) => (
                        <button
                          key={u.id}
                          className={`ct-agent-row ${selectedAgentId === u.id ? "active" : ""}`}
                          onClick={() => setSelectedAgentId(selectedAgentId === u.id ? null : u.id)}
                        >
                          <ResourceIcon kind={u.kind} size={22} />
                          <div>
                            <b>{u.id}</b>
                            <small>{u.final_state} · {u.distance_km} km · {u.interventions_executed} actions</small>
                          </div>
                          <span>{u.remaining_capacity}/{u.onboard_capacity}</span>
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}

            {/* TAB: ASSIGNMENTS */}
            {tab === "assignments" && (
              <div className="ct-tab-pane">
                {!runResult ? (
                  <div className="ct-empty-sm">Run a simulation to inspect planner decisions and assignment history.</div>
                ) : (
                  <>
                    <div className="ct-preset-row">
                      {["all", "completed", "aborted", "expired"].map((f) => (
                        <button key={f} className={`ct-chip ${assignFilter === f ? "active" : ""}`} onClick={() => setAssignFilter(f)}>
                          {f}
                        </button>
                      ))}
                    </div>
                    <div className="ct-assign-list">
                      {filteredAssignments.slice(0, 60).map((a) => (
                        <div key={a.task_id} className="ct-assign-row">
                          <div>
                            <b>{a.agent_id} → {a.action.replace("_", " ")}</b>
                            <small>({a.target_row},{a.target_col}) · step {a.assigned_step} · travel {a.estimated_travel_ticks}t · prio {a.priority}</small>
                            {a.abort_reason && <small className="red">Reason: {a.abort_reason}</small>}
                          </div>
                          <span className={`ct-st-badge ${a.status}`}>{a.status}</span>
                        </div>
                      ))}
                      {filteredAssignments.length === 0 && <div className="ct-empty-sm">No assignments matching filter.</div>}
                    </div>
                    <div className="ct-section-lbl" style={{ marginTop: 8 }}>Replanning cycles ({runResult.explainability_cycles.length})</div>
                    <div className="ct-cycle-list">
                      {runResult.explainability_cycles.slice(0, 12).map((c, i) => (
                        <div key={i} className="ct-cycle-row">
                          <b>Step {c.step_index} (+{c.time_min}m) · {c.trigger}</b>
                          <small>
                            {c.candidate_count} cand. · {c.feasible_option_count} feasible · {c.selected_count} selected · budget {c.budget_remaining}t
                            {c.optimizer_fallback ? " · FALLBACK" : ""}
                          </small>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}

            {/* TAB: EFFECTIVENESS — Avoided Chart + Gross/Additional/Net + Conservation + Diagnostics */}
            {tab === "effectiveness" && (
              <div className="ct-tab-pane">
                {!runResult ? (
                  <div className="ct-empty-sm">Run a simulation to inspect matched effectiveness and mass conservation.</div>
                ) : (
                  <>
                    <AvoidedAreaChart frames={runResult.frames_metrics} currentStep={currentStep} onSeek={(s) => { setPlaying(false); setCurrentStep(s); }} />

                    <div className="ct-section-lbl">Complete-run summary (step {maxStep}/{maxStep})</div>
                    <div className="ct-kv">
                      <span>Gross avoided (unc-only)</span><b style={{ color: CONTAIN_COLORS.avoided }}>{fmt(cmp.spatially_avoided_area_km2)} km² ({(cmp.spatially_avoided_area_km2 * 100).toFixed(0)} ha)</b>
                      <span>Additional (ctrl-only)</span><b style={{ color: cmp.spatially_worse_area_km2 > 0 ? CONTAIN_COLORS.worse : undefined }}>{fmt(cmp.spatially_worse_area_km2)} km² ({(cmp.spatially_worse_area_km2 * 100).toFixed(0)} ha)</b>
                      <span>Net avoided (scalar)</span><b>{cmp.net_avoided_area_km2 >= 0 ? "+" : ""}{fmt(cmp.net_avoided_area_km2)} km² ({(cmp.net_avoided_area_km2 * 100).toFixed(0)} ha)</b>
                      <span>New-growth reduction</span><b>{pctFmt(cmp.new_growth_reduction_pct)}</b>
                      <span>Total area reduction</span><b>{pctFmt(cmp.total_area_reduction_pct)}</b>
                      <span>Unc / Ctrl new growth</span><b>{fmt(cmp.uncontrolled_new_growth_km2)} / {fmt(cmp.controlled_new_growth_km2)} km²</b>
                      <span>Assignment changes</span><b>{cmp.assignment_changes} ({cmp.reroutes} reroutes)</b>
                      <span>Refills / unreachable</span><b>{cmp.refills_completed} / {cmp.unreachable_attempts}</b>
                      <span>Travel distance</span><b>{cmp.total_travel_km} km</b>
                      <span>Budget used</span><b>{cmp.budget_used_ticks} / {cmp.budget_total_ticks} ticks</b>
                      <span>Optimizer runtime</span><b>{fmt(cmp.optimizer_time_ms, 0)} ms</b>
                    </div>

                    <div className="ct-section-lbl" style={{ marginTop: 8 }}>
                      Inventory conservation: {runResult.conservation.ok ? "VERIFIED OK" : "FAILED"}
                    </div>
                    <table className="ct-cons-table">
                      <thead><tr><th>Pool</th><th>Init</th><th>Depot</th><th>Used</th><th>OK</th></tr></thead>
                      <tbody>
                        {Object.entries(runResult.conservation.pools).map(([k, p]) => (
                          <tr key={k}>
                            <td>{k.replace("_", " ")}</td>
                            <td>{p.initial}</td>
                            <td>{p.depot}</td>
                            <td>{p.consumed}</td>
                            <td>{p.ok ? "✓" : "✗"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="ct-disclaimer-sm">{runResult.disclaimer}</p>
                  </>
                )}
              </div>
            )}

            {/* TAB: FEASIBILITY */}
            {tab === "feasibility" && (
              <div className="ct-tab-pane">
                {!runResult ? (
                  <div className="ct-empty-sm">Run a simulation to inspect feasibility screening, violations, and limitations.</div>
                ) : (
                  <>
                    <div className="ct-section-lbl">Initial t0 screening</div>
                    <div className="ct-feas-badge">{runResult.initial_feasibility.status.replaceAll("_", " ")}</div>
                    <div className="ct-kv">
                      <span>Capacity ratio</span><b>{runResult.initial_feasibility.capacity_ratio != null ? fmt(runResult.initial_feasibility.capacity_ratio) : "N/A"}</b>
                      <span>Est. perimeter</span><b>{fmt(runResult.initial_feasibility.estimated_required_line_m, 0)} m</b>
                      <span>Opt. line capacity</span><b>{fmt(runResult.initial_feasibility.optimistic_line_capacity_m, 0)} m</b>
                      <span>Constraint violations</span><b className={cmp.constraint_violations > 0 ? "red" : ""}>{cmp.constraint_violations}</b>
                      <span>Reachable / unreach</span><b>{runResult.initial_feasibility.reachable_front_cells} / {runResult.initial_feasibility.unreachable_front_cells}</b>
                      <span>Boundary contact</span><b>{cmp.boundary_contact_controlled ? "Yes (clipped)" : "No"}</b>
                      <span>Strict containment</span><b>{cmp.controlled_contained ? `Confirmed (+${cmp.controlled_contain_min}m)` : "NOT declared contained"}</b>
                    </div>
                    <div className="ct-section-lbl" style={{ marginTop: 8 }}>Warnings &amp; scientific limitations</div>
                    <ul className="ct-warn-list">{runResult.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
                  </>
                )}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
