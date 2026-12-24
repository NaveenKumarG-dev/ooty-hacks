import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Cpu,
  Database,
  Flame,
  Layers,
  LocateFixed,
  Maximize2,
  Minimize2,
  Minus,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Satellite,
  Scan,
  Search,
  ShieldCheck,
  SkipBack,
  SkipForward,
  Square,
  Thermometer,
  TrendingUp,
  WifiOff,
  Wind,
  X,
  Droplets,
  CloudRain,
} from "lucide-react";
import { api } from "./data";
import SatelliteReact from "./SatelliteReact";
import { WindArrowLegendIcon, renderWindVectors } from "./windVectors";

const BASEMAPS = {
  satellite: {
    label: "Sat",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "Tiles &copy; Esri &mdash; Esri, Maxar, Earthstar Geographics",
    maxZoom: 18,
  },
  terrain: {
    label: "Topo",
    url: "https://tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution: "&copy; OpenStreetMap, SRTM | OpenTopoMap",
    maxZoom: 17,
  },
  street: {
    label: "Street",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 19,
  },
  offline: {
    label: "Grid",
    url: null,
    attribution: "Offline local coordinate grid (no external tiles)",
    maxZoom: 18,
  },
};

const ENV_LAYERS = [
  { key: "none", label: "No env underlay" },
  { key: "elevation_m", label: "Elevation (m)" },
  { key: "slope_deg", label: "Slope (°)" },
  { key: "fuel_group", label: "Fuel group (FBFM40)" },
  { key: "canopy_cover_pct", label: "Canopy cover (%)" },
];

const FUEL_LEGEND = [
  ["non_burnable", "NB", "#526072"],
  ["grass", "GR", "#daca60"],
  ["grass_shrub", "GS", "#daa24a"],
  ["shrub", "SH", "#ce6c3e"],
  ["timber_understory", "TU", "#489860"],
  ["timber_litter", "TL", "#266a4e"],
  ["slash_blowdown", "SB", "#9c628e"],
];

const EXPOSURE_LABELS = {
  train_2019_wildfire: ["Train 2019 (in-sample)", "warn"],
  val_2023_wildfire: ["Val 2023 (wildfire)", "ok"],
  val_2023_prescribed: ["Val 2023 (prescribed)", "info"],
  unexposed_2019_prescribed: ["Unexposed 2019 (Rx)", "ok"],
  unexposed_single_obs: ["1-obs (infer only)", "info"],
  excluded_unusable: ["Unavailable", "bad"],
};

const fmt = (v, d = 2) =>
  v === null || v === undefined || !Number.isFinite(Number(v))
    ? "—"
    : Number(v).toFixed(d);

const pct = (v) =>
  v === null || v === undefined || !Number.isFinite(Number(v))
    ? "—"
    : (100 * Number(v)).toFixed(1) + "%";

const shortUtc = (iso) =>
  iso ? String(iso).replace("T", " ").slice(0, 16) + " UTC" : "—";

function AreaChart({ frames, frameIndex, onSelect, evalHorizons }) {
  if (!frames || frames.length < 2) return null;
  const predVals = frames.map((f) => f.cumulative_burned_area_km2);
  const obsVals = frames.map((f) => {
    if (f.horizon_hours === 0) return null;
    const ev = evalHorizons?.find((h) => h.horizon_hours === f.horizon_hours);
    return ev?.evaluation_available ? ev.metrics?.obs_area_native_km2 : null;
  });
  const maxVal = Math.max(
    0.2,
    ...predVals,
    ...obsVals.filter((v) => v !== null && Number.isFinite(v)),
  );
  const tick = Math.max(0.1, Math.ceil((maxVal * 10) / 4) / 10);
  const x = (i) => (i * 100) / Math.max(1, frames.length - 1);
  const y = (v) => 100 - (25 * v) / tick;
  const predPath = predVals
    .map((v, i) => (i ? "L" : "M") + x(i) + " " + y(v))
    .join("");
  const obsPts = obsVals
    .map((v, i) => (v !== null ? [x(i), y(v), i, v] : null))
    .filter(Boolean);
  const obsPath = obsPts
    .map(([px, py], idx) => (idx ? "L" : "M") + px + " " + py)
    .join("");

  return (
    <div className="rf-chart">
      <div className="rf-chart-head">
        <span>Affected area trajectory (km²)</span>
        <small>
          {fmt(predVals[frameIndex])} km²
          {obsPts.length > 0 && (
            <span className="rf-obs-key"> · Blue = observed (300 m)</span>
          )}
        </small>
      </div>
      <div className="plot rf-plot">
        {Array.from({ length: 5 }, (_, i) => (
          <div key={i} className="tick" style={{ bottom: i * 25 + "%" }}>
            <span>{+(i * tick).toFixed(1)}</span>
          </div>
        ))}
        <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none">
          <defs>
            <linearGradient id="rfFade" x2="0" y2="1">
              <stop stopColor="#ff6527" stopOpacity=".35" />
              <stop offset="1" stopColor="#ff6527" stopOpacity=".03" />
            </linearGradient>
          </defs>
          <path d={predPath + "L100 100H0Z"} fill="url(#rfFade)" />
          <path
            d={predPath}
            vectorEffect="non-scaling-stroke"
            stroke="#ff7942"
            strokeWidth="2.3"
            fill="none"
          />
          {obsPts.length >= 2 && (
            <path
              d={obsPath}
              vectorEffect="non-scaling-stroke"
              stroke="#58a6ff"
              strokeWidth="2"
              strokeDasharray="4 3"
              fill="none"
            />
          )}
          {obsPts.map(([px, py, idx, val]) => (
            <circle
              key={"obs-" + idx}
              cx={px}
              cy={py}
              r="2.2"
              fill="#58a6ff"
              stroke="#09111c"
              strokeWidth="0.6"
            >
              <title>{`Observed native 300 m: ${fmt(val)} km²`}</title>
            </circle>
          ))}
        </svg>
        {frames.map((f, i) => (
          <button
            key={f.frame_index}
            className={frameIndex === i ? "selected" : ""}
            aria-pressed={frameIndex === i}
            style={{ left: x(i) + "%" }}
            onClick={() => onSelect(i)}
            title={`${f.horizon_hours ? "+" + f.horizon_hours + "h" : "Origin"}: ${fmt(f.cumulative_burned_area_km2)} km²`}
          >
            <i style={{ top: y(f.cumulative_burned_area_km2) + "%" }} />
            <span>{f.horizon_hours ? "+" + f.horizon_hours + "h" : "T0"}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function HistoricalReactWorkspace({
  online,
  runSignal,
  browseSignal,
  onStatusChange,
  onHandoverToContain,
}) {
  const mapDivRef = useRef(null);
  const mapShellRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const overlaysRef = useRef({});
  const vectorGroupRef = useRef(null);
  const windGroupRef = useRef(null);
  const selectionGenRef = useRef(0);
  const pollTimerRef = useRef(null);
  const wsRef = useRef(null);
  const fittedForRef = useRef(null);

  // Capabilities & catalogue state
  const [caps, setCaps] = useState(null);
  const [catalogue, setCatalogue] = useState(null);
  const [showcase, setShowcase] = useState([]);
  const [browserOpen, setBrowserOpen] = useState(false);
  const [searchDraft, setSearchDraft] = useState("");
  const [filters, setFilters] = useState({
    q: "",
    year: "",
    fire_type: "",
    eligible_only: true,
    has_eval_only: false,
    showcase_only: false,
    page: 1,
  });
  const [catBusy, setCatBusy] = useState(false);

  // Selected incident & causal checkpoint/environment state
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [checkpointsData, setCheckpointsData] = useState(null);
  const [checkpointIndex, setCheckpointIndex] = useState(0);
  const [envData, setEnvData] = useState(null);
  const [envBusy, setEnvBusy] = useState(false);

  // Forecast config (strictly capability-driven)
  const [modelId, setModelId] = useState("logistic+guided_net");
  const [horizonHours, setHorizonHours] = useState(48);
  const [weatherMode, setWeatherMode] = useState("issue_persistence");
  const [useCache, setUseCache] = useState(true);

  // Forecast job & result state
  const [job, setJob] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [evalBusy, setEvalBusy] = useState(false);
  const [evalError, setEvalError] = useState("");
  const [error, setError] = useState("");
  const [handoverBusy, setHandoverBusy] = useState(false);
  const [handoverStatus, setHandoverStatus] = useState("");
  const [handoverFrameIndex, setHandoverFrameIndex] = useState(0);

  // Timeline state
  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

  // Map UI & layers
  const [basemap, setBasemap] = useState("satellite");
  const [tileErrorCount, setTileErrorCount] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [opacity, setOpacity] = useState(0.78);
  const [envLayerKey, setEnvLayerKey] = useState("none");
  const [showInitial, setShowInitial] = useState(true);
  const [showPredCum, setShowPredCum] = useState(true);
  const [showPredNew, setShowPredNew] = useState(true);
  const [showProb, setShowProb] = useState(false);
  const [showEntropy, setShowEntropy] = useState(false);
  const [showEvalDiff, setShowEvalDiff] = useState(false);
  const [showObsCum, setShowObsCum] = useState(false);
  const [showWind, setShowWind] = useState(true);
  const [showExtents, setShowExtents] = useState(true);
  const [sideTab, setSideTab] = useState("summary");
  const [showMethod, setShowMethod] = useState(false);
  const [cursorLatLon, setCursorLatLon] = useState(null);

  const selectedCk = useMemo(
    () =>
      checkpointsData?.checkpoints?.find(
        (c) => c.checkpoint_index === checkpointIndex,
      ) || null,
    [checkpointsData, checkpointIndex],
  );

  const selectedModelSpec = useMemo(
    () => caps?.models?.find((m) => m.model_id === modelId) || null,
    [caps, modelId],
  );

  const isRunning =
    job &&
    ["queued", "validating_inputs", "preparing_environment", "running_inference", "processing_geospatial"].includes(
      job.status,
    );

  const frames = forecastData?.frames || [];
  const activeFrame = frames[frameIndex] || null;

  const activeEvalHorizon = useMemo(() => {
    if (!evalData || !activeFrame || activeFrame.horizon_hours === 0) return null;
    return (
      evalData.horizons?.find(
        (h) => h.horizon_hours === activeFrame.horizon_hours,
      ) || null
    );
  }, [evalData, activeFrame]);

  // Keep parent header synced
  useEffect(() => {
    const canRun =
      online &&
      Boolean(selectedIncident?.eligible_for_inference) &&
      Boolean(selectedCk?.eligible_for_inference) &&
      !isRunning;
    let subtitle = "Select a historical PyroStack incident (2019 / 2023)";
    if (selectedIncident) {
      subtitle = `${selectedIncident.display_name} · ${selectedIncident.year} ${selectedIncident.fire_type} · ${selectedIncident.native_shape.join("×")} @ ${selectedIncident.native_res_m[0]} m`;
    }
    const modePill =
      weatherMode === "retrospective_historical_weather"
        ? "Retrospective weather"
        : "Causal replay";
    const cachePill = forecastData?.is_cached ? "Cached inference" : null;
    onStatusChange?.({
      subtitle,
      canRun,
      busy: Boolean(isRunning),
      modePill,
      isRetrospective: weatherMode === "retrospective_historical_weather",
      cachePill,
      incidentLabel: selectedIncident?.display_name || "",
    });
  }, [
    online,
    selectedIncident,
    selectedCk,
    isRunning,
    weatherMode,
    forecastData,
    onStatusChange,
  ]);

  // Cleanup timers & WS
  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {}
      wsRef.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  // Load capabilities + showcase on connect
  useEffect(() => {
    if (!online) return;
    let active = true;
    Promise.all([
      api("react/historical/capabilities"),
      api("react/historical/incidents?showcase_only=true&page_size=12"),
    ])
      .then(([cData, scData]) => {
        if (!active) return;
        setCaps(cData);
        setShowcase(scData.items || []);
        if (scData.items?.length && !selectedIncident) {
          selectIncident(scData.items[0]);
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [online]);

  // Load filtered catalogue page
  const loadCatalogue = useCallback(
    async (f) => {
      if (!online) return;
      setCatBusy(true);
      try {
        const params = new URLSearchParams();
        if (f.q.trim()) params.set("q", f.q.trim());
        if (f.year) params.set("year", f.year);
        if (f.fire_type) params.set("fire_type", f.fire_type);
        if (f.eligible_only) params.set("eligible_only", "true");
        if (f.has_eval_only) params.set("has_eval_only", "true");
        if (f.showcase_only) params.set("showcase_only", "true");
        params.set("page", String(f.page));
        params.set("page_size", "12");
        const data = await api("react/historical/incidents?" + params.toString());
        setCatalogue(data);
      } catch (e) {
        setError(e.message);
      } finally {
        setCatBusy(false);
      }
    },
    [online],
  );

  useEffect(() => {
    if (online && browserOpen) loadCatalogue(filters);
  }, [online, browserOpen, filters, loadCatalogue]);

  // Toggle incident browser from header button signal
  const lastBrowseRef = useRef(0);
  useEffect(() => {
    if (browseSignal && browseSignal !== lastBrowseRef.current) {
      lastBrowseRef.current = browseSignal;
      setBrowserOpen((v) => !v);
    }
  }, [browseSignal]);

  // Select an incident cleanly (clears stale jobs/forecasts!)
  const selectIncident = useCallback(
    async (inc) => {
      selectionGenRef.current += 1;
      const gen = selectionGenRef.current;
      stopPolling();
      setPlaying(false);
      setFrameIndex(0);
      setJob(null);
      setForecastData(null);
      setEvalData(null);
      setEvalError("");
      setShowEvalDiff(false);
      setShowObsCum(false);
      setError("");
      setHandoverStatus("");
      setSelectedIncident(inc);
      setCheckpointsData(null);
      setEnvData(null);
      fittedForRef.current = null;

      if (!online) return;
      try {
        const ckResp = await api(
          `react/historical/incidents/${encodeURIComponent(inc.incident_id)}/checkpoints`,
        );
        if (gen !== selectionGenRef.current) return;
        setCheckpointsData(ckResp);
        const firstOk = ckResp.checkpoints.find((c) => c.eligible_for_inference);
        const chosenIdx = firstOk ? firstOk.checkpoint_index : 0;
        setCheckpointIndex(chosenIdx);
        if (firstOk && inc.eligible_for_inference) {
          setEnvBusy(true);
          try {
            const env = await api(
              `react/historical/incidents/${encodeURIComponent(inc.incident_id)}/environment?checkpoint_index=${chosenIdx}`,
            );
            if (gen === selectionGenRef.current) setEnvData(env);
          } catch (envErr) {
            if (gen === selectionGenRef.current) setError(envErr.message);
          } finally {
            if (gen === selectionGenRef.current) setEnvBusy(false);
          }
        }
      } catch (e) {
        if (gen === selectionGenRef.current) setError(e.message);
      }
    },
    [online, stopPolling],
  );

  // Reload causal environment whenever user changes checkpoint index
  const handleCheckpointChange = async (newIdx) => {
    selectionGenRef.current += 1;
    const gen = selectionGenRef.current;
    stopPolling();
    setPlaying(false);
    setFrameIndex(0);
    setJob(null);
    setForecastData(null);
    setEvalData(null);
    setEvalError("");
    setShowEvalDiff(false);
    setShowObsCum(false);
    setHandoverStatus("");
    setError("");
    setCheckpointIndex(newIdx);
    const ck = checkpointsData?.checkpoints?.find((c) => c.checkpoint_index === newIdx);
    if (!selectedIncident?.eligible_for_inference || !ck?.eligible_for_inference) {
      setEnvData(null);
      return;
    }
    setEnvBusy(true);
    try {
      const env = await api(
        `react/historical/incidents/${encodeURIComponent(selectedIncident.incident_id)}/environment?checkpoint_index=${newIdx}`,
      );
      if (gen === selectionGenRef.current) setEnvData(env);
    } catch (e) {
      if (gen === selectionGenRef.current) setError(e.message);
    } finally {
      if (gen === selectionGenRef.current) setEnvBusy(false);
    }
  };

  // Enforce capability compatibility when switching model/checkpoint/weather mode
  useEffect(() => {
    if (!selectedModelSpec) return;
    if (selectedModelSpec.requires_prev_12h && selectedCk && !selectedCk.prev_12h_available) {
      setModelId("logistic+guided_net");
      return;
    }
    if (!selectedModelSpec.supported_horizons_h.includes(horizonHours)) {
      setHorizonHours(
        selectedModelSpec.supported_horizons_h[
          selectedModelSpec.supported_horizons_h.length - 1
        ],
      );
    }
    if (
      weatherMode === "retrospective_historical_weather" &&
      (!selectedModelSpec.supports_retrospective_weather ||
        (selectedCk && !selectedCk.retrospective_weather_horizons_h.includes(horizonHours)))
    ) {
      setWeatherMode("issue_persistence");
    }
  }, [selectedModelSpec, selectedCk, horizonHours, weatherMode]);

  // Execute actual REACT inference
  const runForecast = useCallback(async () => {
    if (!online || !selectedIncident?.eligible_for_inference || !selectedCk?.eligible_for_inference) {
      return;
    }
    const gen = selectionGenRef.current;
    stopPolling();
    setPlaying(false);
    setError("");
    setEvalData(null);
    setEvalError("");
    setShowEvalDiff(false);
    setShowObsCum(false);
    setHandoverStatus("");
    setForecastData(null);
    setFrameIndex(0);

    const body = {
      incident_id: selectedIncident.incident_id,
      checkpoint_index: checkpointIndex,
      model_id: modelId,
      max_horizon_hours: horizonHours,
      weather_forcing_mode: weatherMode,
      use_cache: useCache,
      sync: false,
    };

    const loadCompletedFrames = async (fid, jobSnapshot) => {
      try {
        const fData = await api(`react/historical/forecasts/${fid}/frames`);
        if (gen !== selectionGenRef.current) return;
        setJob(jobSnapshot);
        setForecastData(fData);
        setFrameIndex(fData.frames.length > 1 ? 1 : 0);
        setSideTab("summary");
      } catch (e) {
        if (gen === selectionGenRef.current) setError(e.message);
      }
    };

    const poll = async (fid) => {
      if (gen !== selectionGenRef.current) return;
      try {
        const st = await api(`react/historical/forecasts/${fid}`);
        if (gen !== selectionGenRef.current) return;
        setJob(st);
        if (st.status === "completed") {
          stopPolling();
          await loadCompletedFrames(fid, st);
          return;
        }
        if (st.status === "failed") {
          stopPolling();
          setError(st.error?.message || "Forecast execution failed.");
          return;
        }
        if (st.status === "cancelled") {
          stopPolling();
          return;
        }
        pollTimerRef.current = setTimeout(() => poll(fid), 220);
      } catch (e) {
        if (gen === selectionGenRef.current) {
          stopPolling();
          setError(e.message);
        }
      }
    };

    try {
      const started = await api("react/historical/forecasts", body, "POST");
      if (gen !== selectionGenRef.current) return;
      setJob(started);
      if (started.status === "completed") {
        await loadCompletedFrames(started.forecast_id, started);
        return;
      }
      // Open WebSocket alongside safe polling fallback
      try {
        const proto = location.protocol === "https:" ? "wss:" : "ws:";
        const ws = new WebSocket(
          `${proto}//${location.host}/api/v1/ws/react/historical/forecasts/${started.forecast_id}`,
        );
        wsRef.current = ws;
        ws.onmessage = (ev) => {
          if (gen !== selectionGenRef.current) return;
          try {
            const msg = JSON.parse(ev.data);
            if (msg.forecast_id) {
              setJob(msg);
              if (msg.status === "completed") {
                stopPolling();
                loadCompletedFrames(msg.forecast_id, msg);
              } else if (msg.status === "failed") {
                stopPolling();
                setError(msg.error?.message || "Forecast execution failed.");
              } else if (msg.status === "cancelled") {
                stopPolling();
              }
            }
          } catch {}
        };
        ws.onerror = () => {};
      } catch {}
      pollTimerRef.current = setTimeout(() => poll(started.forecast_id), 250);
    } catch (e) {
      if (gen === selectionGenRef.current) setError(e.message);
    }
  }, [
    online,
    selectedIncident,
    selectedCk,
    checkpointIndex,
    modelId,
    horizonHours,
    weatherMode,
    useCache,
    stopPolling,
  ]);

  const cancelForecast = async () => {
    if (!job?.forecast_id) return;
    try {
      const st = await api(
        `react/historical/forecasts/${job.forecast_id}/cancel`,
        {},
        "POST",
      );
      setJob(st);
    } catch (e) {
      setError(e.message);
    }
  };

  // Trigger run from header button signal
  const lastRunRef = useRef(0);
  useEffect(() => {
    if (runSignal && runSignal !== lastRunRef.current) {
      lastRunRef.current = runSignal;
      runForecast();
    }
  }, [runSignal, runForecast]);

  // Load isolated retrospective evaluation strictly AFTER forecast completes
  const loadEvaluation = async () => {
    if (!forecastData?.forecast_id) return;
    const gen = selectionGenRef.current;
    setEvalBusy(true);
    setEvalError("");
    try {
      const ev = await api(
        `react/historical/forecasts/${forecastData.forecast_id}/evaluation`,
      );
      if (gen !== selectionGenRef.current) return;
      setEvalData(ev);
      setShowEvalDiff(true);
    } catch (e) {
      if (gen === selectionGenRef.current) setEvalError(e.message);
    } finally {
      if (gen === selectionGenRef.current) setEvalBusy(false);
    }
  };

  // Transfer validated forecast to CONTAIN (Phase 10.4 handover)
  const triggerHandover = async () => {
    if (!forecastData?.forecast_id) return;
    setHandoverBusy(true);
    setHandoverStatus("");
    try {
      const maxIdx = Math.max(0, (forecastData.frames?.length || 1) - 1);
      const targetFrame = Math.min(Math.max(0, Number(handoverFrameIndex) || 0), maxIdx);
      const ho = await api(
        `react/historical/forecasts/${forecastData.forecast_id}/contain-handover`,
        { frame_index: targetFrame },
        "POST",
      );
      setHandoverStatus(`Handover ${ho.handover_id} ready (${ho.state_semantics})`);
      onHandoverToContain?.(ho);
    } catch (e) {
      setError(e.message);
    } finally {
      setHandoverBusy(false);
    }
  };

  // Playback timer (discrete frames only — never triggers API inference!)
  useEffect(() => {
    if (!playing || frames.length < 2) return;
    const timer = setTimeout(() => {
      setFrameIndex((i) => {
        if (i >= frames.length - 1) {
          setPlaying(false);
          return i;
        }
        return i + 1;
      });
    }, 1050 / speed);
    return () => clearTimeout(timer);
  }, [playing, speed, frameIndex, frames.length]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapDivRef.current || mapRef.current) return;
    const map = L.map(mapDivRef.current, {
      center: [37.5, -96.5],
      zoom: 4,
      zoomControl: false,
      attributionControl: true,
    });
    mapRef.current = map;
    vectorGroupRef.current = L.layerGroup().addTo(map);
    windGroupRef.current = L.layerGroup().addTo(map);
    map.on("mousemove", (e) =>
      setCursorLatLon([e.latlng.lat.toFixed(4), e.latlng.lng.toFixed(4)]),
    );
    map.on("mouseout", () => setCursorLatLon(null));
    const ro = new ResizeObserver(() => map.invalidateSize(false));
    if (mapShellRef.current) ro.observe(mapShellRef.current);
    const esc = (e) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", esc);
    return () => {
      ro.disconnect();
      window.removeEventListener("keydown", esc);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (mapRef.current) mapRef.current.invalidateSize(false);
  }, [expanded]);

  // Switch basemap tiles cleanly with honest failure detection
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (tileRef.current) {
      map.removeLayer(tileRef.current);
      tileRef.current = null;
    }
    setTileErrorCount(0);
    const spec = BASEMAPS[basemap];
    if (!spec || !spec.url) return;
    const layer = L.tileLayer(spec.url, {
      attribution: spec.attribution,
      maxZoom: spec.maxZoom,
    });
    layer.on("tileerror", () => setTileErrorCount((n) => n + 1));
    layer.addTo(map);
    layer.bringToBack();
    tileRef.current = layer;
  }, [basemap]);

  // Fit map helpers: full native incident vs tight 6.4x6.4 km REACT computation window
  const fitToIncident = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;
    const b =
      envData?.spatial?.native_bounds_wgs84 ||
      selectedIncident?.bbox_wgs84;
    if (!b) return;
    map.fitBounds(
      [
        [b[1], b[0]],
        [b[3], b[2]],
      ],
      { padding: [26, 26], maxZoom: 13 },
    );
  }, [envData, selectedIncident]);

  const fitToModelWindow = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;
    const gj = envData?.spatial?.model_extent_geojson;
    if (gj) {
      const bounds = L.geoJSON(gj).getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [36, 36], maxZoom: 14 });
        return;
      }
    }
    fitToIncident();
  }, [envData, fitToIncident]);

  // Auto-fit map when a new incident loads (prefer model window if native footprint is huge)
  useEffect(() => {
    const id = selectedIncident?.incident_id;
    if (!id || fittedForRef.current === id) return;
    if (envData?.spatial?.model_extent_geojson) {
      fitToModelWindow();
      fittedForRef.current = id;
    } else if (envData?.spatial?.native_bounds_wgs84 || selectedIncident?.bbox_wgs84) {
      fitToIncident();
      fittedForRef.current = id;
    }
  }, [selectedIncident, envData, fitToIncident, fitToModelWindow]);

  // Re-focus computation window once forecast completes so spread & wind arrows read clearly
  useEffect(() => {
    if (forecastData?.forecast_id) {
      fitToModelWindow();
    }
  }, [forecastData?.forecast_id, fitToModelWindow]);

  // Synchronize ALL Leaflet image overlays & vector layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const clearOverlay = (k) => {
      if (overlaysRef.current[k]) {
        map.removeLayer(overlaysRef.current[k]);
        delete overlaysRef.current[k];
      }
    };
    const putOverlay = (k, ov, op = opacity, zIndex = 200) => {
      if (!ov?.data_url || !ov?.bounds_leaflet) {
        clearOverlay(k);
        return;
      }
      const existing = overlaysRef.current[k];
      if (existing && existing._rfUrl === ov.data_url) {
        existing.setOpacity(op);
        return;
      }
      clearOverlay(k);
      const img = L.imageOverlay(ov.data_url, ov.bounds_leaflet, {
        opacity: op,
        interactive: false,
        zIndex,
        className: "rf-crisp-overlay",
      });
      img._rfUrl = ov.data_url;
      img.addTo(map);
      overlaysRef.current[k] = img;
    };

    // 1. Environmental underlay
    if (envLayerKey !== "none" && envData?.overlays?.[envLayerKey]) {
      putOverlay("env", envData.overlays[envLayerKey], Math.min(0.85, opacity), 210);
    } else {
      clearOverlay("env");
    }

    // 2. Model probability & entropy (render cleanly above solid masks when explicitly toggled on)
    const ov = activeFrame?.overlays;
    if (showProb && ov?.new_burn_probability) {
      putOverlay("prob", ov.new_burn_probability, Math.min(0.95, opacity + 0.08), 278);
    } else {
      clearOverlay("prob");
    }
    if (showEntropy && ov?.entropy_bits) {
      putOverlay("entropy", ov.entropy_bits, Math.min(0.92, opacity + 0.05), 280);
    } else {
      clearOverlay("entropy");
    }

    // 3. Predicted cumulative & new burn masks
    if (showPredCum && activeFrame && activeFrame.horizon_hours > 0 && ov?.cumulative_mask) {
      putOverlay("predCum", ov.cumulative_mask, opacity * 0.72, 260);
    } else {
      clearOverlay("predCum");
    }
    if (showPredNew && activeFrame && activeFrame.horizon_hours > 0 && ov?.new_burn_mask) {
      putOverlay("predNew", ov.new_burn_mask, opacity * 0.88, 270);
    } else {
      clearOverlay("predNew");
    }

    // 4. Initial observed fire (t0)
    const initOv = envData?.overlays?.initial_fire_100m || frames[0]?.overlays?.cumulative_mask;
    if (showInitial && initOv) {
      putOverlay("init", initOv, Math.min(1, opacity + 0.12), 285);
    } else {
      clearOverlay("init");
    }

    // 5. Evaluation-only overlays (actual observed cumulative & TP/FP/FN diff)
    if (showObsCum && activeEvalHorizon?.overlays?.observed_cumulative) {
      putOverlay("obsCum", activeEvalHorizon.overlays.observed_cumulative, opacity * 0.75, 290);
    } else {
      clearOverlay("obsCum");
    }
    if (showEvalDiff && activeEvalHorizon?.overlays?.comparison_diff) {
      putOverlay("evalDiff", activeEvalHorizon.overlays.comparison_diff, Math.min(1, opacity + 0.1), 300);
    } else {
      clearOverlay("evalDiff");
    }

    // 6. Native extent & 6.4x6.4 km model window vector polygons
    const vg = vectorGroupRef.current;
    vg.clearLayers();
    if (showExtents && envData?.spatial) {
      if (envData.spatial.native_extent_geojson) {
        L.geoJSON(envData.spatial.native_extent_geojson, {
          style: {
            color: "#cbd8e8",
            weight: 1.5,
            dashArray: "6 4",
            fillOpacity: 0,
          },
        })
          .bindTooltip(
            `Native PyroStack grid: ${envData.spatial.native_shape.join("×")} @ ${envData.spatial.native_res_m[0]} m (${envData.spatial.native_crs})`,
          )
          .addTo(vg);
      }
      if (envData.spatial.model_extent_geojson) {
        L.geoJSON(envData.spatial.model_extent_geojson, {
          style: {
            color: "#ff7942",
            weight: 2,
            fillOpacity: 0,
          },
        })
          .bindTooltip("Production REACT window: 64×64 @ 100 m (6.4×6.4 km, EPSG:5070)")
          .addTo(vg);
      }
    }

    // 7. Wind vectors (directional arrows blowing FROM -> TO true north)
    const wg = windGroupRef.current;
    const cleanupWind =
      showWind && envData?.overlays?.wind_vectors_geojson?.features?.length
        ? renderWindVectors(mapRef.current, wg, envData.overlays.wind_vectors_geojson.features, {
            color: "#7fd4ff",
            strokeColor: "#09111c",
            weight: 2,
            opacity: 0.9,
          })
        : (() => {
            wg.clearLayers();
            return () => {};
          })();
    return cleanupWind;
  }, [
    envData,
    envLayerKey,
    activeFrame,
    activeEvalHorizon,
    frames,
    opacity,
    showInitial,
    showPredCum,
    showPredNew,
    showProb,
    showEntropy,
    showEvalDiff,
    showObsCum,
    showWind,
    showExtents,
  ]);

  // Derived KPI metrics (frame-synchronized, zero fabricated values)
  const kpiInitialArea =
    forecastData?.frames?.[0]?.cumulative_burned_area_km2 ??
    envData?.origin_fire?.model_area_km2 ??
    null;
  const kpiPredArea = activeFrame
    ? activeFrame.cumulative_burned_area_km2
    : null;
  const kpiNewArea = activeFrame ? activeFrame.new_burned_area_km2 : null;
  const kpiHorizon = activeFrame
    ? activeFrame.horizon_hours === 0
      ? "Origin"
      : "+" + activeFrame.horizon_hours + "h"
    : "—";
  const kpiExecMs = job?.inference_duration_ms ?? null;
  const wxSummary = envData?.environment_summary?.weather_at_issue || null;

  return (
    <div className="rf-page pg-v3-page">
      {/* Offline banner */}
      {!online && (
        <div className="pg-notice-bar" role="alert">
          <WifiOff size={15} />
          <span>
            Backend API offline. Live historical REACT forecasting requires the
            FastAPI service running locally with PyroStack 2019/2023 datasets and
            frozen <code>releases/phase52_v4.zip</code>.
          </span>
        </div>
      )}

      {/* Compact Forecast Configuration Bar (demo examples moved into dropdown) */}
      <article className="rf-selector-bar rf-selector-compact">
        {/* Unified Forecast Configuration Row */}
        <div className="rf-config-row rf-config-tight">
          <label className="rf-cfg-field rf-cfg-inc">
            <span>Incident example</span>
            <select
              aria-label="Select historical incident example"
              value={selectedIncident?.incident_id || ""}
              disabled={!showcase.length && !selectedIncident}
              onChange={(e) => {
                const pick = showcase.find((s) => s.incident_id === e.target.value);
                if (pick) selectIncident(pick);
              }}
            >
              {selectedIncident && !showcase.some((s) => s.incident_id === selectedIncident.incident_id) && (
                <option value={selectedIncident.incident_id}>
                  {selectedIncident.display_name} ({selectedIncident.year} · {selectedIncident.native_shape.join("×")})
                </option>
              )}
              {showcase.map((sc) => (
                <option key={sc.incident_id} value={sc.incident_id}>
                  {sc.display_name} · {sc.year} {sc.fire_type === "Prescribed Fire" ? "Rx" : "WF"} · {sc.native_shape.join("×")}
                </option>
              ))}
            </select>
          </label>
          <label className="rf-cfg-field">
            <span>Origin checkpoint</span>
            <select
              aria-label="Forecast origin checkpoint"
              value={checkpointIndex}
              disabled={!checkpointsData?.checkpoints?.length || isRunning}
              onChange={(e) => handleCheckpointChange(Number(e.target.value))}
            >
              {(checkpointsData?.checkpoints || []).map((ck) => (
                <option
                  key={ck.checkpoint_index}
                  value={ck.checkpoint_index}
                  disabled={!ck.eligible_for_inference}
                >
                  #{ck.checkpoint_index} · {shortUtc(ck.timestamp_utc)}
                  {!ck.eligible_for_inference
                    ? " (Unavailable)"
                    : ck.evaluation_available
                      ? ` (eval: ${ck.evaluation_horizons_h.join("/")}h)`
                      : " (no eval labels)"}
                  {ck.prev_12h_available ? " · -12h ✓" : ""}
                </option>
              ))}
            </select>
          </label>
          <label className="rf-cfg-field">
            <span>REACT engine</span>
            <select
              aria-label="Forecast model"
              value={modelId}
              disabled={!caps || isRunning}
              onChange={(e) => setModelId(e.target.value)}
            >
              {(caps?.models || []).map((m) => {
                const blocked =
                  m.requires_prev_12h && selectedCk && !selectedCk.prev_12h_available;
                return (
                  <option key={m.model_id} value={m.model_id} disabled={blocked}>
                    {m.label}
                    {blocked ? " [needs -12h obs]" : ""}
                  </option>
                );
              })}
            </select>
          </label>
          <label className="rf-cfg-field rf-cfg-sm">
            <span>Horizon</span>
            <select
              aria-label="Forecast horizon"
              value={horizonHours}
              disabled={isRunning}
              onChange={(e) => setHorizonHours(Number(e.target.value))}
            >
              {(selectedModelSpec?.supported_horizons_h || [12, 24, 36, 48]).map((h) => {
                const noRetro =
                  weatherMode === "retrospective_historical_weather" &&
                  selectedCk &&
                  !selectedCk.retrospective_weather_horizons_h.includes(h);
                return (
                  <option key={h} value={h} disabled={noRetro}>
                    +{h} h{noRetro ? " (no wx)" : ""}
                  </option>
                );
              })}
            </select>
          </label>
          <label className="rf-cfg-field">
            <span>Weather forcing</span>
            <select
              aria-label="Weather forcing mode"
              value={weatherMode}
              disabled={isRunning}
              onChange={(e) => setWeatherMode(e.target.value)}
            >
              <option value="issue_persistence">Causal (persistence)</option>
              <option
                value="retrospective_historical_weather"
                disabled={
                  !selectedModelSpec?.supports_retrospective_weather ||
                  (selectedCk &&
                    !selectedCk.retrospective_weather_horizons_h.includes(horizonHours))
                }
              >
                Retrospective weather
                {!selectedModelSpec?.supports_retrospective_weather ? " [n/a]" : ""}
              </option>
            </select>
          </label>
          <button
            className="rf-browse-btn rf-browse-inline"
            onClick={() => setBrowserOpen((v) => !v)}
            aria-expanded={browserOpen}
          >
            <Database size={13} />
            {browserOpen ? "Hide list" : `All (${caps?.catalogue_summary?.total_catalogued || 850})`}
          </button>
          <label className="rf-check rf-cache-check" title="Return verified cached inference when inputs match">
            <input
              type="checkbox"
              checked={useCache}
              onChange={(e) => setUseCache(e.target.checked)}
              disabled={isRunning}
            />
            Cache
          </label>
          {isRunning && (
            <button className="rf-cancel-btn" onClick={cancelForecast}>
              <Square size={13} /> Cancel
            </button>
          )}
        </div>

        {browserOpen && (
          <div className="rf-catalogue">
            <div className="rf-cat-controls">
              <div className="rf-search-box">
                <Search size={14} />
                <input
                  aria-label="Search historical incidents"
                  placeholder="Search ID, name, state, region…"
                  value={searchDraft}
                  onChange={(e) => setSearchDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      setFilters((f) => ({ ...f, q: searchDraft, page: 1 }));
                    }
                  }}
                />
                {searchDraft && (
                  <button
                    aria-label="Clear search"
                    onClick={() => {
                      setSearchDraft("");
                      setFilters((f) => ({ ...f, q: "", page: 1 }));
                    }}
                  >
                    <X size={13} />
                  </button>
                )}
              </div>
              <select
                aria-label="Filter year"
                value={filters.year}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, year: e.target.value, page: 1 }))
                }
              >
                <option value="">All allowed years</option>
                <option value="2019">2019</option>
                <option value="2023">2023</option>
              </select>
              <select
                aria-label="Filter fire type"
                value={filters.fire_type}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, fire_type: e.target.value, page: 1 }))
                }
              >
                <option value="">All fire types</option>
                <option value="Wildfire">Wildfire</option>
                <option value="Prescribed Fire">Prescribed Fire</option>
              </select>
              <label className="rf-check">
                <input
                  type="checkbox"
                  checked={filters.eligible_only}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, eligible_only: e.target.checked, page: 1 }))
                  }
                />
                Infer-eligible
              </label>
              <label className="rf-check">
                <input
                  type="checkbox"
                  checked={filters.has_eval_only}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, has_eval_only: e.target.checked, page: 1 }))
                  }
                />
                Eval-ready
              </label>
              <button
                className="rf-apply-btn"
                onClick={() =>
                  setFilters((f) => ({ ...f, q: searchDraft, page: 1 }))
                }
              >
                Search
              </button>
            </div>
            <div className="rf-cat-meta">
              <span>
                {catalogue
                  ? `${catalogue.total_matching} matching · ${catalogue.summary_counts.eligible_for_inference} infer-eligible · ${catalogue.summary_counts.eligible_for_evaluation} eval-ready · ${catalogue.summary_counts.unavailable} unavailable`
                  : catBusy
                    ? "Loading catalogue…"
                    : "—"}
              </span>
              <span className="rf-lock-note">
                Locked 2024 holdout strictly excluded
              </span>
            </div>
            <div className="scroll rf-cat-table-wrap">
              <table className="rf-cat-table">
                <thead>
                  <tr>
                    <th>Incident</th>
                    <th>Year</th>
                    <th>Type</th>
                    <th>Region</th>
                    <th>Native grid</th>
                    <th>FEDS</th>
                    <th>Exposure</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(catalogue?.items || []).map((it) => {
                    const [expLabel, expTone] = EXPOSURE_LABELS[it.model_exposure] || [
                      it.model_exposure,
                      "info",
                    ];
                    const activeRow =
                      selectedIncident?.incident_id === it.incident_id;
                    return (
                      <tr
                        key={it.incident_id}
                        className={
                          (activeRow ? "active " : "") +
                          (!it.eligible_for_inference ? "disabled" : "")
                        }
                        onClick={() => {
                          selectIncident(it);
                          if (it.eligible_for_inference) setBrowserOpen(false);
                        }}
                        title={
                          it.unavailable_reason ||
                          it.showcase_note ||
                          `Select ${it.incident_id}`
                        }
                      >
                        <td>
                          <b>{it.display_name}</b>
                          {it.has_reliable_name && (
                            <small className="rf-id-sub">{it.incident_id}</small>
                          )}
                        </td>
                        <td>{it.year}</td>
                        <td>{it.fire_type === "Prescribed Fire" ? "Prescribed" : it.fire_type}</td>
                        <td>{it.macro_region.replaceAll("_", " ")}</td>
                        <td className="rf-mono">
                          {it.native_shape.join("×")} @ {it.native_res_m[0]}m
                        </td>
                        <td className="rf-mono">{it.n_feds_steps}</td>
                        <td>
                          <span className={"rf-badge " + expTone}>{expLabel}</span>
                        </td>
                        <td>
                          {it.eligible_for_evaluation ? (
                            <span className="rf-badge ok">Infer + Eval</span>
                          ) : it.eligible_for_inference ? (
                            <span className="rf-badge warn">Infer only</span>
                          ) : (
                            <span className="rf-badge bad">Unavailable</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {catalogue && catalogue.total_pages > 1 && (
              <div className="rf-cat-pager">
                <button
                  disabled={filters.page <= 1 || catBusy}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
                >
                  <ChevronLeft size={14} /> Prev
                </button>
                <span>
                  Page {catalogue.page} / {catalogue.total_pages}
                </span>
                <button
                  disabled={filters.page >= catalogue.total_pages || catBusy}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            )}
          </div>
        )}
      </article>

      {/* Unavailable incident or execution warning/error */}
      {selectedIncident && !selectedIncident.eligible_for_inference && (
        <div className="pg-notice-bar" role="alert">
          <AlertTriangle size={15} />
          <span>
            <b>{selectedIncident.incident_id}</b> is unavailable for REACT
            inference: {selectedIncident.unavailable_reason}
          </span>
        </div>
      )}
      {error && (
        <div className="pg-notice-bar rf-error-bar" role="alert">
          <AlertTriangle size={15} />
          <span>{error}</span>
          <button onClick={() => setError("")} aria-label="Dismiss error">
            <X size={13} />
          </button>
        </div>
      )}
      {job && isRunning && (
        <div className="rf-status-strip" role="status">
          <Activity size={14} className="rf-spin" />
          <b>{job.stage_label}</b>
          <span>
            ({job.forecast_id} · {job.model_id})
          </span>
          {job.cancel_note && <small>{job.cancel_note}</small>}
        </div>
      )}
      {job?.status === "cancelled" && (
        <div className="pg-notice-bar">
          <AlertTriangle size={14} />
          <span>{job.cancel_note || "Forecast execution cancelled."}</span>
        </div>
      )}

      {/* Compact KPI Strip (rendered only once forecast data exists — frees map viewport!) */}
      {forecastData && (
      <section className="rf-kpi-strip rf-kpi-compact">
        <div className="pg-kpi">
          <small>
            <Flame size={14} color="#ff775d" /> Initial affected area
          </small>
          <strong>
            {kpiInitialArea !== null ? fmt(kpiInitialArea) : "—"}
            {kpiInitialArea !== null && <em>km²</em>}
          </strong>
          <span className="pg-kpi-sub">
            {envData
              ? `${envData.origin_fire.model_cells_100m} cells (100 m) · native ${fmt(envData.origin_fire.native_area_km2)} km²`
              : "Origin checkpoint (t0)"}
          </span>
        </div>
        <div className="pg-kpi accent">
          <small>
            <Scan size={14} color="#ffb056" /> Predicted cumulative
          </small>
          <strong>
            {kpiPredArea !== null ? fmt(kpiPredArea) : "—"}
            {kpiPredArea !== null && <em>km²</em>}
          </strong>
          <span className="pg-kpi-sub">
            {activeFrame
              ? activeFrame.horizon_hours === 0
                ? "Observed initial extent"
                : `${activeFrame.cumulative_burned_cells_100m} cells @ ${kpiHorizon}`
              : "Run forecast to populate"}
          </span>
        </div>
        <div className="pg-kpi">
          <small>
            <TrendingUp size={14} color="#42d8be" /> Newly affected area
          </small>
          <strong>
            {kpiNewArea !== null ? fmt(kpiNewArea) : "—"}
            {kpiNewArea !== null && <em>km²</em>}
          </strong>
          <span className="pg-kpi-sub">
            {activeFrame
              ? `+${activeFrame.new_burned_cells_100m} cells beyond t0`
              : "Cumulative − initial"}
          </span>
        </div>
        <div className="pg-kpi">
          <small>
            <Clock3 size={14} color="#ab9aff" /> Horizon & growth prob.
          </small>
          <strong>
            {kpiHorizon}
            {activeFrame?.growth_probability !== null &&
              activeFrame?.growth_probability !== undefined && (
                <em className="pg-kpi-sev">
                  · {pct(activeFrame.growth_probability)}
                </em>
              )}
          </strong>
          <span className="pg-kpi-sub">
            {activeFrame
              ? activeFrame.growth_gate_open === null
                ? activeFrame.horizon_hours === 0
                  ? shortUtc(activeFrame.target_time_utc)
                  : "Deterministic physics-only"
                : `Gate ${activeFrame.growth_gate_open ? "OPEN" : "CLOSED"} (≥${pct(activeFrame.growth_gate_threshold)})`
              : `Configured: +${horizonHours}h`}
          </span>
        </div>
        <div className="pg-kpi">
          <small>
            <Cpu size={14} color="#64baff" /> Execution time
          </small>
          <strong>
            {kpiExecMs !== null ? fmt(kpiExecMs, 0) : "—"}
            {kpiExecMs !== null && <em>ms</em>}
          </strong>
          <span className="pg-kpi-sub">
            {forecastData
              ? `${forecastData.is_cached ? "Cached verified run" : "Live CPU inference"} · ${forecastData.model_version}`
              : envBusy
                ? "Loading causal rasters…"
                : "Actual model kernel"}
          </span>
        </div>
      </section>
      )}

      {/* Main Geospatial Workspace */}
      <div className="pg-workspace rf-workspace">
        <article className="pg-map-card">
          <div className="pg-top-bar">
            <div className="row" style={{ gap: 6 }}>
              <select
                className="pg-layer-select"
                aria-label="Environmental underlay"
                value={envLayerKey}
                onChange={(e) => setEnvLayerKey(e.target.value)}
              >
                {ENV_LAYERS.map((l) => (
                  <option key={l.key} value={l.key}>
                    {l.label}
                  </option>
                ))}
              </select>
              <button
                className="rf-tool-btn"
                onClick={() => setMenuOpen((v) => !v)}
                aria-expanded={menuOpen}
              >
                <Layers size={14} /> Overlays
              </button>
              <label className="rf-opacity">
                <span>Opacity</span>
                <input
                  type="range"
                  min="0.2"
                  max="1"
                  step="0.05"
                  value={opacity}
                  onChange={(e) => setOpacity(Number(e.target.value))}
                />
              </label>
            </div>
            <div className="tabs pg-basemap-tabs">
              {Object.entries(BASEMAPS).map(([k, spec]) => (
                <button
                  key={k}
                  className={basemap === k ? "active" : ""}
                  onClick={() => setBasemap(k)}
                >
                  {spec.label}
                </button>
              ))}
            </div>
          </div>

          <div
            className={"pg-map-shell rf-map-shell " + (expanded ? "expanded" : "")}
            ref={mapShellRef}
          >
            <div ref={mapDivRef} className="pg-leaflet-v3" />

            {tileErrorCount >= 2 && basemap !== "offline" && (
              <div className="pg-tile-warn" role="status">
                <span>External basemap tiles failed to load.</span>
                <button onClick={() => setBasemap("offline")}>
                  Switch to Grid
                </button>
              </div>
            )}

            {menuOpen && (
              <aside className="rf-overlay-menu">
                <div className="rf-om-head">
                  <b>Map layers</b>
                  <button
                    aria-label="Close layer menu"
                    onClick={() => setMenuOpen(false)}
                  >
                    <X size={13} />
                  </button>
                </div>
                <label>
                  <input
                    type="checkbox"
                    checked={showInitial}
                    onChange={(e) => setShowInitial(e.target.checked)}
                  />
                  Initial observed (t0)
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showPredCum}
                    onChange={(e) => setShowPredCum(e.target.checked)}
                  />
                  Predicted cumulative
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showPredNew}
                    onChange={(e) => setShowPredNew(e.target.checked)}
                  />
                  Predicted new growth
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showProb}
                    disabled={!forecastData?.frames?.some((f) => f.overlays?.new_burn_probability)}
                    onChange={(e) => setShowProb(e.target.checked)}
                  />
                  New-burn probability
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showEntropy}
                    disabled={!forecastData?.frames?.some((f) => f.overlays?.entropy_bits)}
                    onChange={(e) => setShowEntropy(e.target.checked)}
                  />
                  Entropy (bits, ambiguity)
                </label>
                <div className="rf-om-sep">Evaluation-only</div>
                <label>
                  <input
                    type="checkbox"
                    checked={showObsCum}
                    disabled={!evalData}
                    onChange={(e) => setShowObsCum(e.target.checked)}
                  />
                  Actual observed (300 m)
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showEvalDiff}
                    disabled={!evalData}
                    onChange={(e) => setShowEvalDiff(e.target.checked)}
                  />
                  TP / FP / FN comparison
                </label>
                <div className="rf-om-sep">Context</div>
                <label>
                  <input
                    type="checkbox"
                    checked={showWind}
                    onChange={(e) => setShowWind(e.target.checked)}
                  />
                  Wind vectors (t0)
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={showExtents}
                    onChange={(e) => setShowExtents(e.target.checked)}
                  />
                  Native & 6.4 km bounds
                </label>
              </aside>
            )}

            <div className="controls">
              <button
                aria-label="Toggle full map"
                title="Toggle full map"
                onClick={() => setExpanded((v) => !v)}
              >
                {expanded ? <Minimize2 size={17} /> : <Maximize2 size={17} />}
              </button>
              <div>
                <button
                  aria-label="Zoom in"
                  title="Zoom in"
                  onClick={() => mapRef.current?.zoomIn()}
                >
                  <Plus size={17} />
                </button>
                <button
                  aria-label="Zoom out"
                  title="Zoom out"
                  onClick={() => mapRef.current?.zoomOut()}
                >
                  <Minus size={17} />
                </button>
              </div>
              <button
                aria-label="Fit forecast window"
                title="Fit 6.4×6.4 km forecast window"
                onClick={fitToModelWindow}
              >
                <Scan size={16} />
              </button>
              <button
                aria-label="Fit full incident"
                title="Fit full native incident extent"
                onClick={fitToIncident}
              >
                <LocateFixed size={17} />
              </button>
            </div>

            <div className="rf-map-legend" aria-label="Map legend">
              <span>
                <i style={{ background: "#ff3b1f" }} /> Observed t0
              </span>
              {showExtents && envData && (
                <>
                  <span>
                    <i className="rf-sw-line slate" /> Native 300 m
                  </span>
                  <span>
                    <i className="rf-sw-line orange" /> 6.4 km window
                  </span>
                </>
              )}
              {showWind && envData?.overlays?.wind_vectors_geojson?.features?.length > 0 && (
                <span>
                  <WindArrowLegendIcon color="#7fd4ff" /> Wind (blowing toward)
                </span>
              )}
              {forecastData && (
                <>
                  <span>
                    <i style={{ background: "#ff921c" }} /> Pred. cum.
                  </span>
                  <span>
                    <i style={{ background: "#ffd648" }} /> Pred. new
                  </span>
                </>
              )}
              {showEvalDiff && evalData && (
                <>
                  <span>
                    <i style={{ background: "#2ee6b6" }} /> TP hit
                  </span>
                  <span>
                    <i style={{ background: "#ff6b6b" }} /> FP false
                  </span>
                  <span>
                    <i style={{ background: "#58a6ff" }} /> FN missed
                  </span>
                </>
              )}
              {showObsCum && !showEvalDiff && evalData && (
                <span>
                  <i style={{ background: "#58a6ff" }} /> Actual 300 m
                </span>
              )}
              {envLayerKey === "fuel_group" && (
                <span className="rf-fuel-inline">
                  {FUEL_LEGEND.map(([k, lbl, col]) => (
                    <em key={k}>
                      <i style={{ background: col }} />
                      {lbl}
                    </em>
                  ))}
                </span>
              )}
            </div>

            <div className="rf-map-meta">
              {cursorLatLon ? `${cursorLatLon[0]}, ${cursorLatLon[1]} · ` : ""}
              EPSG:5070 → EPSG:3857 (nearest)
              {envData?.spatial
                ? ` · Native ${envData.spatial.native_res_m[0]} m / Model 100 m`
                : ""}
            </div>
          </div>

          {/* Discrete Forecast Timeline */}
          <div className="rf-timeline">
            <button
              aria-label="Restart timeline"
              disabled={!frames.length}
              onClick={() => {
                setPlaying(false);
                setFrameIndex(0);
              }}
            >
              <RotateCcw size={15} />
            </button>
            <button
              aria-label="Previous frame"
              disabled={!frames.length || frameIndex <= 0}
              onClick={() => {
                setPlaying(false);
                setFrameIndex((i) => Math.max(0, i - 1));
              }}
            >
              <SkipBack size={15} />
            </button>
            <button
              className="primary rf-play-btn"
              disabled={frames.length < 2}
              onClick={() => {
                if (frameIndex >= frames.length - 1) setFrameIndex(0);
                setPlaying((p) => !p);
              }}
            >
              {playing ? <Pause size={14} /> : <Play size={14} />}
              {playing ? "Pause" : "Play"}
            </button>
            <button
              aria-label="Next frame"
              disabled={!frames.length || frameIndex >= frames.length - 1}
              onClick={() => {
                setPlaying(false);
                setFrameIndex((i) => Math.min(frames.length - 1, i + 1));
              }}
            >
              <SkipForward size={15} />
            </button>
            <input
              aria-label="Scrub forecast frames"
              type="range"
              min="0"
              max={Math.max(0, frames.length - 1)}
              step="1"
              disabled={frames.length < 2}
              value={frameIndex}
              onChange={(e) => {
                setPlaying(false);
                setFrameIndex(Number(e.target.value));
              }}
            />
            <select
              aria-label="Playback speed"
              value={speed}
              onChange={(e) => setSpeed(Number(e.target.value))}
            >
              {[0.5, 1, 2].map((s) => (
                <option key={s} value={s}>
                  {s}×
                </option>
              ))}
            </select>
            <div className="rf-tl-info">
              {activeFrame ? (
                <>
                  <b>
                    {activeFrame.horizon_hours === 0
                      ? "T0 · Observed"
                      : `+${activeFrame.horizon_hours}h · Simulated`}
                  </b>
                  <small>{shortUtc(activeFrame.target_time_utc)}</small>
                </>
              ) : (
                <small>No discrete frames loaded</small>
              )}
            </div>
          </div>
        </article>

        {/* Compact Right Analysis Panel */}
        <article className="pg-side-panel rf-side-panel">
          <div className="pg-side-head">
            <div className="pg-side-tabs">
              {[
                ["summary", "Summary"],
                ["environment", "Env"],
                ["model", "Model"],
                ["evaluation", "Eval"],
              ].map(([k, lbl]) => (
                <button
                  key={k}
                  className={sideTab === k ? "active" : ""}
                  onClick={() => setSideTab(k)}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <div className="pg-side-body">
            {sideTab === "summary" && (
              <>
                {forecastData ? (
                  <>
                    <AreaChart
                      frames={frames}
                      frameIndex={frameIndex}
                      onSelect={(i) => {
                        setPlaying(false);
                        setFrameIndex(i);
                      }}
                      evalHorizons={evalData?.horizons}
                    />
                    <div className="rf-table-mini">
                      <table>
                        <thead>
                          <tr>
                            <th>Lead</th>
                            <th>Total</th>
                            <th>New</th>
                            <th>P(grow)</th>
                          </tr>
                        </thead>
                        <tbody>
                          {frames.map((f) => (
                            <tr
                              key={f.frame_index}
                              className={f.frame_index === frameIndex ? "active" : ""}
                              onClick={() => {
                                setPlaying(false);
                                setFrameIndex(f.frame_index);
                              }}
                            >
                              <td>{f.horizon_hours ? `+${f.horizon_hours}h` : "T0"}</td>
                              <td>{fmt(f.cumulative_burned_area_km2)}</td>
                              <td>{fmt(f.new_burned_area_km2)}</td>
                              <td>
                                {f.growth_probability !== null
                                  ? pct(f.growth_probability)
                                  : "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="rf-handover-box">
                      <div className="rf-hb-text">
                        <b>
                          <ShieldCheck size={14} /> CONTAIN handover (Phase 10.4)
                        </b>
                        <small>
                          Independent of timeline playback (default{" "}
                          <span style={{ fontWeight: 600, color: "#f1f4f8" }}>T0 observed origin</span>
                          , zero future labels).
                        </small>
                        <select
                          aria-label="Historical CONTAIN initialization checkpoint"
                          value={Math.min(handoverFrameIndex, Math.max(0, (forecastData.frames?.length || 1) - 1))}
                          onChange={(e) => setHandoverFrameIndex(Number(e.target.value))}
                          style={{
                            marginTop: 4,
                            background: "#0d1621",
                            color: "#f1f4f8",
                            border: "1px solid #2b3c52",
                            borderRadius: 6,
                            padding: "4px 6px",
                            fontSize: 11,
                          }}
                        >
                          {(forecastData.frames || []).map((fr) => (
                            <option key={fr.frame_index} value={fr.frame_index}>
                              {fr.horizon_hours === 0
                                ? `T0 observed (${fmt(fr.cumulative_burned_area_km2)} km²)`
                                : `+${fr.horizon_hours}h simulated (${fmt(fr.cumulative_burned_area_km2)} km²)`}
                            </option>
                          ))}
                        </select>
                      </div>
                      <button
                        className="primary rf-ho-btn"
                        disabled={handoverBusy || !forecastData}
                        onClick={triggerHandover}
                      >
                        {handoverBusy ? "Preparing…" : "Open in CONTAIN"}
                        <ArrowRight size={14} />
                      </button>
                      {handoverStatus && (
                        <small className="rf-ok-text">{handoverStatus}</small>
                      )}
                    </div>
                  </>
                ) : (
                  <div className="rf-empty">
                    <Flame size={22} color="#ff7942" />
                    <p>
                      Select an eligible incident and checkpoint, verify forcing
                      settings, and click <b>Run forecast</b> to execute frozen
                      production REACT inference.
                    </p>
                  </div>
                )}
                {selectedIncident?.warnings?.length > 0 && (
                  <div className="rf-warn-list">
                    {selectedIncident.warnings.slice(0, 4).map((w, i) => (
                      <div key={i} className="rf-warn-item">
                        <AlertTriangle size={12} /> <span>{w}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}

            {sideTab === "environment" && (
              <>
                {wxSummary ? (
                  <div className="rf-wx-grid">
                    <div>
                      <Thermometer size={14} color="#ff775d" />
                      <small>Temp (avg)</small>
                      <b>{fmt(wxSummary.temperature_c?.mean, 1)} °C</b>
                    </div>
                    <div>
                      <Wind size={14} color="#64baff" />
                      <small>Wind (avg)</small>
                      <b>
                        {fmt(wxSummary.wind_speed_kmh_mean, 1)} km/h
                        <em>
                          {wxSummary.wind_dir_from_deg_mean !== null
                            ? ` from ${wxSummary.wind_dir_from_deg_mean}°`
                            : ""}
                        </em>
                      </b>
                    </div>
                    <div>
                      <Droplets size={14} color="#42d8be" />
                      <small>1h / 10h FM</small>
                      <b>
                        {fmt(wxSummary.dead_fm_1h_pct?.mean, 1)}% /{" "}
                        {fmt(wxSummary.dead_fm_10h_pct?.mean, 1)}%
                      </b>
                    </div>
                    <div>
                      <CloudRain size={14} color="#ab9aff" />
                      <small>24h rain</small>
                      <b>{fmt(wxSummary.precipitation_24h_mm?.mean, 1)} mm</b>
                    </div>
                  </div>
                ) : (
                  <p>Select an eligible checkpoint to load issue weather.</p>
                )}
                {envData?.environment_summary && (
                  <div className="rf-kv-list">
                    <div className="item">
                      Elevation <b>{fmt(envData.environment_summary.elevation_m.min, 0)}–{fmt(envData.environment_summary.elevation_m.max, 0)} m</b>
                    </div>
                    <div className="item">
                      Slope <b>{fmt(envData.environment_summary.slope_deg.mean, 1)}° avg ({fmt(envData.environment_summary.slope_deg.max, 1)}° max)</b>
                    </div>
                    <div className="item">
                      Canopy cover <b>{envData.environment_summary.canopy_cover_pct ? `${fmt(envData.environment_summary.canopy_cover_pct.mean, 0)}%` : "Unavailable"}</b>
                    </div>
                    <div className="item">
                      Active burning (<code>fline</code>) <b>{envData.active_burning_available ? "Present" : "Unavailable"}</b>
                    </div>
                    <div className="item">
                      FRP at origin <b>{envData.frp_available ? "Present" : "Unavailable (0)"}</b>
                    </div>
                    <div className="item">
                      Valid model cells <b>{envData.environment_summary.valid_domain_cells} / 4096</b>
                    </div>
                    <div className="item">
                      Native origin area <b>{fmt(envData.origin_fire.native_area_km2)} km² ({Math.round(envData.origin_fire.in_domain_coverage * 100)}% in-tile)</b>
                    </div>
                  </div>
                )}
                {envData?.causal_audit && (
                  <div className="rf-audit-box">
                    <b>Causal input audit</b>
                    <small>
                      Fire band(s) read: <code>{envData.causal_audit.fire_bands_read.join(", ")}</code>
                    </small>
                    <small>
                      Future fire bands read: <code>{String(envData.causal_audit.future_fire_bands_read)}</code>
                    </small>
                  </div>
                )}
              </>
            )}

            {sideTab === "model" && (
              <div className="rf-kv-list">
                <div className="item">
                  Profile <b>production_core_fireline</b>
                </div>
                <div className="item">
                  Model ID <b>{forecastData?.model_id || modelId}</b>
                </div>
                <div className="item">
                  Version <b>{forecastData?.model_version || selectedModelSpec?.version || "—"}</b>
                </div>
                <div className="item">
                  Archive <b>phase52_v4.zip</b>
                </div>
                <div className="item">
                  Weather forcing{" "}
                  <b>
                    {weatherMode === "retrospective_historical_weather"
                      ? "Retrospective (non-causal)"
                      : "Causal persistence"}
                  </b>
                </div>
                <div className="item">
                  Active burning pred. <b>Unavailable</b>
                </div>
                <div className="item">
                  Uncertainty <b>Binary entropy (bits)</b>
                </div>
                <div className="item">
                  Calibrated CI <b>Unavailable</b>
                </div>
                <div className="item">
                  Grid North offset{" "}
                  <b>
                    {envData?.spatial?.grid_north_offset_deg !== undefined
                      ? `${envData.spatial.grid_north_offset_deg}°`
                      : "—"}
                  </b>
                </div>
                {forecastData?.is_cached && (
                  <div className="rf-warn-item">
                    <AlertTriangle size={12} />{" "}
                    <span>
                      Returned from verified inference cache (source run{" "}
                      <code>{forecastData.cached_from_forecast_id}</code>).
                    </span>
                  </div>
                )}
                <p className="rf-note-p">
                  Entropy measures pixel ambiguity only and is not empirically
                  calibrated confidence. All forecasts exclude suppression.
                </p>
              </div>
            )}

            {sideTab === "evaluation" && (
              <>
                {!forecastData ? (
                  <p>Run a forecast first before loading isolated retrospective evaluation.</p>
                ) : !evalData ? (
                  <div className="rf-eval-cta">
                    <p>
                      Evaluation loads withheld future FEDS <code>farea</code>{" "}
                      bands strictly <b>after</b> inference completed and projects
                      predictions to the native 300 m grid via exact area overlap.
                    </p>
                    <button
                      className="primary"
                      disabled={evalBusy}
                      onClick={loadEvaluation}
                    >
                      {evalBusy ? "Evaluating…" : "Load retrospective evaluation"}
                    </button>
                    {evalError && <p role="alert">{evalError}</p>}
                  </div>
                ) : (
                  <>
                    <div className="rf-eval-notice">
                      <AlertTriangle size={13} />
                      <span>{evalData.exposure_notice}</span>
                    </div>
                    <div className="rf-eval-toggles">
                      <label className="rf-check">
                        <input
                          type="checkbox"
                          checked={showEvalDiff}
                          onChange={(e) => setShowEvalDiff(e.target.checked)}
                        />
                        TP/FP/FN map
                      </label>
                      <label className="rf-check">
                        <input
                          type="checkbox"
                          checked={showObsCum}
                          onChange={(e) => setShowObsCum(e.target.checked)}
                        />
                        Actual 300 m
                      </label>
                    </div>
                    {activeFrame?.horizon_hours === 0 ? (
                      <p>Scrub to a predicted frame (+12h–+48h) to inspect metrics.</p>
                    ) : !activeEvalHorizon?.evaluation_available ? (
                      <p className="rf-note-p">
                        {activeEvalHorizon?.unavailable_reason ||
                          "No matching observed FEDS perimeter at this horizon."}
                      </p>
                    ) : (
                      <>
                        <div className="rf-kv-list">
                          <div className="item">
                            Cumulative IoU (300 m){" "}
                            <b>{fmt(activeEvalHorizon.metrics.cumulative_iou, 3)}</b>
                          </div>
                          <div className="item">
                            Growth IoU (300 m){" "}
                            <b>
                              {activeEvalHorizon.metrics.growth_iou !== null
                                ? fmt(activeEvalHorizon.metrics.growth_iou, 3)
                                : "Undefined (no growth)"}
                            </b>
                          </div>
                          <div className="item">
                            Precision / Recall{" "}
                            <b>
                              {fmt(activeEvalHorizon.metrics.cumulative_precision, 3)} /{" "}
                              {fmt(activeEvalHorizon.metrics.cumulative_recall, 3)}
                            </b>
                          </div>
                          <div className="item">
                            False growth flag{" "}
                            <b>
                              {activeEvalHorizon.metrics.false_growth !== null
                                ? activeEvalHorizon.metrics.false_growth
                                  ? "YES (1)"
                                  : "NO (0)"
                                : "N/A (fire grew)"}
                            </b>
                          </div>
                          <div className="item">
                            Area MAE / Bias{" "}
                            <b>
                              {fmt(activeEvalHorizon.metrics.area_abs_error_km2)} /{" "}
                              {fmt(activeEvalHorizon.metrics.area_bias_km2)} km²
                            </b>
                          </div>
                          <div className="item">
                            Chamfer / Haus. p95{" "}
                            <b>
                              {activeEvalHorizon.metrics.chamfer_m !== null
                                ? `${fmt(activeEvalHorizon.metrics.chamfer_m, 0)} / ${fmt(activeEvalHorizon.metrics.hausdorff_p95_m, 0)} m`
                                : "—"}
                            </b>
                          </div>
                          <div className="item">
                            Direction error{" "}
                            <b>
                              {activeEvalHorizon.metrics.direction_err_deg !== null
                                ? `${fmt(activeEvalHorizon.metrics.direction_err_deg, 1)}°`
                                : "Undefined"}
                            </b>
                          </div>
                          <div className="item">
                            Growth cells (TP/FP/FN){" "}
                            <b>
                              {activeEvalHorizon.metrics.counts_growth.tp} /{" "}
                              {activeEvalHorizon.metrics.counts_growth.fp} /{" "}
                              {activeEvalHorizon.metrics.counts_growth.fn}
                            </b>
                          </div>
                        </div>
                        {activeEvalHorizon.notes?.map((n, idx) => (
                          <div key={idx} className="rf-warn-item">
                            <AlertTriangle size={12} /> <span>{n}</span>
                          </div>
                        ))}
                      </>
                    )}
                    <p className="rf-note-p">
                      {evalData.single_incident_warning} Seed projection
                      disagreement:{" "}
                      {evalData.evaluation_grid.seed_projection_disagreement_px}{" "}
                      px.
                    </p>
                  </>
                )}
              </>
            )}
          </div>
        </article>
      </div>

      {/* Collapsible Methodology & Scientific Disclaimers */}
      <article className="pg-accordion">
        <button
          className="pg-accordion-trigger"
          onClick={() => setShowMethod((v) => !v)}
          aria-expanded={showMethod}
        >
          <span>
            Methodology, provenance & scientific limitations (PyroStack 2019/2023 ·{" "}
            <code>releases/phase52_v4.zip</code>)
          </span>
          <ChevronDown
            size={16}
            style={{
              transform: showMethod ? "rotate(180deg)" : "none",
              transition: "transform .16s",
            }}
          />
        </button>
        {showMethod && (
          <div className="pg-accordion-body">
            <div className="pg-glossary">
              <div>
                <b>Canonical Engine:</b> Frozen <code>logistic+guided_net</code>{" "}
                (<code>phase3_v1</code>) inside{" "}
                <code>releases/phase52_v4.zip</code> (SHA-256 verified).
                Retained over Phase 5.1/5.2 alternatives due to balanced recall
                vs. false-growth trade-off.
              </div>
              <div>
                <b>Strict Causality:</b> Inference reads ONLY origin FEDS{" "}
                <code>farea</code> band (plus −12h for <code>history</code>).
                Future observations enter strictly via the isolated Evaluation
                endpoint after forecast completion.
              </div>
              <div>
                <b>Geospatial Integrity:</b> Native PyroStack rasters are 300 m
                EPSG:5070 (row 0 = North). Overlays are warped via{" "}
                <code>rasterio.warp</code> to north-up EPSG:3857 with exact
                warped bounds for Leaflet. Areas come from native projected cell
                dimensions, never screen pixels.
              </div>
              <div>
                <b>Observation Semantics:</b> FEDS <code>farea</code> represents
                cumulative affected area, not active-burning flame fronts.
                Predicted probabilities are Platt-calibrated on 2019 OOF and
                entropy measures pixel ambiguity only.
              </div>
              <div>
                <b>Weather Modes:</b> <i>Causal replay</i> holds origin weather
                (≤ t0) constant. <i>Retrospective weather</i> supplies observed
                hourly weather after t0 and is NOT operationally available.
              </div>
              <div>
                <b>Research Only:</b> Historical retrospective workspace only;
                excludes firefighting suppression and is not validated for live
                operations. Locked 2024 holdout was never accessed.
              </div>
            </div>
          </div>
        )}
      </article>
    </div>
  );
}

export default function ReactForecast(props) {
  const [mode, setMode] = useState(props.preventHandover ? "satellite" : "historical"); // historical | satellite
  useEffect(() => {
    if (props.preventHandover) {
      setMode("satellite");
    }
  }, [props.preventHandover]);
  return (
    <div className="rf-mode-shell">
      <div className="rf-mode-bar" role="tablist" aria-label="Forecast mode">
        <button
          role="tab"
          aria-selected={mode === "historical"}
          className={mode === "historical" ? "active" : ""}
          onClick={() => setMode("historical")}
        >
          <Database size={14} /> Historical incident
        </button>
        <button
          role="tab"
          aria-selected={mode === "satellite"}
          className={mode === "satellite" ? "active" : ""}
          onClick={() => setMode("satellite")}
        >
          <Satellite size={14} /> Satellite wildfire detection
        </button>
      </div>
      {mode === "satellite" ? (
        <SatelliteReact
          online={props.online}
          onStatusChange={props.onStatusChange}
          onHandoverToContain={props.onHandoverToContain}
          preventHandover={props.preventHandover}
          onConsumePreventHandover={props.onConsumePreventHandover}
          onDetectionComplete={props.onDetectionComplete}
          onForecastComplete={props.onForecastComplete}
        />
      ) : (
        <HistoricalReactWorkspace {...props} />
      )}
    </div>
  );
}
