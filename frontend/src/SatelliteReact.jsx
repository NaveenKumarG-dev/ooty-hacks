import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CloudRain,
  Cpu,
  Droplets,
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
  Search,
  ShieldCheck,
  SkipBack,
  SkipForward,
  SquareDashedMousePointer,
  Thermometer,
  Trash2,
  Wind,
  X,
} from "lucide-react";
import { api } from "./data";
import SatelliteComparison from "./SatelliteComparison";
import { WindArrowLegendIcon, renderWindVectors } from "./windVectors";

// Quick navigation presets — Kelly Fire (verified default replay) leads the list.
const KELLY_BBOX = [-123.884, 41.829, -123.807, 41.887];
const KELLY_DATE = "2023-08-15";
const KELLY_SCENE_ID = "S2B_10TDM_20230815_0_L2A";

const PRESETS = [
  { label: "Kelly Fire — 2023-08-15 (Day 0, verified default)", bbox: KELLY_BBOX, date: "2023-08-15", sceneId: "S2B_10TDM_20230815_0_L2A" },
  { label: "Kelly Fire — 2023-08-23 (Day 8, progression)", bbox: KELLY_BBOX, date: "2023-08-23", sceneId: "S2A_10TDM_20230823_0_L2A" },
  { label: "Kelly Fire — 2023-08-30 (Day 15, multi-cluster)", bbox: KELLY_BBOX, date: "2023-08-30", sceneId: "S2A_10TDM_20230830_0_L2A" },
  { label: "Kelly Fire — 2023-08-18 (cloud-obscured check)", bbox: KELLY_BBOX, date: "2023-08-18", sceneId: "S2B_10TDM_20230818_0_L2A" },
  { label: "Bandipur / Mudumalai (India)", bbox: [76.48, 11.52, 76.62, 11.66], date: "2023-03-10", sceneId: "" },
  { label: "Uttarakhand Pines (India)", bbox: [79.02, 29.88, 79.16, 30.02], date: "2024-04-28", sceneId: "" },
  { label: "Custom / Draw BBOX", bbox: null, date: null, sceneId: "" },
];

const BASEMAPS = {
  satellite: {
    label: "Sat",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "Tiles &copy; Esri &mdash; Maxar, Earthstar Geographics",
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
    attribution: "Offline coordinate grid (no external tiles)",
    maxZoom: 18,
  },
};

const IMAGERY_UNDERLAYS = [
  { key: "none", label: "Basemap only" },
  { key: "true_color_rgb", label: "S2 RGB (B04/03/02)" },
  { key: "swir_false_color", label: "S2 SWIR (B12/11/04)" },
];

const ENV_UNDERLAYS = [
  { key: "none", label: "Env: None" },
  { key: "elevation_m", label: "Elevation (m)" },
  { key: "slope_deg", label: "Slope (°)" },
  { key: "fuel_group", label: "Fuel (FBFM40)" },
  { key: "canopy_cover_pct", label: "Canopy (%)" },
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

const DEFAULT_BBOX = KELLY_BBOX;
const DEFAULT_DATE = KELLY_DATE;

const fmt = (v, d = 2) =>
  v === null || v === undefined || !Number.isFinite(Number(v)) ? "—" : Number(v).toFixed(d);
const pct = (v) =>
  v === null || v === undefined || !Number.isFinite(Number(v)) ? "—" : (100 * Number(v)).toFixed(1) + "%";
const shortUtc = (iso) => (iso ? String(iso).replace("T", " ").slice(0, 16) + " UTC" : "—");
const bboxToLatLng = (b) => [[b[1], b[0]], [b[3], b[2]]];

function makeHandleIcon(cls) {
  return L.divIcon({
    className: "pg-handle " + cls,
    iconSize: cls.includes("move") ? [18, 18] : [11, 11],
    iconAnchor: cls.includes("move") ? [9, 9] : [5.5, 5.5],
  });
}

function SatAreaChart({ frames, frameIndex, onSelect }) {
  if (!frames || frames.length < 2) return null;
  const vals = frames.map((f) => f.cumulative_burned_area_km2);
  const maxV = Math.max(0.1, ...vals);
  const tick = Math.max(0.05, Math.ceil((maxV * 10) / 4) / 10);
  const x = (i) => (i * 100) / Math.max(1, frames.length - 1);
  const y = (v) => 100 - (25 * v) / tick;
  const line = vals.map((v, i) => (i ? "L" : "M") + x(i) + " " + y(v)).join("");
  return (
    <div className="rf-chart">
      <div className="rf-chart-head">
        <span>Predicted affected area (km²)</span>
        <small>{fmt(vals[frameIndex])} km²</small>
      </div>
      <div className="plot rf-plot">
        {Array.from({ length: 5 }, (_, i) => (
          <div key={i} className="tick" style={{ bottom: i * 25 + "%" }}>
            <span>{+(i * tick).toFixed(2)}</span>
          </div>
        ))}
        <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none">
          <defs>
            <linearGradient id="srFade" x2="0" y2="1">
              <stop stopColor="#ff6527" stopOpacity=".35" />
              <stop offset="1" stopColor="#ff6527" stopOpacity=".03" />
            </linearGradient>
          </defs>
          <path d={line + "L100 100H0Z"} fill="url(#srFade)" />
          <path d={line} vectorEffect="non-scaling-stroke" stroke="#ff7942" strokeWidth="2.2" fill="none" />
        </svg>
        {frames.map((f, i) => (
          <button
            key={f.frame_index}
            className={frameIndex === i ? "selected" : ""}
            aria-pressed={frameIndex === i}
            style={{ left: x(i) + "%" }}
            onClick={() => onSelect(i)}
            title={`${f.horizon_hours ? "+" + f.horizon_hours + "h" : "T0"}: ${fmt(f.cumulative_burned_area_km2)} km²`}
          >
            <i style={{ top: y(f.cumulative_burned_area_km2) + "%" }} />
            <span>{f.horizon_hours ? "+" + f.horizon_hours + "h" : "T0"}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export default function SatelliteReact({
  online,
  onStatusChange,
  onHandoverToContain,
  preventHandover,
  onConsumePreventHandover,
  onDetectionComplete,
  onForecastComplete,
}) {
  const mapDivRef = useRef(null);
  const mapShellRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const rectRef = useRef(null);
  const handlesRef = useRef([]);
  const overlaysRef = useRef({});
  const vectorGroupRef = useRef(null);
  const windGroupRef = useRef(null);
  const regionGroupRef = useRef(null);
  const drawStartRef = useRef(null);
  const dragRectRef = useRef(null);
  const drawingRef = useRef(false);
  const receivedPreventHandoverRef = useRef(false);
  const pollRef = useRef(null);
  const wsRef = useRef(null);

  const [presetIdx, setPresetIdx] = useState("0");
  const [caps, setCaps] = useState(null);
  const [bbox, setBbox] = useState(DEFAULT_BBOX);
  const [requestedDate, setRequestedDate] = useState(DEFAULT_DATE);
  const [lookbackDays, setLookbackDays] = useState(30);
  const [maxCloud, setMaxCloud] = useState(60);
  const [drawing, setDrawing] = useState(false);
  const [basemap, setBasemap] = useState("satellite");
  const [tileErrors, setTileErrors] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const [opacity, setOpacity] = useState(0.82);
  const [menuOpen, setMenuOpen] = useState(false);
  const [cursorLatLon, setCursorLatLon] = useState(null);

  // Scene search state
  const [searching, setSearching] = useState(false);
  const [searchResult, setSearchResult] = useState(null);
  const [selectedSceneId, setSelectedSceneId] = useState(KELLY_SCENE_ID);
  const [selectedLocalId, setSelectedLocalId] = useState("");

  // Detection state
  const [detJob, setDetJob] = useState(null);
  const [detData, setDetData] = useState(null);

  // Env + Compatibility state
  const [selectedRegionId, setSelectedRegionId] = useState(null);
  const [compatBusy, setCompatBusy] = useState(false);
  const [compatData, setCompatData] = useState(null);
  const [modelId, setModelId] = useState("rothermel_travel_time");
  const [horizonHours, setHorizonHours] = useState(24);
  const [weatherMode, setWeatherMode] = useState("issue_persistence");
  const [ackProxy, setAckProxy] = useState(true);
  const [ackProvisional, setAckProvisional] = useState(true);

  // Forecast state
  const [fcJob, setFcJob] = useState(null);
  const [fcData, setFcData] = useState(null);
  const [frameIndex, setFrameIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

  // UI & Layer toggles
  const [sideTab, setSideTab] = useState("scenes"); // scenes | detect | env | forecast
  const [s2Underlay, setS2Underlay] = useState("swir_false_color");
  const [envUnderlay, setEnvUnderlay] = useState("none");
  const [showDetFire, setShowDetFire] = useState(true);
  const [showLowConf, setShowLowConf] = useState(true);
  const [showProb, setShowProb] = useState(false);
  const [showCloud, setShowCloud] = useState(true);
  const [showPredCum, setShowPredCum] = useState(true);
  const [showPredNew, setShowPredNew] = useState(true);
  const [showWind, setShowWind] = useState(true);
  const [showBounds, setShowBounds] = useState(true);
  const [error, setError] = useState("");
  const [hoBusy, setHoBusy] = useState(false);
  const [hoMsg, setHoMsg] = useState("");
  // Explicitly decoupled from playback `frameIndex` — defaults strictly to T0 observed (0).
  const [handoverFrameIndex, setHandoverFrameIndex] = useState(0);
  const [lifecycleContext, setLifecycleContext] = useState(null);

  drawingRef.current = drawing;

  const stopLiveWatch = useCallback(() => {
    if (pollRef.current) {
      clearTimeout(pollRef.current);
      pollRef.current = null;
    }
    if (wsRef.current) {
      try { wsRef.current.close(); } catch {}
      wsRef.current = null;
    }
  }, []);
  useEffect(() => stopLiveWatch, [stopLiveWatch]);

  const bboxDims = useMemo(() => {
    if (!bbox) return null;
    const [w, s, e, n] = bbox;
    const latC = 0.5 * (s + n);
    const widthKm = (e - w) * 111.32 * Math.cos((latC * Math.PI) / 180);
    const heightKm = (n - s) * 110.57;
    return {
      widthKm: Math.max(0, widthKm),
      heightKm: Math.max(0, heightKm),
      areaKm2: Math.max(0, widthKm * heightKm),
      oversized: widthKm > 6.4 || heightKm > 6.4,
    };
  }, [bbox]);

  // Load capabilities + verified default scenario config + local read-only Indian scenes
  useEffect(() => {
    if (!online) return;
    let active = true;
    api("react/satellite/capabilities")
      .then((d) => {
        if (!active) return;
        setCaps(d);
        const ds = d?.default_scenario;
        if (!receivedPreventHandoverRef.current && ds?.bbox?.length === 4 && ds?.default_date) {
          setBbox(ds.bbox);
          setRequestedDate(ds.default_date);
          if (ds.satellite_product_id) setSelectedSceneId(ds.satellite_product_id);
          if (ds.recommended_default_model_id) setModelId(ds.recommended_default_model_id);
          mapRef.current?.fitBounds(bboxToLatLng(ds.bbox), { padding: [26, 26], maxZoom: 13, animate: false });
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => { active = false; };
  }, [online]);

  // Sync header metadata
  useEffect(() => {
    const detRunning = detJob && !["completed", "failed"].includes(detJob.status);
    const fcRunning = fcJob && !["completed", "failed"].includes(fcJob.status);
    const isKelly =
      bbox &&
      Math.abs(bbox[0] - KELLY_BBOX[0]) < 1e-3 &&
      Math.abs(bbox[1] - KELLY_BBOX[1]) < 1e-3;
    let sub = "Sentinel-2 L2A active-fire detection → compatible REACT spread forecast";
    if (isKelly) {
      sub = `Kelly Fire — Historical Satellite Replay · ${requestedDate}${selectedSceneId ? " · " + selectedSceneId : ""}`;
    } else if (bbox && bboxDims) {
      sub = `BBOX ${bboxDims.widthKm.toFixed(1)}×${bboxDims.heightKm.toFixed(1)} km (${bboxDims.areaKm2.toFixed(1)} km²) · ${requestedDate}`;
    }
    const cacheTag = detData
      ? detData.source_imagery_from_cache || detData.from_cache
        ? "Cached source · Live inference"
        : "Live source · Live inference"
      : caps?.default_scenario?.source_imagery_cached && isKelly
        ? "Cached source ready"
        : null;
    onStatusChange?.({
      subtitle: sub,
      canRun: false,
      busy: Boolean(detRunning || fcRunning || searching || compatBusy),
      modePill: "Satellite L2A",
      isRetrospective: weatherMode === "retrospective_historical_weather",
      cachePill: cacheTag,
      hideHistoricalButtons: true,
    });
  }, [bbox, bboxDims, requestedDate, selectedSceneId, caps, detJob, fcJob, searching, compatBusy, weatherMode, detData, onStatusChange]);

  const applyBbox = useCallback((next, clearResults = true) => {
    if (!next) {
      setBbox(null);
      if (clearResults) {
        setSearchResult(null);
        setSelectedSceneId("");
        setSelectedLocalId("");
        setDetData(null);
        setCompatData(null);
        setFcData(null);
      }
      return;
    }
    const r = next.map((x) => Number(x.toFixed(5)));
    setBbox(r);
    setError("");
    if (clearResults) {
      setSearchResult(null);
      setSelectedSceneId("");
      setSelectedLocalId("");
      setDetJob(null);
      setDetData(null);
      setCompatData(null);
      setFcJob(null);
      setFcData(null);
    }
  }, []);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapDivRef.current || mapRef.current) return;
    const map = L.map(mapDivRef.current, {
      center: [41.858, -123.8455],
      zoom: 12,
      zoomControl: false,
      attributionControl: true,
    });
    L.control.scale({ metric: true, imperial: false, position: "bottomright" }).addTo(map);
    map.fitBounds(bboxToLatLng(DEFAULT_BBOX), { padding: [26, 26], animate: false });
    const vecPane = map.createPane("srVectorPane");
    vecPane.style.zIndex = "460";
    vecPane.style.pointerEvents = "auto";
    const windPane = map.createPane("srWindPane");
    windPane.style.zIndex = "620";
    mapRef.current = map;
    vectorGroupRef.current = L.layerGroup([], { pane: "srVectorPane" }).addTo(map);
    windGroupRef.current = L.layerGroup([], { pane: "srWindPane" }).addTo(map);
    regionGroupRef.current = L.layerGroup([], { pane: "srVectorPane" }).addTo(map);

    const ro = new ResizeObserver(() => {
      if (mapRef.current === map) map.invalidateSize(false);
    });
    if (mapShellRef.current) ro.observe(mapShellRef.current);

    map.on("mousemove", (e) => {
      setCursorLatLon([e.latlng.lat.toFixed(4), e.latlng.lng.toFixed(4)]);
      if (drawingRef.current && drawStartRef.current) {
        const s = drawStartRef.current;
        const b = [
          Math.min(s.lng, e.latlng.lng),
          Math.min(s.lat, e.latlng.lat),
          Math.max(s.lng, e.latlng.lng),
          Math.max(s.lat, e.latlng.lat),
        ];
        if (dragRectRef.current) dragRectRef.current.setBounds(bboxToLatLng(b));
        else {
          dragRectRef.current = L.rectangle(bboxToLatLng(b), {
            color: "#6ae7d6",
            weight: 2,
            dashArray: "5 4",
            fillOpacity: 0.14,
          }).addTo(map);
        }
      }
    });
    map.on("mousedown", (e) => {
      if (!drawingRef.current) return;
      drawStartRef.current = e.latlng;
      map.dragging.disable();
    });
    map.on("mouseup", (e) => {
      if (!drawingRef.current || !drawStartRef.current) return;
      const s = drawStartRef.current;
      drawStartRef.current = null;
      map.dragging.enable();
      if (dragRectRef.current) {
        map.removeLayer(dragRectRef.current);
        dragRectRef.current = null;
      }
      const next = [
        Math.min(s.lng, e.latlng.lng),
        Math.min(s.lat, e.latlng.lat),
        Math.max(s.lng, e.latlng.lng),
        Math.max(s.lat, e.latlng.lat),
      ];
      setDrawing(false);
      if (Math.abs(next[2] - next[0]) > 0.002 && Math.abs(next[3] - next[1]) > 0.002) {
        applyBbox(next, true);
      }
    });
    map.on("mouseout", () => setCursorLatLon(null));
    const esc = (e) => {
      if (e.key === "Escape") {
        setDrawing(false);
        setExpanded(false);
      }
    };
    window.addEventListener("keydown", esc);
    return () => {
      ro.disconnect();
      window.removeEventListener("keydown", esc);
      map.stop();
      map.remove();
      mapRef.current = null;
    };
  }, [applyBbox]);

  useEffect(() => {
    mapRef.current?.invalidateSize(false);
  }, [expanded]);

  // Basemap tiles
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (tileRef.current) {
      map.removeLayer(tileRef.current);
      tileRef.current = null;
    }
    setTileErrors(0);
    const spec = BASEMAPS[basemap];
    if (!spec?.url) return;
    const layer = L.tileLayer(spec.url, { attribution: spec.attribution, maxZoom: spec.maxZoom });
    layer.on("tileerror", () => setTileErrors((n) => n + 1));
    layer.addTo(map);
    layer.bringToBack();
    tileRef.current = layer;
  }, [basemap]);

  // Editable BBOX rectangle + corner drag handles (reusing PREVENT's drawing UX!)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (rectRef.current) {
      map.removeLayer(rectRef.current);
      rectRef.current = null;
    }
    handlesRef.current.forEach((m) => map.removeLayer(m));
    handlesRef.current = [];
    if (!bbox) return;
    const rect = L.rectangle(bboxToLatLng(bbox), {
      color: "#6ae7d6",
      weight: 2,
      dashArray: "5 4",
      fillOpacity: 0.04,
      interactive: false,
    }).addTo(map);
    rectRef.current = rect;

    const corners = [
      { lat: bbox[1], lng: bbox[0], edit: (ll) => [ll.lng, ll.lat, bbox[2], bbox[3]] },
      { lat: bbox[3], lng: bbox[0], edit: (ll) => [ll.lng, bbox[1], bbox[2], ll.lat] },
      { lat: bbox[3], lng: bbox[2], edit: (ll) => [bbox[0], bbox[1], ll.lng, ll.lat] },
      { lat: bbox[1], lng: bbox[2], edit: (ll) => [bbox[0], ll.lat, ll.lng, bbox[3]] },
    ];
    for (const c of corners) {
      const m = L.marker([c.lat, c.lng], { draggable: true, icon: makeHandleIcon("corner") }).addTo(map);
      m.on("drag", () => {
        const nb = c.edit(m.getLatLng());
        if (nb[0] < nb[2] - 0.002 && nb[1] < nb[3] - 0.002) {
          rect.setBounds(bboxToLatLng(nb));
        }
      });
      m.on("dragend", () => {
        const nb = c.edit(m.getLatLng());
        if (nb[0] < nb[2] - 0.002 && nb[1] < nb[3] - 0.002) {
          applyBbox(nb, true);
        }
      });
      handlesRef.current.push(m);
    }
  }, [bbox, applyBbox]);

  // Fit helper
  const fitBbox = useCallback((b = bbox) => {
    if (mapRef.current && b) {
      mapRef.current.fitBounds(bboxToLatLng(b), { padding: [26, 26], maxZoom: 13, animate: false });
    }
  }, [bbox]);

  // Discrete forecast playback
  const frames = fcData?.frames || [];
  const activeFrame = frames[frameIndex] || null;
  useEffect(() => {
    if (!playing || frames.length < 2) return;
    const t = setTimeout(() => {
      setFrameIndex((i) => {
        if (i >= frames.length - 1) {
          setPlaying(false);
          return i;
        }
        return i + 1;
      });
    }, 1000 / speed);
    return () => clearTimeout(t);
  }, [playing, speed, frameIndex, frames.length]);

  // Synchronize ALL map overlays cleanly
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const clearOv = (k) => {
      if (overlaysRef.current[k]) {
        map.removeLayer(overlaysRef.current[k]);
        delete overlaysRef.current[k];
      }
    };
    const putOv = (k, ov, op, zIndex) => {
      if (!ov?.data_url || !ov?.bounds_leaflet) {
        clearOv(k);
        return;
      }
      const ex = overlaysRef.current[k];
      if (ex && ex._srUrl === ov.data_url) {
        ex.setOpacity(op);
        return;
      }
      clearOv(k);
      const layer = L.imageOverlay(ov.data_url, ov.bounds_leaflet, {
        opacity: op,
        interactive: false,
        zIndex,
        className: "rf-crisp-overlay",
      });
      layer._srUrl = ov.data_url;
      layer.addTo(map);
      overlaysRef.current[k] = layer;
    };

    const detOv = detData?.overlays;
    if (s2Underlay !== "none" && detOv?.[s2Underlay]) {
      putOv("s2", detOv[s2Underlay], 0.92, 200);
    } else clearOv("s2");

    const envOvs = fcData?.env_overlays || compatData?.overlays;
    if (envUnderlay !== "none" && envOvs?.[envUnderlay]) {
      putOv("env", envOvs[envUnderlay], Math.min(0.85, opacity), 220);
    } else clearOv("env");

    if (showCloud && detOv?.cloud_invalid_mask) {
      putOv("cloud", detOv.cloud_invalid_mask, 0.72, 235);
    } else clearOv("cloud");

    if (showProb && detOv?.fire_probability) {
      putOv("prob", detOv.fire_probability, Math.min(0.95, opacity), 255);
    } else clearOv("prob");

    if (showLowConf && detOv?.low_conf_watchlist && detData?.detection?.total_low_conf_pixels > 0) {
      putOv("lowConf", detOv.low_conf_watchlist, 0.88, 265);
    } else clearOv("lowConf");

    if (showPredCum && activeFrame && activeFrame.horizon_hours > 0 && activeFrame.overlays?.cumulative_mask) {
      putOv("predCum", activeFrame.overlays.cumulative_mask, opacity * 0.72, 270);
    } else clearOv("predCum");

    if (showPredNew && activeFrame && activeFrame.horizon_hours > 0 && activeFrame.overlays?.new_burn_mask) {
      putOv("predNew", activeFrame.overlays.new_burn_mask, opacity * 0.92, 278);
    } else clearOv("predNew");

    if (showDetFire && detOv?.active_fire_mask && detData?.detection?.total_fire_pixels > 0) {
      putOv("detFire", detOv.active_fire_mask, 0.95, 290);
    } else clearOv("detFire");

    // Vector bounds
    const vg = vectorGroupRef.current;
    vg.clearLayers();
    if (showBounds) {
      const winGeo = fcData?.window?.extent_geojson || compatData?.window?.extent_geojson || detData?.default_model_window?.extent_geojson;
      if (winGeo) {
        L.geoJSON(winGeo, {
          pane: "srVectorPane",
          style: { color: "#ff7942", weight: 2.4, fillOpacity: 0 },
        })
          .bindTooltip("REACT computation window: 64×64 @ 100 m (6.4×6.4 km)")
          .addTo(vg);
      }
      if (detData?.bbox_geojson) {
        L.geoJSON(detData.bbox_geojson, {
          pane: "srVectorPane",
          style: { color: "#cbd8e8", weight: 1.5, dashArray: "6 4", fillOpacity: 0 },
        })
          .bindTooltip(`Satellite observation coverage (${detData.geometry.projected_crs}, 20 m)`)
          .addTo(vg);
      }
    }

    // Detected fire region markers
    const rg = regionGroupRef.current;
    rg.clearLayers();
    if (detData?.detection?.detected_regions?.length) {
      for (const r of detData.detection.detected_regions.slice(0, 25)) {
        if (r.centroid_lat === null || r.centroid_lon === null) continue;
        const sel = selectedRegionId === r.region_id;
        L.circleMarker([r.centroid_lat, r.centroid_lon], {
          pane: "srVectorPane",
          radius: sel ? 8 : 5,
          color: sel ? "#ffffff" : "#ff2d55",
          weight: sel ? 2 : 1.5,
          fillColor: "#ff2d55",
          fillOpacity: sel ? 0.5 : 0.2,
        })
          .bindTooltip(`Region #${r.region_id}: ${r.pixel_count} px (${fmt(r.estimated_area_ha, 2)} ha), max p=${fmt(r.max_probability, 2)}`)
          .on("click", () => {
            setSelectedRegionId(r.region_id);
            if (detData?.detection_id) loadCompatibility(detData.detection_id, r.region_id);
          })
          .addTo(rg);
      }
    }

    // Wind vectors (directional arrows blowing FROM -> TO true north)
    const wg = windGroupRef.current;
    const cleanupWind =
      showWind && envOvs?.wind_vectors_geojson?.features?.length
        ? renderWindVectors(mapRef.current, wg, envOvs.wind_vectors_geojson.features, {
            pane: "srWindPane",
            color: "#7fd4ff",
            strokeColor: "#09111c",
            weight: 2.2,
            opacity: 0.94,
          })
        : (() => {
            wg.clearLayers();
            return () => {};
          })();
    return cleanupWind;
  }, [detData, compatData, fcData, activeFrame, s2Underlay, envUnderlay, opacity, showCloud, showProb, showLowConf, showPredCum, showPredNew, showDetFire, showWind, showBounds, selectedRegionId]);

  // Actions
  const searchScenes = async () => {
    if (!online || !bbox) return;
    setSearching(true);
    setError("");
    setSearchResult(null);
    setSelectedSceneId("");
    setSelectedLocalId("");
    try {
      const res = await api("react/satellite/scenes/search", {
        bbox,
        requested_date: requestedDate,
        lookback_days: Number(lookbackDays),
        max_cloud_cover_pct: Number(maxCloud),
        limit: 16,
      }, "POST");
      setSearchResult(res);
      if (res.recommended_scene_id) setSelectedSceneId(res.recommended_scene_id);
      setSideTab("scenes");
    } catch (e) {
      setError(e.message);
    } finally {
      setSearching(false);
    }
  };

  const loadCompatibility = useCallback(async (detId, regId = null, wxMode = weatherMode, h = horizonHours) => {
    setCompatBusy(true);
    try {
      const qs = new URLSearchParams({
        weather_forcing_mode: wxMode,
        horizon_hours: String(h),
      });
      if (regId) qs.set("region_id", String(regId));
      const cData = await api(`react/satellite/detections/${detId}/compatibility?${qs.toString()}`);
      setCompatData(cData);
      const compatibleOnes = (cData.engine_compatibility || []).filter((e) => e.compatible);
      const preferred =
        compatibleOnes.find((e) => e.model_id === "logistic+guided_net") ||
        compatibleOnes.find((e) => e.model_id === modelId) ||
        compatibleOnes[0];
      if (preferred && !compatibleOnes.some((e) => e.model_id === modelId)) {
        setModelId(preferred.model_id);
      } else if (preferred && preferred.model_id === "logistic+guided_net" && cData.environment_summary?.fuel_validated) {
        setModelId("logistic+guided_net");
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setCompatBusy(false);
    }
  }, [weatherMode, horizonHours, modelId]);

  const watchJob = (wsPath, statusUrl, onUpdate, onDone, onFail) => {
    stopLiveWatch();
    try {
      const proto = location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${proto}//${location.host}${wsPath}`);
      wsRef.current = ws;
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.status) {
            onUpdate(msg);
            if (msg.status === "completed") {
              stopLiveWatch();
              onDone(msg);
            } else if (msg.status === "failed") {
              stopLiveWatch();
              onFail(msg);
            }
          }
        } catch {}
      };
      ws.onerror = () => {};
    } catch {}
    const poll = async () => {
      try {
        const st = await api(statusUrl);
        onUpdate(st);
        if (st.status === "completed") {
          stopLiveWatch();
          onDone(st);
          return;
        }
        if (st.status === "failed") {
          stopLiveWatch();
          onFail(st);
          return;
        }
        pollRef.current = setTimeout(poll, 450);
      } catch (e) {
        stopLiveWatch();
        setError(e.message);
      }
    };
    pollRef.current = setTimeout(poll, 450);
  };

  const runDetection = async (localSceneOverride = null) => {
    if (!online || (!bbox && !localSceneOverride)) return;
    setError("");
    setDetData(null);
    setCompatData(null);
    setFcData(null);
    setFcJob(null);
    setHoMsg("");
    setPlaying(false);
    setFrameIndex(0);

    const payload = localSceneOverride
      ? {
          bbox: localSceneOverride.bbox_wgs84 || bbox || DEFAULT_BBOX,
          requested_date: (localSceneOverride.acquisition_timestamp_utc || requestedDate).slice(0, 10),
          local_scene_id: localSceneOverride.local_scene_id,
        }
      : {
          bbox,
          requested_date: requestedDate,
          scene_id: selectedSceneId || null,
          lookback_days: Number(lookbackDays),
          max_cloud_cover_pct: Number(maxCloud),
        };

    if (localSceneOverride?.bbox_wgs84) {
      setPresetIdx("0");
      setBbox(localSceneOverride.bbox_wgs84);
      fitBbox(localSceneOverride.bbox_wgs84);
      setRequestedDate((localSceneOverride.acquisition_timestamp_utc || requestedDate).slice(0, 10));
    }

    try {
      const started = await api("react/satellite/detections", payload, "POST");
      setDetJob(started);
      setSideTab("detect");
      watchJob(
        `/api/v1/ws/react/satellite/jobs/${started.detection_id}`,
        `react/satellite/detections/${started.detection_id}`,
        (st) => setDetJob(st),
        async (st) => {
          const res = await api(`react/satellite/detections/${st.detection_id}/result`);
          setDetData(res);
          const rb = res.geometry?.bbox_wgs84 || [];
          const isKellyDet =
            rb.length === 4 &&
            Math.abs(rb[0] - KELLY_BBOX[0]) < 1e-3 &&
            Math.abs(rb[1] - KELLY_BBOX[1]) < 1e-3;
          onDetectionComplete?.({
            isKelly: isKellyDet,
            detection_id: res.detection_id,
            scene_id: res.detection?.scene_id || res.scene_id || selectedSceneId,
            acquisition_date: (res.detection?.acquisition_timestamp_utc || res.requested_date || "").slice(0, 10),
            fire_pixels: res.detection?.total_fire_pixels ?? 0,
            fire_area_ha: res.detection?.total_estimated_area_ha ?? 0,
            status: res.detection?.status,
          });
          fitBbox(res.geometry.bbox_wgs84);
          if (res.detection.status === "fire_detected" && res.detection.detected_regions?.length) {
            const firstId = res.detection.detected_regions[0].region_id;
            setSelectedRegionId(firstId);
            await loadCompatibility(res.detection_id, firstId);
          }
        },
        (st) => setError(st.error?.message || "Detection failed."),
      );
    } catch (e) {
      setError(e.message);
    }
  };

  const runForecast = async () => {
    if (!online || !detData?.detection_id) return;
    setError("");
    setFcData(null);
    setHoMsg("");
    setPlaying(false);
    setFrameIndex(0);
    try {
      const started = await api("react/satellite/forecasts", {
        detection_id: detData.detection_id,
        region_id: selectedRegionId,
        model_id: modelId,
        horizon_hours: Number(horizonHours),
        weather_forcing_mode: weatherMode,
        acknowledge_active_fire_proxy: ackProxy,
        acknowledge_provisional_fuels: ackProvisional,
      }, "POST");
      setFcJob(started);
      setSideTab("forecast");
      watchJob(
        `/api/v1/ws/react/satellite/jobs/${started.forecast_id}`,
        `react/satellite/forecasts/${started.forecast_id}`,
        (st) => setFcJob(st),
        async (st) => {
          const res = await api(`react/satellite/forecasts/${st.forecast_id}/result`);
          setFcData(res);
          const fFrames = res.frames || [];
          const last = fFrames[fFrames.length - 1];
          const first = fFrames[0];
          const fb = detData?.geometry?.bbox_wgs84 || bbox || [];
          const isKellyFc =
            fb.length === 4 &&
            Math.abs(fb[0] - KELLY_BBOX[0]) < 1e-3 &&
            Math.abs(fb[1] - KELLY_BBOX[1]) < 1e-3;
          onForecastComplete?.({
            isKelly: isKellyFc,
            forecast_id: res.forecast_id,
            model_id: res.model_id,
            origin_date: (first?.target_time_utc || detData?.detection?.acquisition_timestamp_utc || requestedDate || "").slice(0, 10),
            horizon_hours: last?.horizon_hours ?? Number(horizonHours),
            initial_area_km2: first?.cumulative_burned_area_km2 ?? null,
            final_area_km2: last?.cumulative_burned_area_km2 ?? null,
          });
          setFrameIndex(Math.min(1, res.frames.length - 1));
        },
        (st) => setError(st.error?.message || "Spread forecast failed."),
      );
    } catch (e) {
      setError(e.message);
    }
  };

  // Consume PREVENT -> REACT geographical (or curated Kelly replay) handover once on arrival
  useEffect(() => {
    if (!preventHandover?.bbox?.length) return;
    receivedPreventHandoverRef.current = true;
    const nextBbox = preventHandover.bbox.map((x) => Number(x.toFixed(5)));
    setBbox(nextBbox);
    setError("");
    setDetJob(null);
    setDetData(null);
    setCompatData(null);
    setFcJob(null);
    setFcData(null);
    setSearchResult(null);
    setSelectedLocalId("");
    setSideTab("scenes");
    if (preventHandover.isHistoricalReplay && preventHandover.scenarioId === "kelly_fire_smith_river_2023") {
      setPresetIdx("0");
      setRequestedDate(preventHandover.satelliteObservationDate || KELLY_DATE);
      setSelectedSceneId(preventHandover.satelliteProductId || KELLY_SCENE_ID);
      setLifecycleContext({
        type: "kelly_replay",
        assessmentDate: preventHandover.assessmentDate || "2023-08-14",
        prefireValidTimeUtc: preventHandover.prefireValidTimeUtc || "2023-08-14T20:00:00Z",
        satelliteObservationDate: preventHandover.satelliteObservationDate || KELLY_DATE,
        satelliteAcquisitionUtc: preventHandover.satelliteAcquisitionUtc || "2023-08-15T19:13:02.783000Z",
        satelliteProductId: preventHandover.satelliteProductId || KELLY_SCENE_ID,
      });
    } else if (preventHandover.searchLatest) {
      // Current-day PREVENT -> REACT BBOX-only handover: search up to today UTC, never a future date!
      const todayUtc = new Date().toISOString().slice(0, 10);
      setPresetIdx(String(PRESETS.length - 1));
      setRequestedDate(todayUtc);
      setSelectedSceneId("");
      setLifecycleContext({
        type: "current_bbox",
        bbox: nextBbox,
        requestedDate: todayUtc,
      });
    } else {
      // Arbitrary historical region handover: transfer BBOX + explicit searchDate only (never infer future fire!)
      setPresetIdx(String(PRESETS.length - 1));
      if (preventHandover.searchDate) setRequestedDate(preventHandover.searchDate);
      setSelectedSceneId("");
      setLifecycleContext({
        type: "generic_bbox",
        bbox: nextBbox,
        searchDate: preventHandover.searchDate || null,
      });
    }
    mapRef.current?.stop();
    mapRef.current?.fitBounds(bboxToLatLng(nextBbox), { padding: [26, 26], maxZoom: 13, animate: false });
    onConsumePreventHandover?.();
  }, [preventHandover, onConsumePreventHandover]);

  const triggerHandover = async () => {
    if (!fcData?.forecast_id) return;
    setHoBusy(true);
    setHoMsg("");
    const maxIdx = Math.max(0, (fcData.frames?.length || 1) - 1);
    const targetFrame = Math.min(Math.max(0, Number(handoverFrameIndex) || 0), maxIdx);
    try {
      const ho = await api(`react/satellite/forecasts/${fcData.forecast_id}/contain-handover`, {
        frame_index: targetFrame,
      }, "POST");
      setHoMsg(`Handover ${ho.handover_id} ready (frame #${targetFrame}, ${fmt(ho.state_affected_area_km2)} km²)`);
      onHandoverToContain?.(ho);
    } catch (e) {
      setError(e.message);
    } finally {
      setHoBusy(false);
    }
  };

  const selectedEngineSpec = useMemo(
    () => compatData?.engine_compatibility?.find((e) => e.model_id === modelId) || null,
    [compatData, modelId],
  );
  const detRunning = detJob && !["completed", "failed"].includes(detJob.status);
  const fcRunning = fcJob && !["completed", "failed"].includes(fcJob.status);

  return (
    <div className="sr-wrap">
      {/* Compact Region + Date + Search Toolbar */}
      <div className="sr-toolbar">
        <div className="sr-tb-group">
          <select
            className="sr-preset"
            aria-label="Region preset"
            value={presetIdx}
            onChange={(e) => {
              setPresetIdx(e.target.value);
              const p = PRESETS[Number(e.target.value)];
              if (p?.bbox) {
                applyBbox(p.bbox, true);
                if (p.date) setRequestedDate(p.date);
                if (p.sceneId) setSelectedSceneId(p.sceneId);
                fitBbox(p.bbox);
              }
            }}
          >
            {PRESETS.map((p, i) => (
              <option key={p.label} value={i}>{p.label}</option>
            ))}
          </select>
          <button
            className={"rf-tool-btn" + (drawing ? " active" : "")}
            onClick={() => setDrawing((v) => !v)}
            title="Click and drag on the map to draw a bounding box"
          >
            <SquareDashedMousePointer size={14} />
            {drawing ? "Drawing…" : "Draw BBOX"}
          </button>
          <button
            className="rf-tool-btn"
            aria-label="Clear BBOX"
            disabled={!bbox}
            onClick={() => applyBbox(null, true)}
            title="Clear bounding box"
          >
            <Trash2 size={14} />
          </button>
        </div>

        <div className="sr-tb-group">
          <label className="sr-date">
            <span>Date</span>
            <input
              aria-label="Target acquisition date"
              type="date"
              value={requestedDate}
              onChange={(e) => {
                const nextDate = e.target.value;
                setRequestedDate(nextDate);
                if (detData && detData.requested_date !== nextDate) {
                  setDetData(null);
                  setDetJob(null);
                  setCompatData(null);
                  setFcData(null);
                  setFcJob(null);
                  setSearchResult(null);
                  setSelectedSceneId("");
                }
              }}
            />
          </label>
          <label className="sr-num" title="Search earlier scenes up to N days back (never future!)">
            <span>Lookback</span>
            <input type="number" min="0" max="90" value={lookbackDays} onChange={(e) => setLookbackDays(e.target.value)} />
          </label>
          <label className="sr-num" title="Maximum scene cloud cover %">
            <span>Cloud≤%</span>
            <input type="number" min="0" max="100" value={maxCloud} onChange={(e) => setMaxCloud(e.target.value)} />
          </label>
          <button className="primary sr-btn" disabled={!online || !bbox || searching} onClick={searchScenes}>
            <Search size={14} /> {searching ? "Searching…" : "Search S2"}
          </button>
          <button
            className="rf-tool-btn sr-detect-btn"
            disabled={!online || !bbox || detRunning || (!selectedSceneId && !searchResult)}
            onClick={() => runDetection(null)}
            title="Acquire selected Sentinel-2 L2A scene (or cached raw source) and run LIVE Pyro Gaurd detection"
          >
            <Satellite size={14} /> {detRunning ? "Detecting…" : "Run detection"}
          </button>
        </div>
      </div>

      {/* Live pipeline status / error */}
      {lifecycleContext && (
        <div className="pg-notice-bar" role="status" data-testid="sr-lifecycle-banner">
          <ShieldCheck size={14} />
          <span>
            {lifecycleContext.type === "kelly_replay"
              ? `Unified Kelly Fire Replay · PREVENT pre-fire assessment: ${lifecycleContext.assessmentDate} 12:00 LST (${lifecycleContext.prefireValidTimeUtc.slice(11, 16)} UTC, retrospective ERA5) → Curated recorded S2 observation: ${lifecycleContext.satelliteObservationDate} (${lifecycleContext.satelliteProductId}, ${lifecycleContext.satelliteAcquisitionUtc.slice(11, 16)} UTC). PREVENT did not predict exact ignition timing.`
              : lifecycleContext.type === "current_bbox"
                ? `Current BBOX from PREVENT (${lifecycleContext.bbox.map((v) => v.toFixed(3)).join(", ")}) · Search date set to today (${lifecycleContext.requestedDate} UTC). Click Search S2 to find the latest available Sentinel-2 scene within the lookback window (not continuous real-time monitoring; revisit ~5 days).`
                : `Transferred BBOX from PREVENT (${lifecycleContext.bbox.map((v) => v.toFixed(3)).join(", ")})${lifecycleContext.searchDate ? ` · search date ${lifecycleContext.searchDate}` : " — choose an acquisition date explicitly"} (no future wildfire date inferred).`}
          </span>
          <button
            type="button"
            onClick={() => setLifecycleContext(null)}
            aria-label="Dismiss lifecycle notice"
            style={{ marginLeft: "auto", background: "none", border: 0, color: "inherit", cursor: "pointer" }}
          >
            <X size={13} />
          </button>
        </div>
      )}
      {error && (
        <div className="pg-notice-bar rf-error-bar" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
          <button onClick={() => setError("")} aria-label="Dismiss"><X size={13} /></button>
        </div>
      )}
      {(detRunning || fcRunning) && (
        <div className="rf-status-strip" role="status">
          <Activity size={14} className="rf-spin" />
          <b>{detRunning ? detJob.stage_label : fcJob.stage_label}</b>
          <small>{detRunning ? detJob.detection_id : fcJob.forecast_id}</small>
        </div>
      )}

      {/* Main Map + Compact Side Panel (maximal viewport space!) */}
      <div className="pg-workspace rf-workspace sr-workspace">
        <article className="pg-map-card">
          <div className="pg-top-bar">
            <div className="row" style={{ gap: 6 }}>
              <select
                className="pg-layer-select"
                aria-label="Satellite composite"
                value={s2Underlay}
                onChange={(e) => setS2Underlay(e.target.value)}
              >
                {IMAGERY_UNDERLAYS.map((l) => <option key={l.key} value={l.key}>{l.label}</option>)}
              </select>
              <select
                className="pg-layer-select"
                aria-label="Environmental underlay"
                value={envUnderlay}
                onChange={(e) => setEnvUnderlay(e.target.value)}
              >
                {ENV_UNDERLAYS.map((l) => <option key={l.key} value={l.key}>{l.label}</option>)}
              </select>
              <button className="rf-tool-btn" onClick={() => setMenuOpen((v) => !v)} aria-expanded={menuOpen}>
                <Layers size={14} /> Layers
              </button>
              <label className="rf-opacity">
                <span>Opac.</span>
                <input type="range" min="0.2" max="1" step="0.05" value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} />
              </label>
            </div>
            <div className="tabs pg-basemap-tabs">
              {Object.entries(BASEMAPS).map(([k, spec]) => (
                <button key={k} className={basemap === k ? "active" : ""} onClick={() => setBasemap(k)}>{spec.label}</button>
              ))}
            </div>
          </div>

          <div className={"pg-map-shell sr-map-shell " + (expanded ? "expanded" : "")} ref={mapShellRef} style={drawing ? { cursor: "crosshair" } : undefined}>
            <div ref={mapDivRef} className="pg-leaflet-v3" />

            {tileErrors >= 2 && basemap !== "offline" && (
              <div className="pg-tile-warn">
                <span>Basemap tiles failed.</span>
                <button onClick={() => setBasemap("offline")}>Switch to Grid</button>
              </div>
            )}

            {menuOpen && (
              <aside className="rf-overlay-menu">
                <div className="rf-om-head">
                  <b>Map layers</b>
                  <button onClick={() => setMenuOpen(false)} aria-label="Close"><X size={13} /></button>
                </div>
                <label><input type="checkbox" checked={showDetFire} onChange={(e) => setShowDetFire(e.target.checked)} /> Detected active fire (20 m)</label>
                <label><input type="checkbox" checked={showLowConf} onChange={(e) => setShowLowConf(e.target.checked)} /> Watchlist [0.30–0.60)</label>
                <label><input type="checkbox" checked={showProb} onChange={(e) => setShowProb(e.target.checked)} /> Fire probability score</label>
                <label><input type="checkbox" checked={showCloud} onChange={(e) => setShowCloud(e.target.checked)} /> SCL cloud / invalid pixels</label>
                <div className="rf-om-sep">Forecast (100 m)</div>
                <label><input type="checkbox" checked={showPredCum} onChange={(e) => setShowPredCum(e.target.checked)} /> Predicted cumulative</label>
                <label><input type="checkbox" checked={showPredNew} onChange={(e) => setShowPredNew(e.target.checked)} /> Predicted new growth</label>
                <div className="rf-om-sep">Context</div>
                <label><input type="checkbox" checked={showWind} onChange={(e) => setShowWind(e.target.checked)} /> Wind vectors (t0)</label>
                <label><input type="checkbox" checked={showBounds} onChange={(e) => setShowBounds(e.target.checked)} /> S2 coverage & 6.4 km box</label>
              </aside>
            )}

            <div className="controls">
              <button aria-label="Toggle full map" onClick={() => setExpanded((v) => !v)}>{expanded ? <Minimize2 size={17} /> : <Maximize2 size={17} />}</button>
              <div>
                <button aria-label="Zoom in" onClick={() => mapRef.current?.zoomIn()}><Plus size={17} /></button>
                <button aria-label="Zoom out" onClick={() => mapRef.current?.zoomOut()}><Minus size={17} /></button>
              </div>
              <button aria-label="Fit to BBOX" onClick={() => fitBbox(bbox)}><LocateFixed size={17} /></button>
            </div>

            {/* Persistent Dynamic Map Legend (updates according to visible layers!) */}
            <div className="rf-map-legend" aria-label="Map legend">
              {bbox && <span><i className="rf-sw-line teal" /> BBOX</span>}
              {showBounds && detData && <span><i className="rf-sw-line slate" /> S2 coverage</span>}
              {showBounds && (fcData || compatData || detData?.default_model_window) && (
                <span><i className="rf-sw-line orange" /> 6.4×6.4 km window</span>
              )}
              {showDetFire && detData?.detection?.total_fire_pixels > 0 && <span><i style={{ background: "#ff2d55" }} /> Active fire (20 m)</span>}
              {showLowConf && detData?.detection?.total_low_conf_pixels > 0 && <span><i style={{ background: "#ffc43d" }} /> Watchlist</span>}
              {showCloud && detData?.overlays?.cloud_invalid_mask && <span><i style={{ background: "#8cb4dc" }} /> Cloud / invalid</span>}
              {showPredCum && fcData && <span><i style={{ background: "#ff921c" }} /> Pred. cum.</span>}
              {showPredNew && fcData && <span><i style={{ background: "#ffd648" }} /> Pred. new</span>}
              {showWind && (fcData?.env_overlays?.wind_vectors_geojson?.features?.length || compatData?.overlays?.wind_vectors_geojson?.features?.length) > 0 && (
                <span><WindArrowLegendIcon color="#7fd4ff" /> Wind (blowing toward)</span>
              )}
              {envUnderlay === "fuel_group" && (
                <span className="rf-fuel-inline">
                  {FUEL_LEGEND.map(([k, l, c]) => <em key={k}><i style={{ background: c }} />{l}</em>)}
                </span>
              )}
            </div>

            <div className="rf-map-meta">
              {cursorLatLon ? `${cursorLatLon[0]}, ${cursorLatLon[1]} · ` : ""}
              {bbox ? `[${bbox.map((x) => x.toFixed(3)).join(", ")}]` : "No BBOX"}
              {detData ? ` · Det. 20 m (${detData.geometry.projected_crs})` : ""}
              {fcData ? " · Model 100 m" : ""}
            </div>
          </div>

          {/* Discrete Timeline Controls (always compact & accessible) */}
          <div className="rf-timeline">
            <button aria-label="Restart" disabled={!frames.length} onClick={() => { setPlaying(false); setFrameIndex(0); }}><RotateCcw size={15} /></button>
            <button aria-label="Previous frame" disabled={!frames.length || frameIndex <= 0} onClick={() => { setPlaying(false); setFrameIndex((i) => Math.max(0, i - 1)); }}><SkipBack size={15} /></button>
            <button className="primary rf-play-btn" disabled={frames.length < 2} onClick={() => { if (frameIndex >= frames.length - 1) setFrameIndex(0); setPlaying((p) => !p); }}>
              {playing ? <Pause size={14} /> : <Play size={14} />}
              {playing ? "Pause" : "Play"}
            </button>
            <button aria-label="Next frame" disabled={!frames.length || frameIndex >= frames.length - 1} onClick={() => { setPlaying(false); setFrameIndex((i) => Math.min(frames.length - 1, i + 1)); }}><SkipForward size={15} /></button>
            <input aria-label="Scrub forecast frames" type="range" min="0" max={Math.max(0, frames.length - 1)} step="1" disabled={frames.length < 2} value={frameIndex} onChange={(e) => { setPlaying(false); setFrameIndex(Number(e.target.value)); }} />
            <select aria-label="Playback speed" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
              {[0.5, 1, 2].map((s) => <option key={s} value={s}>{s}×</option>)}
            </select>
            <div className="rf-tl-info">
              {activeFrame ? (
                <>
                  <b>{activeFrame.horizon_hours === 0 ? "T0 · Detected proxy" : `+${activeFrame.horizon_hours}h · Simulated`}</b>
                  <small>{shortUtc(activeFrame.target_time_utc)}</small>
                </>
              ) : (
                <small>{detData ? `Obs: ${shortUtc(detData.detection.acquisition_timestamp_utc)}` : "No forecast frames yet"}</small>
              )}
            </div>
          </div>
        </article>

        {/* Compact Right Analysis Panel */}
        <article className="pg-side-panel rf-side-panel">
          <div className="pg-side-head">
            <div className="pg-side-tabs">
              {[
                ["scenes", "Scenes"],
                ["detect", "Detect"],
                ["env", "Env/Compat"],
                ["forecast", "Forecast"],
              ].map(([k, lbl]) => (
                <button key={k} className={sideTab === k ? "active" : ""} onClick={() => setSideTab(k)}>{lbl}</button>
              ))}
            </div>
          </div>

          <div className="pg-side-body">
            {sideTab === "scenes" && (
              <>
                {caps?.default_scenario && bbox && Math.abs(bbox[0] - KELLY_BBOX[0]) < 1e-3 && (
                  <div className="sr-avail-box" style={{ borderColor: "#ff794255" }}>
                    <b style={{ color: "#ffb086" }}>{caps.default_scenario.label}</b>
                    <small>
                      Default: <code>{caps.default_scenario.satellite_product_id}</code> ({caps.default_scenario.default_date}, 0.0% local SCL cloud). 2023-08-18 was 100% locally obscured.
                    </small>
                    <small>
                      Exposure: Det. <b>unexposed</b> (Aug 2020) · Spread <b>val_2023_wildfire</b> (not 2019 train, not 2024 holdout). Curated demo — not independent validation.
                    </small>
                  </div>
                )}
                {bboxDims?.oversized && (
                  <div className="rf-warn-item">
                    <AlertTriangle size={12} />
                    <span>BBOX ({bboxDims.widthKm.toFixed(2)}×{bboxDims.heightKm.toFixed(2)} km) exceeds 6.40×6.40 km REACT window. Detection covers full BBOX via 256×256 tiled inference; forecasting centers on a selected fire region.</span>
                  </div>
                )}
                {searchResult ? (
                  <>
                    <div className="sr-avail-box">
                      <b>{searchResult.availability_status.replaceAll("_", " ")}</b>
                      <small>{searchResult.availability_message}</small>
                    </div>
                    <div className="sr-scene-list">
                      {(searchResult.scenes || []).map((sc) => (
                        <button
                          key={sc.scene_id}
                          className={"sr-scene-item" + (selectedSceneId === sc.scene_id ? " active" : "")}
                          disabled={!sc.eligible}
                          onClick={() => {
                            if (selectedSceneId !== sc.scene_id) {
                              setDetData(null);
                              setDetJob(null);
                              setCompatData(null);
                              setFcData(null);
                              setFcJob(null);
                            }
                            setSelectedSceneId(sc.scene_id);
                            setSelectedLocalId("");
                          }}
                        >
                          <div>
                            <b>{sc.acquisition_date}</b>
                            <span className={"rf-badge " + (sc.is_exact_date ? "ok" : "warn")}>
                              {sc.is_exact_date ? "Exact date" : `-${sc.observation_age_days}d`}
                            </span>
                            {sc.is_cached && <span className="rf-badge info">Cached</span>}
                          </div>
                          <small className="rf-mono">{sc.scene_id}</small>
                          <small>
                            Cloud {sc.cloud_cover_pct ?? "—"}% · Cov {pct(sc.bbox_coverage_fraction)} · PB {sc.processing_baseline} · {sc.has_scl ? "SCL ✓" : "no SCL"}
                          </small>
                        </button>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="rf-note-p">Draw or pick a BBOX and date, then click <b>Search S2</b> to find causal Sentinel-2 L2A scenes (never queries future imagery).</p>
                )}

                {caps?.local_demo_scenes?.length > 0 && (
                  <div className="sr-local-box">
                    <div className="rf-om-sep">Read-only local Indian S2 subsets (offline)</div>
                    <select
                      aria-label="Local Indian Sentinel-2 scene"
                      value={selectedLocalId}
                      onChange={(e) => setSelectedLocalId(e.target.value)}
                    >
                      <option value="">Choose cached Indian S2 scene…</option>
                      {caps.local_demo_scenes.map((ls) => (
                        <option key={ls.local_scene_id} value={ls.local_scene_id}>
                          {ls.local_scene_id} · {(ls.acquisition_timestamp_utc || "").slice(0, 10)} · {ls.shape.join("×")}
                        </option>
                      ))}
                    </select>
                    <button
                      className="rf-tool-btn"
                      style={{ width: "100%", justifyContent: "center", marginTop: 6 }}
                      disabled={!selectedLocalId || detRunning}
                      onClick={() => {
                        const ls = caps.local_demo_scenes.find((x) => x.local_scene_id === selectedLocalId);
                        if (ls) runDetection(ls);
                      }}
                    >
                      <Satellite size={13} /> Detect on local subset
                    </button>
                  </div>
                )}
              </>
            )}

            {sideTab === "detect" && (
              <>
                {!detData ? (
                  <p className="rf-note-p">No detection executed yet. Run detection on a selected Sentinel-2 scene.</p>
                ) : (
                  <>
                    <div className={"sr-status-card " + detData.detection.status}>
                      {detData.detection.status === "fire_detected" ? <Flame size={16} /> : <AlertTriangle size={16} />}
                      <div>
                        <b>{detData.detection.status.replaceAll("_", " ").toUpperCase()}</b>
                        <small>{shortUtc(detData.detection.acquisition_timestamp_utc)} · {detData.detection.inference_duration_ms} ms</small>
                      </div>
                    </div>
                    <div className="rf-kv-list">
                      <div className="item">Confirmed fire px (20 m) <b>{detData.detection.total_fire_pixels} ({fmt(detData.detection.total_estimated_area_ha, 2)} ha)</b></div>
                      <div className="item">Watchlist [0.30–0.60) <b>{detData.detection.total_low_conf_pixels} px</b></div>
                      <div className="item">Observable coverage <b>{pct(detData.detection.quality_indicators.observable_pixel_fraction)}</b></div>
                      <div className="item">SCL cloud fraction <b>{detData.detection.quality_indicators.cloud_fraction_scl !== null ? pct(detData.detection.quality_indicators.cloud_fraction_scl) : "Unavailable"}</b></div>
                      <div className="item">Radiometry regime <b>{detData.detection.radiometric_regime}</b></div>
                      <div className="item">Model SHA-256 <b className="rf-mono">{detData.detection.checkpoint_sha256.slice(0, 12)}…</b></div>
                    </div>
                    {detData.detection.detected_regions?.length > 0 && (
                      <div className="rf-table-mini">
                        <table>
                          <thead><tr><th>Reg</th><th>Px</th><th>Area ha</th><th>Max p</th></tr></thead>
                          <tbody>
                            {detData.detection.detected_regions.slice(0, 10).map((r) => (
                              <tr
                                key={r.region_id}
                                className={selectedRegionId === r.region_id ? "active" : ""}
                                onClick={() => {
                                  setSelectedRegionId(r.region_id);
                                  loadCompatibility(detData.detection_id, r.region_id);
                                  if (r.centroid_lat && r.centroid_lon) {
                                    mapRef.current?.panTo([r.centroid_lat, r.centroid_lon]);
                                  }
                                }}
                              >
                                <td>#{r.region_id}</td>
                                <td>{r.pixel_count}</td>
                                <td>{fmt(r.estimated_area_ha, 2)}</td>
                                <td>{fmt(r.max_probability, 2)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    {detData.detection.warnings?.map((w, i) => (
                      <div key={i} className="rf-warn-item"><AlertTriangle size={12} /> <span>{w}</span></div>
                    ))}
                    {detData.detection.status === "fire_detected" && (
                      <div style={{ display: "grid", gap: 6 }}>
                        <button className="primary" style={{ width: "100%", justifyContent: "center" }} onClick={() => setSideTab("env")}>
                          Inspect env &amp; compatibility <ArrowRight size={14} />
                        </button>
                        {detData.comparison && (
                          <button
                            className="rf-tool-btn"
                            style={{ width: "100%", justifyContent: "center" }}
                            onClick={() => {
                              document.getElementById("sr-rgb-comparison")?.scrollIntoView({ behavior: "smooth", block: "start" });
                            }}
                          >
                            View RGB comparison ↓
                          </button>
                        )}
                      </div>
                    )}
                  </>
                )}
              </>
            )}

            {sideTab === "env" && (
              <>
                {compatBusy ? (
                  <div className="rf-status-strip"><Activity size={14} className="rf-spin" /> Fetching terrain, fuels & causal weather…</div>
                ) : !compatData ? (
                  <p className="rf-note-p">Detect active fire first to acquire aligned environmental inputs and check engine compatibility.</p>
                ) : (
                  <>
                    <div className="rf-kv-list">
                      <div className="item">Fuel tier <b className={compatData.environment_summary.fuel_validated ? "" : "sr-warn-txt"}>{compatData.environment_summary.fuel_source_tier}</b></div>
                      <div className="item">Seed in 6.4 km tile <b>{compatData.aggregation.model_seed_cells_100m} cells ({fmt(compatData.aggregation.native_fire_area_in_window_ha, 2)} ha native)</b></div>
                      <div className="item">Window coverage <b>{pct(compatData.aggregation.window_fire_coverage_fraction)}</b></div>
                      <div className="item">Burnable seed cells <b>{compatData.environment_summary.seed_on_burnable_cells} / {compatData.environment_summary.seed_cells_100m}</b></div>
                      <div className="item">Elevation <b>{fmt(compatData.environment_summary.elevation_m.min, 0)}–{fmt(compatData.environment_summary.elevation_m.max, 0)} m</b></div>
                      <div className="item">Slope avg / max <b>{fmt(compatData.environment_summary.slope_deg.mean, 1)}° / {fmt(compatData.environment_summary.slope_deg.max, 1)}°</b></div>
                    </div>
                    {compatData.environment_summary.weather_at_origin && (
                      <div className="rf-wx-grid">
                        <div><Thermometer size={13} color="#ff775d" /><small>Temp</small><b>{fmt(compatData.environment_summary.weather_at_origin.temperature_c_mean, 1)} °C</b></div>
                        <div><Wind size={13} color="#64baff" /><small>Wind</small><b>{fmt(compatData.environment_summary.weather_at_origin.wind_speed_kmh_mean, 1)} km/h</b></div>
                        <div><Droplets size={13} color="#42d8be" /><small>1h EMC*</small><b>{fmt(compatData.environment_summary.weather_at_origin.dead_fm_1h_pct_mean, 1)}%</b></div>
                        <div><CloudRain size={13} color="#ab9aff" /><small>24h rain</small><b>{fmt(compatData.environment_summary.weather_at_origin.precipitation_24h_mm_mean, 1)} mm</b></div>
                      </div>
                    )}
                    <div className="sr-fc-form">
                      <label className="rf-cfg-field">
                        <span>Forecasting engine</span>
                        <select value={modelId} onChange={(e) => setModelId(e.target.value)}>
                          {(compatData.engine_compatibility || []).map((e) => (
                            <option key={e.model_id} value={e.model_id} disabled={!e.compatible}>
                              {e.label} {e.compatible ? "" : "[BLOCKED]"}
                            </option>
                          ))}
                        </select>
                      </label>
                      {selectedEngineSpec && !selectedEngineSpec.compatible && (
                        <div className="rf-warn-item"><AlertTriangle size={12} /> <span>{selectedEngineSpec.blocking_reasons.join(" ")}</span></div>
                      )}
                      <div className="row" style={{ gap: 6 }}>
                        <label className="rf-cfg-field" style={{ flex: 1 }}>
                          <span>Horizon</span>
                          <select value={horizonHours} onChange={(e) => setHorizonHours(Number(e.target.value))}>
                            {[12, 24, 36, 48].map((h) => <option key={h} value={h}>+{h}h</option>)}
                          </select>
                        </label>
                        <label className="rf-cfg-field" style={{ flex: 2 }}>
                          <span>Weather forcing</span>
                          <select
                            value={weatherMode}
                            onChange={(e) => {
                              const next = e.target.value;
                              setWeatherMode(next);
                              loadCompatibility(detData.detection_id, selectedRegionId, next, horizonHours);
                            }}
                          >
                            <option value="issue_persistence">Causal (acquisition persistence)</option>
                            <option value="retrospective_historical_weather">Retrospective reanalysis (non-causal)</option>
                          </select>
                        </label>
                      </div>
                      <label className="rf-check">
                        <input type="checkbox" checked={ackProxy} onChange={(e) => setAckProxy(e.target.checked)} />
                        <span>Acknowledge active-fire lower-bound proxy</span>
                      </label>
                      {!compatData.environment_summary.fuel_validated && (
                        <label className="rf-check">
                          <input type="checkbox" checked={ackProvisional} onChange={(e) => setAckProvisional(e.target.checked)} />
                          <span>Acknowledge provisional WorldCover→FBFM40</span>
                        </label>
                      )}
                      <button
                        className="primary"
                        style={{ width: "100%", justifyContent: "center" }}
                        disabled={
                          fcRunning ||
                          !selectedEngineSpec?.compatible ||
                          !ackProxy ||
                          (!compatData.environment_summary.fuel_validated && !ackProvisional)
                        }
                        onClick={runForecast}
                      >
                        <Play size={14} fill="currentColor" /> {fcRunning ? "Forecasting…" : "Run spread forecast"}
                      </button>
                    </div>
                    {compatData.warnings?.map((w, i) => (
                      <div key={i} className="rf-warn-item"><AlertTriangle size={12} /> <span>{w}</span></div>
                    ))}
                  </>
                )}
              </>
            )}

            {sideTab === "forecast" && (
              <>
                {!fcData ? (
                  <p className="rf-note-p">Run a compatible spread forecast from the Env/Compat tab to inspect frames and transfer to CONTAIN.</p>
                ) : (
                  <>
                    <div className="sr-status-card fire_detected">
                      <CheckCircle2 size={15} />
                      <div>
                        <b>{fcData.model_id} ({fcData.model_version})</b>
                        <small>{fmt(fcData.inference_duration_ms, 0)} ms · {fcData.is_causal_weather ? "Causal persistence" : "Retrospective"}</small>
                      </div>
                    </div>
                    <SatAreaChart frames={frames} frameIndex={frameIndex} onSelect={(i) => { setPlaying(false); setFrameIndex(i); }} />
                    <div className="rf-table-mini">
                      <table>
                        <thead><tr><th>Lead</th><th>Total km²</th><th>New km²</th><th>Type</th></tr></thead>
                        <tbody>
                          {frames.map((f) => (
                            <tr key={f.frame_index} className={f.frame_index === frameIndex ? "active" : ""} onClick={() => { setPlaying(false); setFrameIndex(f.frame_index); }}>
                              <td>{f.horizon_hours ? `+${f.horizon_hours}h` : "T0"}</td>
                              <td>{fmt(f.cumulative_burned_area_km2)}</td>
                              <td>{fmt(f.new_burned_area_km2)}</td>
                              <td>{f.horizon_hours ? "Sim" : "Obs*"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="rf-handover-box">
                      <div className="rf-hb-text">
                        <b><ShieldCheck size={14} /> CONTAIN handover</b>
                        <small>
                          Independent of timeline playback (currently viewing{" "}
                          {frames[frameIndex]?.horizon_hours ? `+${frames[frameIndex].horizon_hours}h` : "T0"}).
                          Default deploys at <span style={{ fontWeight: 600, color: "#f1f4f8" }}>T0 observed</span> (no future ground truth).
                        </small>
                        <label style={{ display: "grid", gap: 3, marginTop: 4, fontSize: 11 }}>
                          <span style={{ color: "#9db0c6" }}>Initialization checkpoint</span>
                          <select
                            aria-label="CONTAIN initialization checkpoint"
                            data-testid="sr-handover-checkpoint"
                            value={Math.min(handoverFrameIndex, Math.max(0, frames.length - 1))}
                            onChange={(e) => setHandoverFrameIndex(Number(e.target.value))}
                            style={{
                              background: "#0d1621",
                              color: "#f1f4f8",
                              border: "1px solid #2b3c52",
                              borderRadius: 6,
                              padding: "4px 6px",
                              fontSize: 11,
                            }}
                          >
                            {frames.map((fr) => (
                              <option key={fr.frame_index} value={fr.frame_index}>
                                {fr.horizon_hours === 0
                                  ? `T0 observed — early intervention (${fmt(fr.cumulative_burned_area_km2)} km², ${fr.cumulative_burned_cells_100m} cells)`
                                  : `+${fr.horizon_hours}h simulated — delayed (${fmt(fr.cumulative_burned_area_km2)} km², ${fr.cumulative_burned_cells_100m} cells)`}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <button className="primary rf-ho-btn" disabled={hoBusy} onClick={triggerHandover}>
                        {hoBusy ? "Preparing…" : "Open in CONTAIN"} <ArrowRight size={14} />
                      </button>
                      {hoMsg && <small className="rf-ok-text">{hoMsg}</small>}
                    </div>
                    <p className="rf-note-p">{fcData.ground_truth_note}</p>
                  </>
                )}
              </>
            )}
          </div>
        </article>
      </div>

      {/* Phase 10.3.7 — Authentic Sentinel-2 RGB & Native 20 m Active-Fire Segmentation Comparison */}
      <div id="sr-rgb-comparison">
        <SatelliteComparison
          comparison={detData?.comparison || null}
          detJob={detJob}
          detError={error}
        />
      </div>
    </div>
  );
}
