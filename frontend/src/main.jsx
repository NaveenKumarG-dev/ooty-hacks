import React, { useState, useEffect, useCallback } from "react";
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
  X,
  Clock3,
  Radio,
} from "lucide-react";
import { api } from "./data";
import MissionControl from "./MissionControl";
import Blackout from "./Blackout";
import PreventRegion from "./PreventRegion";
import ReactForecast from "./ReactForecast";
import ContainWorkspace from "./ContainWorkspace";
import "./style.css";

const pages = [
  ["mission-control", "Mission Control", LayoutDashboard, "Mission Control"],
  ["risk", "Risk analysis", ShieldAlert, "Risk analysis (PREVENT)"],
  ["forecast", "Forecast", ChartSpline, "Spread forecast (REACT)"],
  ["contain", "Containment", ShieldCheck, "Containment planning (CONTAIN)"],
  ["blackout", "BLACKOUT", Radio, "THE BLACKOUT mission"],
];

const REDIRECTS = {
  "": "mission-control",
  overview: "mission-control",
  simulation: "contain",
};

function resolveRoute(rawHash) {
  const slug = (rawHash || "").replace(/^#/, "").trim().toLowerCase();
  const target = Object.prototype.hasOwnProperty.call(REDIRECTS, slug)
    ? REDIRECTS[slug]
    : slug;
  return pages.find((p) => p[0] === target) || pages[0];
}

function App() {
  const [[page, , , heading], setRoute] = useState(() => resolveRoute(location.hash));
  const [online, setOnline] = useState(null);
  const [settings, setSettings] = useState(false);

  // Live system/capability status for Mission Control (no fabricated monitoring states)
  const [sysStatus, setSysStatus] = useState({
    preventReady: false,
    detectorReady: false,
    reactReady: false,
    containReady: false,
    blackoutReady: false,
    mudumalaiPreventCached: false,
    kellyPreventCached: false,
    kellySatCached: false,
  });

  // Session-only genuine analysis results (empty until executed in this browser session)
  const [sessionResults, setSessionResults] = useState({
    prevent: null,
    reactDetection: null,
    reactForecast: null,
    contain: null,
  });
  const [kellyProgress, setKellyProgress] = useState({
    prevent: false,
    detect: false,
    forecast: false,
    contain: false,
  });

  // PREVENT state & launch mode
  const [preventRequestedMode, setPreventRequestedMode] = useState(null);
  const [riskRunSignal, setRiskRunSignal] = useState(0);
  const [riskMeta, setRiskMeta] = useState({
    mode: "current",
    busy: false,
    hasBbox: true,
    subtitle: "Current conditions · Mudumalai (proposed BBOX) · CFFDRS/FWI v3",
  });

  // REACT & CONTAIN handovers
  const [preventToReactHandover, setPreventToReactHandover] = useState(null);
  const [reactRunSignal, setReactRunSignal] = useState(0);
  const [reactBrowseSignal, setReactBrowseSignal] = useState(0);
  const [reactMeta, setReactMeta] = useState({
    subtitle: "Historical PyroStack forecasting (2019 / 2023) · production REACT",
    canRun: false,
    busy: false,
    modePill: "Causal replay",
    isRetrospective: false,
    cachePill: null,
  });
  const [containHandover, setContainHandover] = useState(() => {
    try {
      const raw = sessionStorage.getItem("fireline_react_handover");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });

  const navigate = useCallback((hash) => {
    const clean = hash.startsWith("#") ? hash : "#" + hash;
    if (location.hash !== clean) location.hash = clean;
    else setRoute(resolveRoute(clean));
  }, []);

  const handleLaunchCurrent = useCallback(() => {
    setPreventRequestedMode("current");
    navigate("#risk");
  }, [navigate]);

  const handleLaunchHistorical = useCallback(() => {
    setPreventRequestedMode("historical");
    navigate("#risk");
  }, [navigate]);

  const consumePreventMode = useCallback(() => setPreventRequestedMode(null), []);

  const handlePreventResult = useCallback((summary) => {
    setSessionResults((prev) => ({ ...prev, prevent: summary }));
    if (summary?.mode === "historical" && summary?.isKelly) {
      setKellyProgress((prev) => ({ ...prev, prevent: true }));
    }
  }, []);

  const handleDetectionResult = useCallback((summary) => {
    setSessionResults((prev) => ({ ...prev, reactDetection: summary }));
    if (summary?.isKelly) {
      setKellyProgress((prev) => ({ ...prev, detect: true }));
    }
  }, []);

  const handleForecastResult = useCallback((summary) => {
    setSessionResults((prev) => ({ ...prev, reactForecast: summary }));
    if (summary?.isKelly) {
      setKellyProgress((prev) => ({ ...prev, forecast: true }));
    }
  }, []);

  const handleContainResult = useCallback((summary) => {
    setSessionResults((prev) => ({ ...prev, contain: summary }));
    if (summary?.isKelly) {
      setKellyProgress((prev) => ({ ...prev, contain: true }));
    }
  }, []);

  const handlePreventToReact = useCallback(
    (ho) => {
      setPreventToReactHandover(ho);
      navigate("#forecast");
    },
    [navigate],
  );
  const clearPreventToReact = useCallback(() => setPreventToReactHandover(null), []);

  const handleHandoverToContain = useCallback(
    (ho) => {
      setContainHandover(ho);
      try {
        sessionStorage.setItem("fireline_react_handover", JSON.stringify(ho));
      } catch {}
      navigate("#contain");
    },
    [navigate],
  );
  const clearHandover = useCallback(() => {
    setContainHandover(null);
    try {
      sessionStorage.removeItem("fireline_react_handover");
    } catch {}
  }, []);

  // Hash routing + compatibility redirects (#overview -> #mission-control, #simulation -> #contain)
  useEffect(() => {
    const syncHash = () => {
      const raw = (location.hash || "").replace(/^#/, "").trim().toLowerCase();
      if (Object.prototype.hasOwnProperty.call(REDIRECTS, raw)) {
        const dest = "#" + REDIRECTS[raw];
        if (location.hash !== dest) {
          history.replaceState(null, "", dest);
        }
      }
      setRoute(resolveRoute(location.hash));
      window.scrollTo(0, 0);
    };
    syncHash();
    window.addEventListener("hashchange", syncHash);
    return () => window.removeEventListener("hashchange", syncHash);
  }, []);

  // Live backend health + real capability discovery (zero synthetic fallback execution)
  useEffect(() => {
    let active = true;
    async function probe() {
      try {
        const h = await api("health");
        if (!active) return;
        setOnline(true);
        const [prevDef, satCaps, contCaps, boCaps] = await Promise.all([
          api("prevent/region/default").catch(() => null),
          api("react/satellite/capabilities").catch(() => null),
          api("contain/interactive/capabilities").catch(() => null),
          api("blackout/release-profiles").catch(() => null),
        ]);
        if (!active) return;
        setSysStatus({
          preventReady: Boolean(prevDef),
          detectorReady: Boolean(satCaps?.detection_model) && Boolean(h?.models_loaded !== false),
          reactReady: Boolean(satCaps?.forecast_engines?.length),
          containReady: Boolean(contCaps?.engines?.length),
          blackoutReady: Boolean(boCaps?.selected_blackout_profile || boCaps?.profiles),
          mudumalaiPreventCached: Boolean(prevDef?.mudumalai_preset?.cache?.cached),
          kellyPreventCached: Boolean(prevDef?.cache?.cached),
          kellySatCached: Boolean(satCaps?.default_scenario?.source_imagery_cached),
        });
      } catch {
        if (!active) return;
        setOnline(false);
        setSysStatus((prev) => ({
          ...prev,
          preventReady: false,
          detectorReady: false,
          reactReady: false,
          containReady: false,
          blackoutReady: false,
        }));
      }
    }
    probe();
    return () => {
      active = false;
    };
  }, []);

  // Keep browser document title aligned with active workspace & PREVENT mode
  useEffect(() => {
    const modeSuffix =
      page === "risk"
        ? riskMeta.mode === "historical"
          ? " · Historical replay"
          : " · Current conditions"
        : "";
    document.title = `FIRELINE — ${heading}${modeSuffix}`;
  }, [page, heading, riskMeta.mode]);

  return (
    <>
      <header>
        <div className="bar">
          <a href="#mission-control" className="brand">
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
                  : "Backend offline"}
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
              {page === "mission-control" ? (
                <>
                  <Clock3 size={15} />
                  Wildfire intelligence workspace · real capabilities &amp; session results only
                </>
              ) : page === "blackout" ? (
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
              ) : (
                <>
                  <Clock3 size={15} />
                  {riskMeta.subtitle || "Current conditions · CFFDRS/FWI v3"}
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
          ) : null}
        </div>

        {page === "mission-control" ? (
          <MissionControl
            online={online}
            sysStatus={sysStatus}
            sessionResults={sessionResults}
            kellyProgress={kellyProgress}
            onLaunchCurrent={handleLaunchCurrent}
            onLaunchHistorical={handleLaunchHistorical}
            onNavigate={navigate}
          />
        ) : page === "blackout" ? (
          <Blackout online={online === true} />
        ) : page === "contain" ? (
          <ContainWorkspace
            online={online}
            handover={containHandover}
            onClearHandover={clearHandover}
            onRunComplete={handleContainResult}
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
            onDetectionComplete={handleDetectionResult}
            onForecastComplete={handleForecastResult}
          />
        ) : (
          <PreventRegion
            online={online === true}
            runSignal={riskRunSignal}
            requestedMode={preventRequestedMode}
            onModeConsumed={consumePreventMode}
            onStatusChange={setRiskMeta}
            onContinueToSatellite={handlePreventToReact}
            onResultChange={handlePreventResult}
          />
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
                : "The local FastAPI backend is unavailable or requires authentication. Start uvicorn on port 8000 to execute genuine analyses (no synthetic placeholders are shown)."}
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
