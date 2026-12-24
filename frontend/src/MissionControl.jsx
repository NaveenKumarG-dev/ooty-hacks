import React from "react";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock3,
  Cpu,
  Database,
  Flame,
  History,
  Radio,
  Satellite,
  ShieldAlert,
  ShieldCheck,
  WifiOff,
} from "lucide-react";

const fmt = (v, d = 2) =>
  v === null || v === undefined || !Number.isFinite(Number(v)) ? "—" : Number(v).toFixed(d);

function StatusTile({ label, state, detail, tone = "neutral" }) {
  return (
    <article className={`mc-status-tile ${tone}`}>
      <div className="mc-st-head">
        <span>{label}</span>
        <i className={`mc-dot ${tone}`} aria-hidden="true" />
      </div>
      <b>{state}</b>
      <small>{detail}</small>
    </article>
  );
}

export default function MissionControl({
  online,
  sysStatus,
  sessionResults,
  kellyProgress,
  onLaunchCurrent,
  onLaunchHistorical,
  onNavigate,
}) {
  const preventRes = sessionResults?.prevent;
  const detectRes = sessionResults?.reactDetection;
  const fcRes = sessionResults?.reactForecast;
  const containRes = sessionResults?.contain;

  const kellyCacheReady = !!(sysStatus?.kellyPreventCached && sysStatus?.kellySatCached);
  const mudCacheReady = !!sysStatus?.mudumalaiPreventCached;

  const progressSteps = [
    { id: "prevent", label: "PREVENT", sub: "2023-08-14 ERA5", done: !!kellyProgress?.prevent, href: "#risk" },
    { id: "detect", label: "REACT Detection", sub: "S2B 2023-08-15", done: !!kellyProgress?.detect, href: "#forecast" },
    { id: "forecast", label: "REACT Forecast", sub: "+48h hybrid", done: !!kellyProgress?.forecast, href: "#forecast" },
    { id: "contain", label: "CONTAIN", sub: "T0 matched sim", done: !!kellyProgress?.contain, href: "#contain" },
  ];

  return (
    <div className="mc-page">
      {/* Primary Launch Actions */}
      <section className="mc-launch-grid" aria-label="Primary workflows">
        <article className="panel mc-launch-card">
          <div className="mc-lc-top">
            <span className="mc-lc-tag teal"><Clock3 size={13} /> Current conditions</span>
            <span className="mc-lc-sub">
              {mudCacheReady ? "Source cached" : online ? "Live API fetch" : "Offline"}
            </span>
          </div>
          <h2>Current wildfire assessment</h2>
          <p>
            Open <b>PREVENT</b> in <b>Current conditions</b> mode anchored to the verified{" "}
            Mudumalai proposed BBOX (Tamil Nadu, India) for CFFDRS/FWI environmental danger and
            supported forecast horizons (0–96 h).
          </p>
          <div className="mc-lc-foot">
            <span className="mc-lc-note">
              External internet required for live or uncached regions.
            </span>
            <button
              type="button"
              className="primary mc-launch-btn"
              data-testid="mc-launch-current"
              onClick={onLaunchCurrent}
            >
              Start current assessment <ArrowRight size={15} />
            </button>
          </div>
        </article>

        <article className="panel mc-launch-card highlight">
          <div className="mc-lc-top">
            <span className="mc-lc-tag orange"><History size={13} /> Historical replay</span>
            <span className="mc-lc-sub">
              {kellyCacheReady ? "Offline source ready" : "Cache check pending"}
            </span>
          </div>
          <h2>Historical wildfire lifecycle demonstration</h2>
          <p>
            Launch the verified <b>Kelly Fire (2023)</b> curated replay: pre-fire ERA5 danger{" "}
            (<code>2023-08-14</code>) → Sentinel-2 detection (<code>2023-08-15</code>) → hybrid spread{" "}
            forecast → early-intervention <b>T0</b> containment simulation.
          </p>
          <div className="mc-lc-foot">
            <span className="mc-lc-note">
              Cached raw inputs · live CPU model inference.
            </span>
            <button
              type="button"
              className="primary mc-launch-btn"
              data-testid="mc-launch-historical"
              onClick={onLaunchHistorical}
            >
              Launch Kelly Fire replay <ArrowRight size={15} />
            </button>
          </div>
        </article>
      </section>

      {/* Real System & Capability Status */}
      <section className="mc-section" aria-label="System status">
        <div className="mc-sec-head">
          <h2>System availability</h2>
          <small>
            Live checks from backend health &amp; capabilities endpoints — does not indicate continuous real-world monitoring.
          </small>
        </div>
        <div className="mc-status-grid">
          <StatusTile
            label="Backend API"
            state={online === true ? "Connected" : online === false ? "Unavailable" : "Checking…"}
            detail={online === true ? "FastAPI localhost service" : "Start uvicorn on :8000"}
            tone={online === true ? "ok" : online === false ? "err" : "neutral"}
          />
          <StatusTile
            label="PREVENT (CFFDRS v3)"
            state={sysStatus?.preventReady ? "Engine available" : online ? "Loading…" : "Offline"}
            detail={
              sysStatus?.preventReady
                ? `Mudumalai: ${mudCacheReady ? "cached" : "live only"} · Kelly: ${sysStatus?.kellyPreventCached ? "cached" : "missing"}`
                : "Awaiting endpoint"
            }
            tone={sysStatus?.preventReady ? "ok" : "neutral"}
          />
          <StatusTile
            label="Satellite Detector"
            state={sysStatus?.detectorReady ? "Model loaded" : online ? "Unavailable" : "Offline"}
            detail={
              sysStatus?.detectorReady
                ? `SegFormerWildfire v1.1 · Kelly S2: ${sysStatus?.kellySatCached ? "cached" : "uncached"}`
                : "6-band 20 m CPU detector"
            }
            tone={sysStatus?.detectorReady ? "ok" : "neutral"}
          />
          <StatusTile
            label="REACT Forecast"
            state={sysStatus?.reactReady ? "Model available" : online ? "Unavailable" : "Offline"}
            detail={sysStatus?.reactReady ? "phase3_v1 (CONUS FBFM40) + 3 physics" : "Spread forecasting"}
            tone={sysStatus?.reactReady ? "ok" : "neutral"}
          />
          <StatusTile
            label="CONTAIN Planner"
            state={sysStatus?.containReady ? "Engine available" : online ? "Unavailable" : "Offline"}
            detail={sysStatus?.containReady ? "aniso / grouped · rolling MILP" : "Multi-agent optimizer"}
            tone={sysStatus?.containReady ? "ok" : "neutral"}
          />
          <StatusTile
            label="BLACKOUT (Bonus PS 01)"
            state={sysStatus?.blackoutReady ? "Mission ready" : online ? "Unavailable" : "Offline"}
            detail={sysStatus?.blackoutReady ? "Independent synthetic benchmark" : "Partial observability"}
            tone={sysStatus?.blackoutReady ? "warn" : "neutral"}
          />
        </div>
      </section>

      {/* Kelly Fire Historical Lifecycle Progress Tracker */}
      <section className="panel mc-progress-panel" aria-label="Kelly Fire lifecycle progress">
        <div className="mc-sec-head" style={{ marginBottom: 10 }}>
          <h2>Kelly Fire lifecycle progress <small>(current session)</small></h2>
          <small>Stages turn green only after genuine execution completes for Kelly Fire.</small>
        </div>
        <div className="mc-stepper">
          {progressSteps.map((st, idx) => (
            <React.Fragment key={st.id}>
              <button
                type="button"
                className={`mc-step ${st.done ? "done" : ""}`}
                onClick={() => (st.id === "prevent" ? onLaunchHistorical() : onNavigate(st.href))}
              >
                <span className="mc-step-ico">
                  {st.done ? <CheckCircle2 size={15} /> : <b>{idx + 1}</b>}
                </span>
                <span className="mc-step-txt">
                  <b>{st.label}</b>
                  <small>{st.sub}</small>
                </span>
              </button>
              {idx < progressSteps.length - 1 && <span className="mc-step-sep" aria-hidden="true">→</span>}
            </React.Fragment>
          ))}
        </div>
      </section>

      {/* Latest Genuine Session Analysis Results */}
      <section className="mc-section" aria-label="Latest session analysis results">
        <div className="mc-sec-head">
          <h2>Latest session results</h2>
          <small>Displays only analyses executed in this browser session — no synthetic placeholders.</small>
        </div>
        <div className="mc-results-grid">
          {/* PREVENT */}
          <article className="panel mc-res-card">
            <div className="mc-rc-head">
              <b><ShieldAlert size={15} /> PREVENT</b>
              <button type="button" className="pg-link-btn" onClick={() => onNavigate("#risk")}>
                Open workspace →
              </button>
            </div>
            {preventRes ? (
              <div className="mc-rc-rows">
                <div><span>Region</span><b>{preventRes.region_label}</b></div>
                <div><span>Mode / date</span><b>{preventRes.mode === "historical" ? "Historical" : "Current"} · {preventRes.analysis_date}</b></div>
                <div><span>FWI danger</span><b>{fmt(preventRes.fwi, 2)} · {preventRes.fwi_class_label}</b></div>
                <div><span>Data source</span><b>{preventRes.data_origin}</b></div>
                <div><span>Ignition prob.</span><b>Unavailable (null)</b></div>
              </div>
            ) : (
              <div className="mc-rc-empty">
                <span>No PREVENT analysis executed in this session yet.</span>
                <button type="button" className="ct-mini-btn" onClick={onLaunchCurrent}>
                  Run current assessment
                </button>
              </div>
            )}
          </article>

          {/* REACT */}
          <article className="panel mc-res-card">
            <div className="mc-rc-head">
              <b><Satellite size={15} /> REACT</b>
              <button type="button" className="pg-link-btn" onClick={() => onNavigate("#forecast")}>
                Open workspace →
              </button>
            </div>
            {detectRes || fcRes ? (
              <div className="mc-rc-rows">
                <div><span>Scene date</span><b>{detectRes?.acquisition_date || fcRes?.origin_date || "—"}</b></div>
                <div><span>Active fire (20 m)</span><b>{detectRes ? `${detectRes.fire_pixels} px · ${fmt(detectRes.fire_area_ha, 2)} ha` : "Pending"}</b></div>
                <div><span>Initial 100 m area</span><b>{fcRes ? `${fmt(fcRes.initial_area_km2, 2)} km²` : "—"}</b></div>
                <div><span>Forecast horizon</span><b>{fcRes ? `+${fcRes.horizon_hours}h (${fcRes.model_id})` : "Not yet run"}</b></div>
                <div><span>Predicted area</span><b>{fcRes ? `${fmt(fcRes.final_area_km2, 2)} km² (sim.)` : "—"}</b></div>
              </div>
            ) : (
              <div className="mc-rc-empty">
                <span>No satellite detection or spread forecast run in this session yet.</span>
                <button type="button" className="ct-mini-btn" onClick={() => onNavigate("#forecast")}>
                  Open Forecast
                </button>
              </div>
            )}
          </article>

          {/* CONTAIN */}
          <article className="panel mc-res-card">
            <div className="mc-rc-head">
              <b><ShieldCheck size={15} /> CONTAIN</b>
              <button type="button" className="pg-link-btn" onClick={() => onNavigate("#contain")}>
                Open workspace →
              </button>
            </div>
            {containRes ? (
              <div className="mc-rc-rows">
                <div><span>Checkpoint</span><b>{containRes.checkpoint_label}</b></div>
                <div><span>Horizon / engine</span><b>{containRes.horizon_hours}h · {containRes.engine}</b></div>
                <div><span>Unc vs Ctrl</span><b>{fmt(containRes.unc_km2, 2)} vs {fmt(containRes.ctrl_km2, 2)} km²</b></div>
                <div><span>Avoided / red.</span><b>+{fmt(containRes.avoided_km2, 2)} km² · {containRes.growth_red_pct != null ? `${containRes.growth_red_pct.toFixed(1)}%` : "N/A"}</b></div>
                <div><span>Violations / status</span><b>{containRes.violations} · {containRes.strict_contained ? "Contained" : "Not declared"}</b></div>
              </div>
            ) : (
              <div className="mc-rc-empty">
                <span>No matched containment simulation executed in this session yet.</span>
                <button type="button" className="ct-mini-btn" onClick={() => onNavigate("#contain")}>
                  Open Containment
                </button>
              </div>
            )}
          </article>
        </div>
      </section>

      {/* Offline Readiness & Independent Bonus Mission */}
      <section className="mc-bottom-row">
        <article className="panel mc-info-box">
          <div className="mc-ib-head">
            <Database size={15} />
            <b>Offline demonstration readiness</b>
          </div>
          <p>
            Historical Kelly Fire replay:{" "}
            <strong>{kellyCacheReady ? "Cached raw source inputs verified" : "Incomplete local cache"}</strong>{" "}
            — PREVENT ERA5 (<code>2023-08-14</code>), Sentinel-2 L2A COG (<code>2023-08-15</code>), and
            local weather execute <b>genuine CPU inference</b> offline with the built-in <b>Grid</b> basemap.
            Current-day Mudumalai analysis requires internet when local cache is absent or stale.
          </p>
        </article>

        <article className="panel mc-info-box blackout">
          <div className="mc-ib-head">
            <Radio size={15} />
            <b>BLACKOUT bonus mission (independent)</b>
          </div>
          <p>
            Separate synthetic partial-observability challenge (<code>64×64 @ 100 m</code>, <code>U1–U6</code>{" "}
            fixed fleet). Kept strictly independent from live and Kelly Fire results.
          </p>
          <button type="button" className="ct-mini-btn" onClick={() => onNavigate("#blackout")}>
            Open BLACKOUT →
          </button>
        </article>
      </section>
    </div>
  );
}
