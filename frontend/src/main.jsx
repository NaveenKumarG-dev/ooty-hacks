import React, { useState, useEffect, useCallback } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/manrope";
import "@fontsource-variable/jetbrains-mono";
import {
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
import Blackout from "./Blackout";
import PreventRegion from "./PreventRegion";
import ReactForecast from "./ReactForecast";
import ContainWorkspace from "./ContainWorkspace";
import "./style.css";

const PRODUCT_NAME = "PYROSENTINEL";
const PRODUCT_SUBTITLE = "Autonomous Wildfire Intelligence & Containment System";
const PRODUCT_TAGLINE = "Predict the risk. Detect the fire. Optimize the response.";

const pages = [
  ["risk", "Risk analysis", ShieldAlert, "Risk analysis (PREVENT)"],
  ["forecast", "Forecast", ChartSpline, "Spread forecast (REACT)"],
  ["contain", "Containment", ShieldCheck, "Containment planning"],
  ["blackout", "BLACKOUT", Radio, "THE BLACKOUT mission"],
];

const REDIRECTS = {
  "": "risk",
  overview: "risk",
  "mission-control": "risk",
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

  // Live backend diagnostics displayed inside the bottom-left API connection dialog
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

  // PREVENT state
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

  // Hash routing + compatibility redirects ("", #overview, #mission-control -> #risk; #simulation -> #contain)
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

  // Live backend health + real capability discovery for the connection diagnostics popover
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
        setSysStatus({
          preventReady: false,
          detectorReady: false,
          reactReady: false,
          containReady: false,
          blackoutReady: false,
          mudumalaiPreventCached: false,
          kellyPreventCached: false,
          kellySatCached: false,
        });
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
    document.title = `${PRODUCT_NAME} — ${heading}${modeSuffix}`;
  }, [page, heading, riskMeta.mode]);

  const diagRows = [
    ["Backend API", online === true ? "Connected" : online === false ? "Offline" : "Checking…", online === true ? "ok" : online === false ? "err" : "neutral"],
    ["PREVENT (CFFDRS v3)", sysStatus.preventReady ? "Available" : "Unavailable", sysStatus.preventReady ? "ok" : "neutral"],
    ["SegFormerWildfire v1.1", sysStatus.detectorReady ? "Model loaded" : "Unavailable", sysStatus.detectorReady ? "ok" : "neutral"],
    ["REACT Forecast", sysStatus.reactReady ? "Available" : "Unavailable", sysStatus.reactReady ? "ok" : "neutral"],
    ["CONTAIN Planner", sysStatus.containReady ? "Available" : "Unavailable", sysStatus.containReady ? "ok" : "neutral"],
    ["BLACKOUT (PS 01)", sysStatus.blackoutReady ? "Mission ready" : "Unavailable", sysStatus.blackoutReady ? "warn" : "neutral"],
    ["Mudumalai weather cache", sysStatus.mudumalaiPreventCached ? "Cached" : "Live fetch required", sysStatus.mudumalaiPreventCached ? "ok" : "neutral"],
    ["Kelly offline source cache", sysStatus.kellyPreventCached && sysStatus.kellySatCached ? "Ready (ERA5 + S2)" : "Incomplete", sysStatus.kellyPreventCached && sysStatus.kellySatCached ? "ok" : "warn"],
  ];

  return (
    <>
      <header>
        <div className="bar">
          <a href="#risk" className="brand" title={`${PRODUCT_NAME} — ${PRODUCT_SUBTITLE}`}>
            <svg width="26" height="31" viewBox="0 0 32 38" aria-hidden="true">
              <path
                fill="#ff5829"
                d="M15 0C17 11 0 15 3 27Q5 35 14 37C6 29 19 23 18 15Q30 25 20 37C39 31 29 11 15 0Z"
              />
              <path fill="#ffab35" d="M17 25Q9 34 17 37Q23 34 17 25" />
            </svg>
            <span className="brand-word">{PRODUCT_NAME}</span>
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
            <button
              className="status"
              data-testid="api-diagnostics-trigger"
              onClick={() => setSettings(true)}
            >
              <i className={online ? "connected" : ""} />
              {online === null
                ? "Connecting"
                : online
                  ? "API connected"
                  : "Backend offline"}
            </button>
            <button
              className="settings"
              aria-label="Connection and system diagnostics"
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
            {page === "risk" && (
              <div className="brand-eyebrow" data-testid="brand-eyebrow">
                <b>{PRODUCT_NAME}</b>
                <span className="brand-eyebrow-sep">·</span>
                <span>{PRODUCT_SUBTITLE}</span>
                <span className="brand-eyebrow-sep">—</span>
                <em>{PRODUCT_TAGLINE}</em>
              </div>
            )}
            <h1>{heading}</h1>
            <div className="meta">
              {page === "blackout" ? (
                <>
                  <Clock3 size={15} />
                  Synthetic mission · 64×64 @ 100 m · 10-min step · row 0 = SOUTH
                </>
              ) : page === "contain" ? (
                <>
                  Compare autonomous firefighting strategies against an uncontrolled baseline.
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
        ) : (
          <PreventRegion
            online={online === true}
            runSignal={riskRunSignal}
            onStatusChange={setRiskMeta}
            onContinueToSatellite={handlePreventToReact}
          />
        )}
      </main>
      {settings && (
        <div className="backdrop" onClick={() => setSettings(false)}>
          <form
            role="dialog"
            aria-modal="true"
            data-testid="api-diagnostics-dialog"
            onKeyDown={(event) => {
              if (event.key === "Escape") setSettings(false);
            }}
            aria-label="Connection and system diagnostics"
            onClick={(e) => e.stopPropagation()}
            onSubmit={(e) => {
              e.preventDefault();
              sessionStorage.setItem("token", e.target.token.value.trim());
              location.reload();
            }}
          >
            <h2>
              System diagnostics{" "}
              <button
                type="button"
                aria-label="Close"
                onClick={() => setSettings(false)}
              >
                <X size={18} />
              </button>
            </h2>
            <div className="diag-brand">
              <b>{PRODUCT_NAME}</b> · {PRODUCT_SUBTITLE}
              <span>{PRODUCT_TAGLINE}</span>
            </div>
            <div className="diag-list" aria-label="Service and cache status">
              {diagRows.map(([label, val, tone]) => (
                <div className="diag-row" key={label}>
                  <span>{label}</span>
                  <b>
                    <i className={`diag-dot ${tone}`} aria-hidden="true" />
                    {val}
                  </b>
                </div>
              ))}
            </div>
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
              Local availability check only — does not represent continuous real-world monitoring.
            </p>
            <button className="primary">Save and reconnect</button>
          </form>
        </div>
      )}
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
