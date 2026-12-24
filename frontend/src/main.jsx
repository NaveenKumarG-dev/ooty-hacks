import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/manrope";
import "@fontsource-variable/jetbrains-mono";
import {
  LayoutDashboard,
  ShieldCheck,
  ChartSpline,
  ShieldAlert,
  Play,
  Settings2,
  MapPin,
  ChevronDown,
  Flame,
  Scan,
  TrendingUp,
  Thermometer,
  Wind,
  Droplets,
  CloudRain,
  ArrowRight,
  Clock3,
  Layers,
  RotateCcw,
  StepForward,
  Pause,
  X,
  Activity,
  Mountain,
  Map as MapIcon,
  Radio,
} from "lucide-react";
import {
  api,
  load,
  samples,
  historical,
  title,
  time,
  record,
  replay,
} from "./data";
import Terrain from "./Terrain";
import Blackout from "./Blackout";
import PreventRegion from "./PreventRegion";
import ReactForecast from "./ReactForecast";
import ContainWorkspace from "./ContainWorkspace";
import "./style.css";
const pages = [
  ["overview", "Overview", LayoutDashboard, "Operations overview"],
  ["risk", "Risk analysis", ShieldAlert, "Risk analysis"],
  ["forecast", "Forecast", ChartSpline, "Spread forecast"],
  ["contain", "Containment", ShieldCheck, "Containment planning"],
  ["simulation", "Simulation", Play, "Fire simulation"],
  ["blackout", "Blackout", Radio, "THE BLACKOUT mission"],
];
const route = () =>
  pages.find((p) => p[0] === location.hash.slice(1)) || pages[0];
const pct = (n) => (100 * n).toFixed(1) + "%";
const area = (n) => Number(n).toFixed(2);
function Metric({ icon: Icon, color, label, value, unit, children }) {
  return (
    <article className={"metric " + color}>
      <small>
        <Icon size={17} />
        {label}
      </small>
      <strong>
        {value} <em>{unit}</em>
      </strong>
      {children}
    </article>
  );
}
function Weather({ env }) {
  const w = env.weather_sequence[env.weather_issue_index || 0];
  const avg = (field) => {
    const values = w[field]?.flat().filter(Number.isFinite) ?? [];
    return values.reduce((a, b) => a + b, 0) / values.length;
  };
  const items = [
    [Thermometer, "Temperature", avg("temperature_c"), "°C", "red"],
    [Wind, "Wind speed", avg("wind_speed_ms") * 3.6, "km/h", "blue"],
    [Droplets, "1h fuel moisture", avg("dead_fm_1h_pct"), "%", "teal"],
    [
      CloudRain,
      "24h precipitation",
      avg("precipitation_24h_mm"),
      "mm",
      "purple",
    ],
  ];
  return (
    <article className="weather">
      <h2>
        Weather conditions <small>Grid average</small>
      </h2>
      <div>
        {items.map(([Icon, label, value, unit, color]) => (
          <div key={label}>
            <Icon className={color} size={18} />
            <small>{label}</small>
            <b>
              {Number.isFinite(value) ? value.toFixed(1) : "—"} <em>{unit}</em>
            </b>
          </div>
        ))}
      </div>
    </article>
  );
}
function Chart({ forecast, index, select }) {
  const values = [
    forecast.initial_burned_area_km2,
    ...forecast.horizons.map((h) => h.cumulative_burned_area_km2),
  ];
  const tick = Math.max(0.1, Math.ceil((Math.max(...values) * 10) / 4) / 10);
  const x = (i) => (i * 100) / (values.length - 1),
    y = (v) => 100 - (25 * v) / tick;
  const line = values
    .map((v, i) => (i ? "L" : "M") + x(i) + " " + y(v))
    .join("");
  return (
    <article className="chart">
      <h2>
        <span>
          <ChartSpline size={18} />
          Projected fire area
        </span>{" "}
        <small>{area(values[index])} km²</small>
      </h2>
      <div className="plot">
        {Array.from({ length: 5 }, (_, i) => (
          <div key={i} className="tick" style={{ bottom: i * 25 + "%" }}>
            <span>{+(i * tick).toFixed(1)}</span>
          </div>
        ))}
        <svg
          width="100%"
          height="100%"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
        >
          <defs>
            <linearGradient id="fade" x2="0" y2="1">
              <stop stopColor="#ff6527" stopOpacity=".35" />
              <stop offset="1" stopColor="#ff6527" stopOpacity=".03" />
            </linearGradient>
          </defs>
          <path d={line + "L100 100H0Z"} fill="url(#fade)" />
          <path
            d={line}
            vectorEffect="non-scaling-stroke"
            stroke="#f55723"
            strokeWidth="2.5"
            fill="none"
          />
        </svg>
        {values.map((v, i) => (
          <button
            className={index === i ? "selected" : ""}
            aria-pressed={index === i}
            key={i}
            style={{ left: x(i) + "%" }}
            onClick={() => select(i)}
            title={area(v) + " km²"}
          >
            <i style={{ top: y(v) + "%" }} />
            <span>
              {i
                ? "+" + forecast.horizons[i - 1].horizon_hours + "h"
                : "Initial"}
            </span>
          </button>
        ))}
      </div>
    </article>
  );
}
function Risk({ risk }) {
  return (
    <article className="panel">
      <h2>Susceptibility bands</h2>
      {Object.entries(risk.risk_class_counts)
        .filter(([k]) => k !== "invalid")
        .reverse()
        .map(([k, v], i) => (
          <div key={k} className="band">
            {title(k)} <b>{v} cells</b>
            <div>
              <i
                style={{
                  width: pct(v / risk.valid_cell_count),
                  background: [
                    "#e43822",
                    "#fa7926",
                    "#ffca45",
                    "#aebe32",
                    "#2cb99b",
                  ][i],
                }}
              />
            </div>
          </div>
        ))}
      <p>
        Percentiles rank valid cells within this grid. Absolute ignition
        probability is unavailable.
      </p>
    </article>
  );
}
function Contain({ id, online, onFleet, handover, onClearHandover }) {
  const [result, setResult] = useState(),
    [hours, setHours] = useState(12),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function run() {
    setBusy(true);
    setError("");
    try {
      const plan = await (online
        ? api("contain/optimize", { scenario_id: id, horizon_hours: hours })
        : record(id, "contain"));
      setResult(plan);
      onFleet(plan.agents);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    if (!online) run();
  }, []);
  const m = result?.metrics;
  return (
    <>
      {handover && (
        <article className="panel rf-ho-banner">
          <div className="rf-ho-head">
            <h2>
              REACT handover context <small>{handover.handover_id}</small>
            </h2>
            <button
              aria-label="Dismiss handover"
              onClick={() => onClearHandover?.()}
            >
              <X size={15} />
            </button>
          </div>
          <div className="rf-kv-list">
            <div className="item">
              Incident <b>{handover.display_name}</b>
            </div>
            <div className="item">
              State semantics{" "}
              <b>
                {handover.state_semantics === "observed_initial_state"
                  ? "Observed origin (t0)"
                  : handover.state_semantics === "observed_active_fire_proxy"
                    ? "Detected active-fire proxy (t0)"
                    : `Simulated (+${handover.selected_horizon_hours}h)`}
              </b>
            </div>
            {handover.satellite_product_id && (
              <div className="item">
                Satellite scene <b>{handover.satellite_product_id}</b>
              </div>
            )}
            {handover.detection_model_id && (
              <div className="item">
                Detector <b>{handover.detection_model_id}</b>
              </div>
            )}
            <div className="item">
              Affected area <b>{area(handover.state_affected_area_km2)} km²</b>
            </div>
            <div className="item">
              Weather causality{" "}
              <b>
                {handover.causal_weather_available
                  ? "Causal persistence"
                  : "Retrospective (non-causal)"}
              </b>
            </div>
            <div className="item">
              Ground-truth labels{" "}
              <b>{handover.future_ground_truth_included ? "Yes" : "Excluded"}</b>
            </div>
          </div>
          <p>
            Validated Phase 10.4 handover reference is stored on the server
            (model <code>{handover.forecast_model_id || handover.model_id}</code>, 64×64 @ 100 m{" "}
            {handover.computation_domain?.crs || handover.crs || "EPSG:5070"}).
            Legacy Phase 6 optimization below runs on the selected workspace
            scenario until interactive Phase 10.4 integration.
          </p>
        </article>
      )}
      <article className="panel">
        <h2>Resource optimization</h2>
        <p>
          Compare the rolling dispatch plan with a run without intervention.
          Both start from the same fire and weather.
        </p>
        {online && (
          <div className="row">
            <select
              disabled={busy}
              value={hours}
              onChange={(e) => {
                setHours(+e.target.value);
                setResult(null);
                onFleet([]);
              }}
            >
              {[1, 3, 6, 12, 24].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? "hour" : "hours"}
                </option>
              ))}
            </select>
            <button className="primary" disabled={busy} onClick={run}>
              {busy ? "Optimizing…" : "Optimize plan"}
            </button>
          </div>
        )}
        {error && <p role="alert">{error}</p>}
        {m && (
          <>
            <h3>{m.horizon_hours}h comparison</h3>
            {[
              ["Without intervention", m.baseline_burned_area_km2],
              ["With intervention", m.intervention_burned_area_km2],
            ].map(([label, v]) => (
              <div key={label} className="band">
                {label}
                <b>{area(v)} km²</b>
                <div>
                  <i
                    style={{
                      width: pct(
                        v /
                          Math.max(
                            0.01,
                            m.baseline_burned_area_km2,
                            m.intervention_burned_area_km2,
                          ),
                      ),
                    }}
                  />
                </div>
              </div>
            ))}
            <p>
              Area avoided{" "}
              <b>
                {area(m.burned_area_avoided_km2)} km² (
                {area(m.burned_area_avoided_pct)}%)
              </b>
            </p>
            <p>
              Water used {area(m.water_utilization_pct)}% · Retardant used{" "}
              {area(m.retardant_utilization_pct)}%
            </p>
          </>
        )}
      </article>
      {result && (
        <article className="panel">
          <h2>Fleet at end of run</h2>
          {result.agents.map((a, i) => (
            <div className="item" key={a.agent_id}>
              {i + 1}. {title(a.agent_id)}
              <b>{title(a.status)}</b>
            </div>
          ))}
        </article>
      )}
    </>
  );
}
function Simulation({ env, online }) {
  const [frames, setFrames] = useState([]),
    [index, setIndex] = useState(0),
    [playing, setPlaying] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [speed, setSpeed] = useState(1);
  const session = useRef(),
    id = env.scenario_id;
  useEffect(() => {
    let active = true;
    async function init() {
      try {
        if (!online) {
          setFrames(await replay(id));
          return;
        }
        const s = await api("simulations", { scenario_id: id });
        const path = "simulations/" + s.session_id;
        if (!active) {
          await api(path, undefined, "DELETE");
          return;
        }
        session.current = path;
        await api(path + "/start", { action: "start" });
        setFrames([s.state]);
      } catch (e) {
        setError(e.message);
      }
    }
    init();
    function close() {
      if (session.current)
        api(session.current, undefined, "DELETE").catch(() => {});
      session.current = null;
    }
    function leave(event) {
      if (!event.persisted) close();
    }
    window.addEventListener("pagehide", leave);
    return () => {
      active = false;
      window.removeEventListener("pagehide", leave);
      close();
    };
  }, []);
  async function step() {
    if (busy || index >= 72) return;
    setBusy(true);
    try {
      if (!frames[index + 1]) {
        const next = await api(session.current + "/step", { steps: 1 });
        setFrames((old) => [...old, next]);
      }
      setIndex(index + 1);
      if (index >= 71) setPlaying(false);
    } catch (e) {
      setPlaying(false);
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    if (playing && !busy) {
      const timer = setTimeout(step, 650 / speed);
      return () => clearTimeout(timer);
    }
  });
  const state = frames[index];
  if (error)
    return (
      <article className="panel" role="alert">
        {error}
      </article>
    );
  if (!state) return <article className="panel">Preparing simulation…</article>;
  return (
    <div className="layout">
      <article className="mapCard">
        <h2>
          Simulation map <small>{time(state.simulation_timestamp_utc)}</small>
        </h2>
        <Terrain env={env} state={state} />
        <div className="playback sim-playback">
          <button
            aria-label="Rewind"
            disabled={busy}
            onClick={() => {
              setPlaying(false);
              setIndex(0);
            }}
          >
            <RotateCcw size={17} />
          </button>
          <button
            className="primary"
            disabled={index === 72}
            onClick={() => setPlaying(!playing)}
          >
            {playing ? <Pause size={15} /> : <Play size={15} />}{" "}
            {playing ? "Pause" : "Play"}
          </button>
          <button
            aria-label="Next step"
            disabled={busy || playing || index === 72}
            onClick={step}
          >
            <StepForward size={17} />
          </button>
          <div className="sim-scrubber-wrap">
            <input
              aria-label="Replay calculated steps"
              type="range"
              value={index}
              disabled={busy || playing}
              max={Math.max(1, frames.length - 1)}
              min="0"
              onChange={(e) => setIndex(+e.target.value)}
            />
            <div className="sim-scrubber-meta">
              <span>Rewind computed: {index} / {Math.max(0, frames.length - 1)}</span>
              <span>Horizon: {frames.length - 1} / 72 ({(((frames.length - 1) / 72) * 100).toFixed(1)}%)</span>
            </div>
          </div>
          <select
            aria-label="Speed"
            value={speed}
            onChange={(e) => setSpeed(+e.target.value)}
          >
            {[1, 2, 4].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
        </div>
        <div className="sim-horizon-bar" aria-label="Overall simulation horizon progress">
          <i style={{ width: `${((frames.length - 1) / 72) * 100}%` }} />
        </div>
      </article>
      <div className="stack">
        <article className="panel">
          <h2>
            {online ? "Simulation" : "Recorded replay"}{" "}
            <small>Step {index} / 72</small>
          </h2>
          {[
            ["Elapsed", state.simulation_time_min + " min"],
            ["Affected area", area(state.burned_area_km2) + " km²"],
            ["Burning cells", state.burning_cells],
            ["Active front", state.active_front_cells + " cells"],
          ].map(([k, v]) => (
            <div className="item" key={k}>
              {k}
              <b>{v}</b>
            </div>
          ))}
          <p>
            Each step advances 10 simulated minutes. Rewind to review calculated
            steps.
          </p>
        </article>
        <Weather env={env} />
      </div>
    </div>
  );
}
function Dashboard({ page, data, online, handover, onClearHandover }) {
  const { env, forecast: f, risk } = data;
  const [index, setIndex] = useState(f?.horizons.length || 0),
    [fleet, setFleet] = useState([]);
  const h = f?.horizons[index - 1];
  const prevent = page === "risk" || !f,
    contain = page === "contain";
  const initial = f?.initial_burned_area_km2 ?? 0;
  const forecastArea = h?.cumulative_burned_area_km2 ?? initial;
  const label = h ? "+" + h.horizon_hours + "h" : "initial";
  if (page === "simulation" && f)
    return <Simulation env={env} online={online} />;
  return (
    <>
      {!f && (
        <p>
          This scenario has no observed fire. Select a scenario with fire to
          forecast, simulate or plan containment.
        </p>
      )}
      {!prevent && !contain && (
        <section className="metrics">
          <Metric
            icon={Flame}
            color="red"
            label="Initial fire area"
            value={area(initial)}
            unit="km²"
          >
            <small className="note">
              {f.initial_burned_cells} initial cells
            </small>
          </Metric>
          <Metric
            icon={Scan}
            color="orange"
            label="Projected area"
            value={area(forecastArea)}
            unit="km²"
          >
            <small className="note">
              {h ? label + " forecast" : "Initial extent"}
            </small>
          </Metric>
          <Metric
            icon={TrendingUp}
            color="purple"
            label="Growth probability"
            value={h ? pct(h.growth_probability) : "—"}
          >
            <small className="note">
              {h ? "By " + label : "Select a horizon"}
            </small>
            {h && (
              <div className="metric-bar" aria-hidden="true">
                <i style={{ width: `${Math.max(0, Math.min(100, 100 * h.growth_probability))}%` }} />
              </div>
            )}
          </Metric>
          <Metric
            icon={Layers}
            color="teal"
            label="New burn cells"
            value={h?.new_burned_cells ?? 0}
            unit="cells"
          >
            <small className="note">
              {area(h?.new_burned_area_km2 ?? 0)} km² additional
            </small>
          </Metric>
        </section>
      )}
      <div className="layout">
        <article className="mapCard">
          <h2>
            <span>
              <MapIcon size={18} />
              {prevent
                ? "Susceptibility map"
                : contain
                  ? fleet.length
                    ? "Fleet positions and initial fire"
                    : "Initial fire perimeter"
                  : "Fire spread map"}
            </span>
            {!prevent && !contain && (
              <div className="tabs">
                {[0, ...f.horizons.map((z) => z.horizon_hours)].map((v, i) => (
                  <button
                    key={i}
                    className={index === i ? "active" : ""}
                    aria-pressed={index === i}
                    onClick={() => setIndex(i)}
                  >
                    {v ? "+" + v + "h" : "Initial"}
                  </button>
                ))}
              </div>
            )}
          </h2>
          <Terrain
            env={env}
            fleet={fleet}
            horizon={!contain && h}
            risk={prevent && risk}
          />
          <div className="caption">
            <span>
              <Mountain size={15} />
              64 × 64 grid · 100 m resolution
            </span>
            <span>{env.spatial.crs}</span>
          </div>
        </article>
        <div className="stack">
          {prevent ? (
            <Risk risk={risk} />
          ) : contain ? (
            <Contain
              onFleet={setFleet}
              online={online}
              id={env.scenario_id}
              handover={handover}
              onClearHandover={onClearHandover}
            />
          ) : (
            <Chart forecast={f} index={index} select={setIndex} />
          )}
          {(!contain || prevent) && <Weather env={env} />}
        </div>
      </div>
      {page === "forecast" && f && (
        <article className="panel details">
          <h2>
            Forecast horizons <small>{f.model_id}</small>
          </h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Horizon",
                    "Projected area",
                    "New area",
                    "Growth probability",
                    "Mean entropy",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {f.horizons.map((row) => (
                  <tr key={row.horizon_hours}>
                    <td>+{row.horizon_hours}h</td>
                    <td>{area(row.cumulative_burned_area_km2)} km²</td>
                    <td>{area(row.new_burned_area_km2)} km²</td>
                    <td>{pct(row.growth_probability)}</td>
                    <td>{area(row.mean_uncertainty_bits)} bits</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Forecasts exclude suppression. Entropy measures pixel ambiguity.
          </p>
        </article>
      )}
      {page === "overview" && (
        <section className="links">
          {[
            [1, "Compare susceptibility across the grid"],
            [2, "Inspect predicted fire growth"],
            [3, "Evaluate firefighting resources"],
          ].map(([i, desc]) => {
            const [slug, name, Icon] = pages[i];
            return (
              <a href={"#" + slug} key={slug}>
                <Icon size={20} />
                <div>
                  {name}
                  <small>{desc}</small>
                </div>
                <ArrowRight size={17} />
              </a>
            );
          })}
        </section>
      )}
    </>
  );
}
function App() {
  const [[page, , , heading], setRoute] = useState(route),
    [online, setOnline] = useState(null),
    [catalog, setCatalog] = useState([]),
    [id, setId] = useState(historical),
    [data, setData] = useState(),
    [error, setError] = useState(""),
    [settings, setSettings] = useState(false),
    [riskRunSignal, setRiskRunSignal] = useState(0),
    [riskMeta, setRiskMeta] = useState({
      busy: false,
      hasBbox: true,
      subtitle: "Kelly Fire — Historical Replay · Pre-fire 2023-08-14 · CFFDRS/FWI v3",
    }),
    [preventToReactHandover, setPreventToReactHandover] = useState(null),
    [reactRunSignal, setReactRunSignal] = useState(0),
    [reactBrowseSignal, setReactBrowseSignal] = useState(0),
    [reactMeta, setReactMeta] = useState({
      subtitle: "Historical PyroStack forecasting (2019 / 2023) · production REACT",
      canRun: false,
      busy: false,
      modePill: "Causal replay",
      isRetrospective: false,
      cachePill: null,
    }),
    [containHandover, setContainHandover] = useState(() => {
      try {
        const raw = sessionStorage.getItem("fireline_react_handover");
        return raw ? JSON.parse(raw) : null;
      } catch {
        return null;
      }
    });
  const handlePreventToReact = (ho) => {
    setPreventToReactHandover(ho);
    location.hash = "#forecast";
  };
  const clearPreventToReact = () => setPreventToReactHandover(null);
  const handleHandoverToContain = (ho) => {
    setContainHandover(ho);
    try {
      sessionStorage.setItem("fireline_react_handover", JSON.stringify(ho));
    } catch {}
    location.hash = "#contain";
  };
  const clearHandover = () => {
    setContainHandover(null);
    try {
      sessionStorage.removeItem("fireline_react_handover");
    } catch {}
  };
  useEffect(() => {
    const change = () => {
      setRoute(route());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    api("scenarios")
      .then((list) => {
        const names = list.map((v) => v.scenario_id);
        if (!names.length) throw Error("No scenarios");
        setCatalog(names);
        setId(names.includes(historical) ? historical : names[0]);
        setOnline(true);
      })
      .catch(() => {
        setCatalog(samples);
        setOnline(false);
      });
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    if (online === null) return;
    let active = true;
    setData(null);
    setError("");
    load(id, online)
      .then((d) => {
        if (active) setData(d);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [id, online]);
  const env = data?.env;
  return (
    <>
      <header>
        <div className="bar">
          <a href="#overview" className="brand">
            <svg width="30" height="36" viewBox="0 0 32 38">
              <path
                fill="#ff5829"
                d="M15 0C17 11 0 15 3 27Q5 35 14 37C6 29 19 23 18 15Q30 25 20 37C39 31 29 11 15 0Z"
              />
              <path fill="#ffab35" d="M17 25Q9 34 17 37Q23 34 17 25" />
            </svg>
            FIRELINE
          </a>
          <div className="navTitle">Workspace</div>
          <nav aria-label="Workspace">
            {pages.map(([key, label, Icon]) => (
              <a
                key={key}
                href={"#" + key}
                aria-current={page === key ? "page" : undefined}
              >
                <Icon size={17} />
                <span>{label}</span>
              </a>
            ))}
          </nav>
          <div className="ridge" aria-hidden="true" />
          <div className="connection">
            <button className="status" onClick={() => setSettings(true)}>
              <i className={online ? "connected" : ""} />
              {online === null
                ? "Connecting"
                : online
                  ? "API connected"
                  : "Recorded data"}
            </button>
            <button
              className="settings"
              aria-label="Connection settings"
              onClick={() => setSettings(true)}
            >
              <Settings2 size={19} />
            </button>
          </div>
        </div>
      </header>
      <main className={page === "forecast" ? "rf-main-compact" : ""}>
        <div className={"heading" + (page === "forecast" ? " rf-heading-compact" : "")}>
          <div>
            <h1>{heading}</h1>
            <div className="meta">
              {page === "blackout" ? (
                <>
                  <Clock3 size={15} />
                  Synthetic mission · 64×64 @ 100 m · 10-min step · row 0 = SOUTH
                </>
              ) : page === "contain" ? (
                <>
                  <Clock3 size={15} />
                  Autonomous multi-agent optimization · matched uncontrolled vs controlled simulation
                </>
              ) : page === "forecast" ? (
                <>
                  <Clock3 size={15} />
                  {reactMeta.subtitle}
                  <span>·</span>
                  <span
                    className={
                      "pg-fresh-pill" +
                      (reactMeta.isRetrospective ? " stale" : "")
                    }
                  >
                    {reactMeta.modePill}
                  </span>
                  {reactMeta.cachePill && (
                    <span className="pg-fresh-pill stale">
                      {reactMeta.cachePill}
                    </span>
                  )}
                </>
              ) : page === "risk" ? (
                <>
                  <Clock3 size={15} />
                  {riskMeta.subtitle || "Kelly Fire — Historical Replay · CFFDRS/FWI v3"}
                  {riskMeta.freshness && (
                    <>
                      <span>·</span>
                      <span
                        className={
                          "pg-fresh-pill" + (riskMeta.isStale ? " stale" : "")
                        }
                      >
                        {riskMeta.freshness}
                      </span>
                    </>
                  )}
                </>
              ) : (
                env && (
                  <>
                    <Clock3 size={15} />
                    {time(env.forecast_issue_time_utc)}
                    <span>·</span>
                    {env.data_origin === "historical_observation"
                      ? "Historical incident"
                      : "Synthetic scenario"}
                  </>
                )
              )}
            </div>
          </div>
          {page === "forecast" ? (
            !reactMeta.hideHistoricalButtons && (
              <div className="row">
                <button
                  className="rf-hdr-btn"
                  disabled={online !== true}
                  onClick={() => setReactBrowseSignal((n) => n + 1)}
                >
                  <MapPin size={15} />
                  Incidents
                </button>
                <button
                  className="primary"
                  disabled={!reactMeta.canRun || reactMeta.busy || online !== true}
                  onClick={() => setReactRunSignal((n) => n + 1)}
                >
                  <Play fill="currentColor" size={15} />
                  {reactMeta.busy ? "Running…" : "Run forecast"}
                </button>
              </div>
            )
          ) : page === "risk" ? (
            <div className="row">
              <button
                className="primary"
                disabled={riskMeta.busy || !riskMeta.hasBbox || online !== true}
                onClick={() => setRiskRunSignal((n) => n + 1)}
              >
                <Play fill="currentColor" size={15} />
                {riskMeta.busy ? "Analyzing…" : "Run risk analysis"}
              </button>
            </div>
          ) : page !== "blackout" && page !== "contain" && (
            <div className="row">
              <label className="picker">
                <MapPin size={17} />
                <select
                  aria-label="Scenario"
                  value={id}
                  onChange={(e) => setId(e.target.value)}
                >
                  {catalog.map((k) => (
                    <option key={k} value={k}>
                      {title(k)}
                    </option>
                  ))}
                </select>
                <ChevronDown size={16} />
              </label>
              {page !== "simulation" && data?.forecast && (
                <a className="primary" href="#simulation">
                  <Play fill="currentColor" size={15} />
                  {online ? "Run simulation" : "Replay simulation"}
                </a>
              )}
            </div>
          )}
        </div>
        {page === "blackout" ? (
          <Blackout online={online === true} />
        ) : page === "contain" ? (
          <ContainWorkspace
            online={online}
            handover={containHandover}
            onClearHandover={clearHandover}
          />
        ) : page === "forecast" ? (
          <ReactForecast
            online={online === true}
            runSignal={reactRunSignal}
            browseSignal={reactBrowseSignal}
            onStatusChange={setReactMeta}
            onHandoverToContain={handleHandoverToContain}
            preventHandover={preventToReactHandover}
            onConsumePreventHandover={clearPreventToReact}
          />
        ) : page === "risk" ? (
          <PreventRegion
            online={online === true}
            runSignal={riskRunSignal}
            onStatusChange={setRiskMeta}
            onContinueToSatellite={handlePreventToReact}
          />
        ) : error ? (
          <article role="alert" className="panel">
            {error} <button onClick={() => location.reload()}>Retry</button>
          </article>
        ) : data ? (
          <Dashboard
            key={id + page}
            page={page}
            data={data}
            online={online}
            handover={containHandover}
            onClearHandover={clearHandover}
          />
        ) : (
          <div className="loading">
            <Activity />
            Loading scenario…
          </div>
        )}
        {env && page !== "blackout" && page !== "risk" && page !== "forecast" && page !== "contain" && (
          <footer>
            <span>
              {env.scenario_id} ·{" "}
              {env.source_dataset === "PyroStack" ? (
                <a href="https://zenodo.org/records/20434804">
                  PyroStack by Kondur et al. · CC BY 4.0
                </a>
              ) : (
                env.source_dataset
              )}
            </span>
            <span>Research simulation · For analysis only</span>
          </footer>
        )}
      </main>
      {settings && (
        <div className="backdrop" onClick={() => setSettings(false)}>
          <form
            role="dialog"
            aria-modal="true"
            onKeyDown={(event) => {
              if (event.key === "Escape") setSettings(false);
            }}
            aria-label="Connection settings"
            onClick={(e) => e.stopPropagation()}
            onSubmit={(e) => {
              e.preventDefault();
              sessionStorage.setItem("token", e.target.token.value.trim());
              location.reload();
            }}
          >
            <h2>
              Connection settings{" "}
              <button
                type="button"
                aria-label="Close"
                onClick={() => setSettings(false)}
              >
                <X size={18} />
              </button>
            </h2>
            <p>
              {online
                ? "Connected to the FIRELINE API."
                : "The API is unavailable or requires authentication. Showing bundled model results for two scenarios."}
            </p>
            <label>
              API token
              <input
                autoFocus
                name="token"
                type="password"
                placeholder="Optional on localhost"
                defaultValue={sessionStorage.getItem("token") || ""}
              />
            </label>
            <p>
              Stored in this tab for this session. Reconnecting reloads the
              dashboard.
            </p>
            <button className="primary">Save and reconnect</button>
          </form>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
