import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  Plus,
  Minus,
  Maximize2,
  Minimize2,
  LocateFixed,
  Layers,
  SquareDashedMousePointer,
  Trash2,
  RotateCcw,
  Thermometer,
  Wind,
  Droplets,
  Flame,
  AlertTriangle,
  X,
  Activity,
  Info,
  ChevronRight,
  ChevronDown,
  HelpCircle,
  WifiOff,
  ArrowRight,
  Satellite,
  Clock3,
  History,
} from "lucide-react";
import { api } from "./data";

// Fallback coordinates mirror backend canonical config (`fireline/demo_scenario.py` & `default_scenario.json`).
const MUDUMALAI_FALLBACK_BBOX = [76.5407, 11.5512, 76.5993, 11.6088];
const MUDUMALAI_FALLBACK_CENTER = [11.58, 76.57];
const KELLY_FALLBACK_BBOX = [-123.884, 41.829, -123.807, 41.887];
const KELLY_FALLBACK_CENTER = [41.858, -123.8455];
const KELLY_FALLBACK_PREFIRE_DATE = "2023-08-14";

const KELLY_PREFIRE_DATES = [
  { date: "2023-08-12", label: "2023-08-12 (T−3d)" },
  { date: "2023-08-13", label: "2023-08-13 (T−2d)" },
  { date: "2023-08-14", label: "2023-08-14 (T−1d, default)" },
];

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

const PRIMARY_LAYERS = [
  { key: "fwi_danger", label: "Fire weather danger (FWI)" },
  { key: "ffmc", label: "FFMC (fine fuel moisture)" },
  { key: "drought_dc", label: "Drought Code (DC)" },
  { key: "isi", label: "Initial Spread Index (ISI)" },
  { key: "veg_moisture_ndmi", label: "Vegetation moisture (NDMI)" },
  { key: "landscape", label: "Local landscape (10–30 m)" },
  { key: "legacy_relative", label: "Relative susceptibility (legacy)" },
];

const HORIZONS = [
  { hours: 0, label: "Current" },
  { hours: 24, label: "+24h" },
  { hours: 48, label: "+48h" },
  { hours: 72, label: "+72h" },
  { hours: 96, label: "+96h" },
];

const STAGE_LABELS = {
  queued: "Queued analysis…",
  validating: "Validating BBOX…",
  acquiring_terrain: "Retrieving DEM 30 m terrain…",
  acquiring_landcover: "Retrieving WorldCover 10 m…",
  acquiring_vegetation: "Checking Sentinel-2 NDVI/NDMI…",
  acquiring_weather: "Acquiring 120d ERA5 + forecast weather…",
  executing_cffdrs: "Computing CFFDRS/FWI + landscape…",
  building_overlay: "Building georeferenced overlays…",
  succeeded: "Complete",
  failed: "Failed",
};

const EFFIS_BAND_META = [
  ["very_extreme", "Very Extreme", "≥ 70", "#8f1d5e"],
  ["extreme", "Extreme", "50–70", "#e43822"],
  ["very_high", "Very High", "38–50", "#fa7926"],
  ["high", "High", "21.3–38", "#ffca45"],
  ["moderate", "Moderate", "11.2–21.3", "#a8cc60"],
  ["low", "Low", "< 11.2", "#2cb99b"],
];

const EFFIS_INDEX_NAME = [
  "Non-burnable / nodata",
  "Low (< 11.2)",
  "Moderate (11.2–21.3)",
  "High (21.3–38.0)",
  "Very High (38.0–50.0)",
  "Extreme (50.0–70.0)",
  "Very Extreme (≥ 70.0)",
];

const LEGACY_BAND_META = [
  ["extreme", "Extreme", "80–100th pct", "#e43822"],
  ["very_high", "Very high", "60–80th pct", "#fa7926"],
  ["high", "High", "40–60th pct", "#ffca45"],
  ["moderate", "Moderate", "20–40th pct", "#c1d561"],
  ["low", "Low", "0–20th pct", "#2cb99b"],
];

const LEGACY_INDEX_NAME = [
  "Non-burnable / nodata",
  "Low (0–20th pct)",
  "Moderate (20–40th pct)",
  "High (40–60th pct)",
  "Very high (60–80th pct)",
  "Extreme (80–100th pct)",
];

const GLOSSARY = [
  ["FWI", "Fire Weather Index estimates potential fire intensity from weather and fuel moisture. It does not predict the probability of ignition."],
  ["FFMC", "Fine Fuel Moisture Code tracks how dry surface litter (needles, twigs, grass) is. Converted to DFMC (%) as an estimate, not a field measurement."],
  ["DMC", "Duff Moisture Code tracks dryness in loosely compacted organic layers (5–10 cm deep) over days to weeks."],
  ["DC", "Drought Code tracks long-term deep soil / organic drying (~52-day time lag)."],
  ["ISI", "Initial Spread Index combines FFMC and wind speed to estimate potential initial fire spread rate."],
  ["BUI", "Buildup Index combines DMC and DC to reflect total fuel available for combustion."],
  ["NDMI", "Normalized Difference Moisture Index (Sentinel-2, 20 m) measures canopy water content on the satellite scene date only."],
  ["Resolution", "Fire weather comes from coarse ~9–25 km model grids; local landscape uses 10–30 m terrain/land-cover. A 64×64 display grid does NOT imply 4,096 independent weather stations."],
  ["Ignition prob.", "Absolute wildfire ignition probability is unavailable (null) because no locally calibrated ignition dataset exists."],
];

const fmt = (v, d = 1) =>
  v === null || v === undefined || !Number.isFinite(Number(v))
    ? "—"
    : Number(v).toFixed(d);

const shortUtc = (iso) =>
  iso ? String(iso).replace("T", " ").slice(0, 16) + " UTC" : "—";

function bboxToLeaflet(b) {
  return [
    [b[1], b[0]],
    [b[3], b[2]],
  ];
}

function sameBbox(a, b) {
  if (!a || !b || a.length !== 4 || b.length !== 4) return false;
  return a.every((v, i) => Math.abs(v - b[i]) < 1e-4);
}

function makeInitialModeState(mode) {
  const isHist = mode === "historical";
  const bbox = isHist ? KELLY_FALLBACK_BBOX.slice() : MUDUMALAI_FALLBACK_BBOX.slice();
  return {
    bbox,
    bboxDraft: bbox.map((x) => x.toFixed(4)),
    geomInfo: null,
    cacheInfo: null,
    validationError: "",
    layerKey: "fwi_danger",
    horizonHours: 0,
    analysisDate: isHist ? KELLY_FALLBACK_PREFIRE_DATE : "",
    offlineOnly: false,
    busy: false,
    stage: "",
    error: "",
    result: null,
    layers: null,
    staleNotice: false,
    selectedCell: null,
  };
}

function formatRegionSubtitle(mode, geomInfo, bbox, analysisDate) {
  const modeTag = mode === "historical" ? "Historical replay" : "Current conditions";
  if (!bbox) return `${modeTag} · No region selected`;
  if (sameBbox(bbox, KELLY_FALLBACK_BBOX) || geomInfo?.is_default_kelly) {
    return `${modeTag} · Kelly Fire${analysisDate ? ` · ${analysisDate} (12:00 LST)` : ""} · CFFDRS/FWI v3`;
  }
  if (sameBbox(bbox, MUDUMALAI_FALLBACK_BBOX) || geomInfo?.is_default_mudumalai) {
    return `${modeTag} · Mudumalai (proposed BBOX)${analysisDate ? ` · ${analysisDate}` : ""} · CFFDRS/FWI v3`;
  }
  const lat = (bbox[1] + bbox[3]) / 2;
  const lon = (bbox[0] + bbox[2]) / 2;
  return `${modeTag} · Custom (${Math.abs(lat).toFixed(3)}°${lat >= 0 ? "N" : "S"}, ${Math.abs(lon).toFixed(3)}°${lon >= 0 ? "E" : "W"})${analysisDate ? ` · ${analysisDate}` : ""} · CFFDRS/FWI v3`;
}

function makeHandleIcon(cls, text = "") {
  return L.divIcon({
    className: "pg-handle " + cls,
    html: text ? `<span>${text}</span>` : "",
    iconSize: cls.includes("move") ? [20, 20] : [12, 12],
    iconAnchor: cls.includes("move") ? [10, 10] : [6, 6],
  });
}

function validStatusLabel(status) {
  if (status === "forecast_future") return "Forecast (future valid time)";
  if (status === "historical_reanalysis") return "Retrospective ERA5 reanalysis";
  if (status === "elapsed_model_estimate") return "Latest 12:00 LST model estimate";
  return "12:00 LST assessment";
}

export default function PreventRegion({
  online,
  runSignal,
  requestedMode,
  onModeConsumed,
  onStatusChange,
  onContinueToSatellite,
  onResultChange,
}) {
  const mapDivRef = useRef(null);
  const mapShellRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const rectRef = useRef(null);
  const overlayRef = useRef(null);
  const boundaryGroupRef = useRef(null);
  const cellRectRef = useRef(null);
  const handlesRef = useRef([]);
  const drawStartRef = useRef(null);
  const dragRectRef = useRef(null);
  const drawingRef = useRef(false);

  // Per-mode isolated async request tokens prevent stale responses crossing modes!
  const reqGenRef = useRef({ current: 0, historical: 0 });
  const valGenRef = useRef({ current: 0, historical: 0 });
  const modeRef = useRef(requestedMode === "historical" ? "historical" : "current");

  const [mode, setMode] = useState(requestedMode === "historical" ? "historical" : "current");
  const [modeStates, setModeStates] = useState(() => ({
    current: makeInitialModeState("current"),
    historical: makeInitialModeState("historical"),
  }));
  const statesRef = useRef(modeStates);
  statesRef.current = modeStates;
  modeRef.current = mode;

  // Shared UI preferences (not scientific state)
  const [compatMatrix, setCompatMatrix] = useState([]);
  const [unifiedScenario, setUnifiedScenario] = useState(null);
  const [mudumalaiPreset, setMudumalaiPreset] = useState(null);
  const [basemap, setBasemap] = useState("satellite");
  const [tileErrorCount, setTileErrorCount] = useState(0);
  const [drawing, setDrawing] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [overlayVisible, setOverlayVisible] = useState(true);
  const [showBboxBorder, setShowBboxBorder] = useState(true);
  const [showNativeBounds, setShowNativeBounds] = useState(true);
  const [showLegend, setShowLegend] = useState(true);
  const [opacity, setOpacity] = useState(0.76);
  const [cursorLatLon, setCursorLatLon] = useState(null);
  const [sideTab, setSideTab] = useState("summary");
  const [showAllClasses, setShowAllClasses] = useState(false);
  const [showMethodology, setShowMethodology] = useState(false);
  const [activeTip, setActiveTip] = useState(null);

  drawingRef.current = drawing;

  // Update a specific mode's state bucket atomically
  const patchMode = (targetMode, patch) => {
    setModeStates((prev) => {
      const cur = prev[targetMode];
      const next = typeof patch === "function" ? patch(cur) : { ...cur, ...patch };
      return { ...prev, [targetMode]: next };
    });
  };

  // Honor external mode launch from Mission Control
  useEffect(() => {
    if (!requestedMode) return;
    if (requestedMode === "current" || requestedMode === "historical") {
      setMode(requestedMode);
      const targetBbox = statesRef.current[requestedMode].bbox;
      if (targetBbox && mapRef.current) {
        mapRef.current.stop();
        mapRef.current.fitBounds(bboxToLeaflet(targetBbox), { padding: [28, 28], animate: false });
      }
      setDrawing(false);
    }
    onModeConsumed?.();
  }, [requestedMode, onModeConsumed]);

  // Active mode derived view
  const ms = modeStates[mode];
  const {
    bbox,
    bboxDraft,
    geomInfo,
    cacheInfo,
    validationError,
    layerKey,
    horizonHours,
    analysisDate,
    offlineOnly,
    busy,
    stage,
    error,
    result,
    layers,
    staleNotice,
    selectedCell,
  } = ms;

  const isKellyRegion = useMemo(() => {
    if (!bbox) return false;
    const kb = unifiedScenario?.bbox_wgs84 || KELLY_FALLBACK_BBOX;
    return geomInfo?.is_default_kelly ?? sameBbox(bbox, kb);
  }, [bbox, geomInfo, unifiedScenario]);

  const isMudumalaiRegion = useMemo(() => {
    if (!bbox) return false;
    const mb = mudumalaiPreset?.bbox_wgs84 || MUDUMALAI_FALLBACK_BBOX;
    return geomInfo?.is_default_mudumalai ?? sameBbox(bbox, mb);
  }, [bbox, geomInfo, mudumalaiPreset]);

  const regionSubtitle = useMemo(
    () => formatRegionSubtitle(mode, geomInfo, bbox, analysisDate),
    [mode, geomInfo, bbox, analysisDate]
  );

  const freshnessLabel = useMemo(() => {
    if (result) {
      if (result.is_stale_forecast) return `Stale cache (${fmt(result.weather_cache_age_hours, 1)}h)`;
      if (result.analysis_mode === "historical_reanalysis") return "Retrospective ERA5";
      if ((result.forecast_horizon_hours ?? 0) > 0) return `Forecast (+${result.forecast_horizon_hours}h)`;
      if (result.data_origin === "cached_real_data") return "Cached real data";
      return "Live conditions";
    }
    if (mode === "historical") return "Historical replay ready";
    if (cacheInfo?.cached) return cacheInfo.is_stale_forecast ? "Stale cache" : "Cache ready";
    return "Ready";
  }, [result, mode, cacheInfo]);

  useEffect(() => {
    onStatusChange?.({
      mode,
      busy,
      stage,
      hasBbox: !!bbox,
      subtitle: regionSubtitle,
      freshness: freshnessLabel,
      isStale: !!result?.is_stale_forecast,
    });
  }, [mode, busy, stage, bbox, regionSubtitle, freshnessLabel, result, onStatusChange]);

  // Apply BBOX strictly within targetMode
  const applyBbox = (targetMode, next, { clearOverlay = true } = {}) => {
    valGenRef.current[targetMode] += 1;
    if (!next) {
      patchMode(targetMode, (cur) => ({
        ...cur,
        bbox: null,
        geomInfo: null,
        validationError: `No region selected. Draw a bounding box or restore ${targetMode === "historical" ? "Kelly Fire" : "Mudumalai"}.`,
        ...(clearOverlay ? { result: null, layers: null, selectedCell: null, staleNotice: false } : {}),
      }));
      return;
    }
    const rounded = next.map((x) => Number(x.toFixed(6)));
    patchMode(targetMode, (cur) => ({
      ...cur,
      bbox: rounded,
      bboxDraft: rounded.map((x) => x.toFixed(4)),
      error: "",
      ...(clearOverlay && cur.result
        ? { result: null, layers: null, selectedCell: null, staleNotice: true }
        : {}),
    }));
  };

  // Load default metadata once from backend (without overwriting user selections!)
  useEffect(() => {
    if (!online) return;
    let active = true;
    api("prevent/region/default")
      .then((d) => {
        if (!active) return;
        setCompatMatrix(d.feature_compatibility || []);
        if (d.unified_scenario) setUnifiedScenario(d.unified_scenario);
        if (d.mudumalai_preset) {
          setMudumalaiPreset(d.mudumalai_preset);
          patchMode("current", (cur) =>
            cur.cacheInfo ? cur : { ...cur, cacheInfo: d.mudumalai_preset.cache }
          );
        }
        patchMode("historical", (cur) =>
          cur.cacheInfo ? cur : { ...cur, cacheInfo: d.cache }
        );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [online]);

  // Validate active mode's BBOX (scoped by mode + gen counter)
  useEffect(() => {
    if (!online || !bbox) return;
    const targetMode = mode;
    const gen = ++valGenRef.current[targetMode];
    api("prevent/region/validate", { bbox, grid_size: 64 })
      .then((d) => {
        if (valGenRef.current[targetMode] !== gen) return;
        patchMode(targetMode, {
          geomInfo: d.geometry,
          cacheInfo: d.cache,
          validationError: "",
        });
      })
      .catch((e) => {
        if (valGenRef.current[targetMode] !== gen) return;
        patchMode(targetMode, {
          geomInfo: null,
          validationError: e.message,
        });
      });
  }, [online, mode, bbox?.[0], bbox?.[1], bbox?.[2], bbox?.[3]]);

  // Fit map cleanly whenever switching between Current and Historical modes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const curBbox = statesRef.current[mode].bbox;
    if (curBbox) {
      map.stop();
      map.fitBounds(bboxToLeaflet(curBbox), { padding: [28, 28], animate: false });
    }
    setDrawing(false);
    setMenuOpen(false);
    setActiveTip(null);
  }, [mode]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapDivRef.current || mapRef.current) return;
    const initBbox = statesRef.current[modeRef.current].bbox || MUDUMALAI_FALLBACK_BBOX;
    const initCenter = modeRef.current === "historical" ? KELLY_FALLBACK_CENTER : MUDUMALAI_FALLBACK_CENTER;
    const map = L.map(mapDivRef.current, {
      center: initCenter,
      zoom: 12,
      zoomControl: false,
      attributionControl: true,
    });
    L.control.scale({ metric: true, imperial: false, position: "bottomright" }).addTo(map);
    map.fitBounds(bboxToLeaflet(initBbox), { padding: [28, 28], animate: false });
    mapRef.current = map;
    boundaryGroupRef.current = L.layerGroup().addTo(map);

    const ro = new ResizeObserver(() => {
      if (mapRef.current === map) map.invalidateSize({ animate: false });
    });
    if (mapShellRef.current) ro.observe(mapShellRef.current);

    map.on("mousemove", (e) => {
      setCursorLatLon([e.latlng.lat, e.latlng.lng]);
      if (drawingRef.current && drawStartRef.current) {
        const s = drawStartRef.current;
        const b = [
          Math.min(s.lng, e.latlng.lng),
          Math.min(s.lat, e.latlng.lat),
          Math.max(s.lng, e.latlng.lng),
          Math.max(s.lat, e.latlng.lat),
        ];
        if (dragRectRef.current) dragRectRef.current.setBounds(bboxToLeaflet(b));
        else
          dragRectRef.current = L.rectangle(bboxToLeaflet(b), {
            color: "#6ae7d6",
            weight: 2,
            dashArray: "5 4",
            fillOpacity: 0.14,
          }).addTo(map);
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
      if (Math.abs(next[2] - next[0]) > 0.0005 && Math.abs(next[3] - next[1]) > 0.0005) {
        applyBbox(modeRef.current, next, { clearOverlay: true });
      }
    });

    map.on("click", (e) => {
      if (drawingRef.current) return;
      const activeMode = modeRef.current;
      const res = statesRef.current[activeMode].result;
      if (!res) return;
      const [west, south, east, north] = res.geometry.bbox_wgs84;
      const { lat, lng } = e.latlng;
      if (lng < west || lng > east || lat < south || lat > north) return;
      const H = res.geometry.grid_height;
      const W = res.geometry.grid_width;
      const row = Math.min(H - 1, Math.max(0, Math.floor(((north - lat) / (north - south)) * H)));
      const col = Math.min(W - 1, Math.max(0, Math.floor(((lng - west) / (east - west)) * W)));
      const cSouth = north - ((row + 1) / H) * (north - south);
      const cNorth = north - (row / H) * (north - south);
      const cWest = west + (col / W) * (east - west);
      const cEast = west + ((col + 1) / W) * (east - west);
      patchMode(activeMode, {
        selectedCell: {
          row,
          col,
          lat: (cSouth + cNorth) / 2,
          lon: (cWest + cEast) / 2,
          bounds: [
            [cSouth, cWest],
            [cNorth, cEast],
          ],
        },
      });
    });

    const onEsc = (ev) => {
      if (ev.key === "Escape") {
        setExpanded(false);
        setDrawing(false);
        setMenuOpen(false);
        setActiveTip(null);
      }
    };
    window.addEventListener("keydown", onEsc);
    return () => {
      ro.disconnect();
      window.removeEventListener("keydown", onEsc);
      map.stop();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const raf = requestAnimationFrame(() => {
      if (mapRef.current !== map) return;
      map.invalidateSize({ animate: false });
      const b = statesRef.current[modeRef.current].bbox;
      if (b) map.fitBounds(bboxToLeaflet(b), { padding: [28, 28], animate: false });
    });
    return () => cancelAnimationFrame(raf);
  }, [expanded]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    setTileErrorCount(0);
    if (tileRef.current) {
      map.removeLayer(tileRef.current);
      tileRef.current = null;
    }
    const spec = BASEMAPS[basemap] || BASEMAPS.offline;
    if (spec.url) {
      const layer = L.tileLayer(spec.url, {
        attribution: spec.attribution,
        maxZoom: spec.maxZoom,
      });
      layer.on("tileerror", () => setTileErrorCount((n) => n + 1));
      layer.addTo(map);
      tileRef.current = layer;
    }
  }, [basemap]);

  // Draw editable BBOX rectangle + handles
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (rectRef.current) {
      map.removeLayer(rectRef.current);
      rectRef.current = null;
    }
    for (const h of handlesRef.current) map.removeLayer(h);
    handlesRef.current = [];
    if (!bbox || !showBboxBorder) return;

    const [west, south, east, north] = bbox;
    const rect = L.rectangle(bboxToLeaflet(bbox), {
      color: "#ff804a",
      weight: 2,
      dashArray: result ? undefined : "6 4",
      fillColor: "#ff804a",
      fillOpacity: result ? 0.02 : 0.08,
      interactive: false,
    }).addTo(map);
    rectRef.current = rect;

    for (const [id, lat, lng] of [
      ["nw", north, west],
      ["ne", north, east],
      ["sw", south, west],
      ["se", south, east],
    ]) {
      const m = L.marker([lat, lng], {
        draggable: true,
        icon: makeHandleIcon("pg-corner"),
        title: `Drag to resize (${id.toUpperCase()})`,
      }).addTo(map);
      m.on("drag", (ev) => {
        const p = ev.target.getLatLng();
        let [w, s, e, n] = statesRef.current[modeRef.current].bbox;
        if (id.includes("w")) w = p.lng;
        if (id.includes("e")) e = p.lng;
        if (id.includes("s")) s = p.lat;
        if (id.includes("n")) n = p.lat;
        rect.setBounds([
          [Math.min(s, n), Math.min(w, e)],
          [Math.max(s, n), Math.max(w, e)],
        ]);
      });
      m.on("dragend", (ev) => {
        const p = ev.target.getLatLng();
        let [w, s, e, n] = statesRef.current[modeRef.current].bbox;
        if (id.includes("w")) w = p.lng;
        if (id.includes("e")) e = p.lng;
        if (id.includes("s")) s = p.lat;
        if (id.includes("n")) n = p.lat;
        applyBbox(modeRef.current, [Math.min(w, e), Math.min(s, n), Math.max(w, e), Math.max(s, n)]);
      });
      handlesRef.current.push(m);
    }

    const moveM = L.marker([(south + north) / 2, (west + east) / 2], {
      draggable: true,
      icon: makeHandleIcon("pg-move", "✥"),
      title: "Drag to move bounding box",
    }).addTo(map);
    moveM.on("dragstart", () => {
      moveM._origBbox = statesRef.current[modeRef.current].bbox.slice();
      moveM._origCenter = moveM.getLatLng();
    });
    moveM.on("drag", (ev) => {
      const p = ev.target.getLatLng();
      const dLat = p.lat - moveM._origCenter.lat;
      const dLng = p.lng - moveM._origCenter.lng;
      const [w, s, e, n] = moveM._origBbox;
      rect.setBounds([
        [s + dLat, w + dLng],
        [n + dLat, e + dLng],
      ]);
    });
    moveM.on("dragend", (ev) => {
      const p = ev.target.getLatLng();
      const dLat = p.lat - moveM._origCenter.lat;
      const dLng = p.lng - moveM._origCenter.lng;
      const [w, s, e, n] = moveM._origBbox;
      applyBbox(modeRef.current, [w + dLng, s + dLat, e + dLng, n + dLat]);
    });
    handlesRef.current.push(moveM);
  }, [mode, bbox, !!result, showBboxBorder]);

  // Render active mode's PNG raster overlay (never leaks across modes!)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (overlayRef.current) {
      map.removeLayer(overlayRef.current);
      overlayRef.current = null;
    }
    if (!layers || !overlayVisible) return;
    const raster = layers.rasters?.[layerKey] || layers.rasters?.fwi_danger;
    if (!raster?.url) return;
    overlayRef.current = L.imageOverlay(raster.url, layers.bounds_wgs84, {
      opacity,
      className: "pg-raster-overlay",
      interactive: false,
    }).addTo(map);
  }, [mode, layers, layerKey, overlayVisible, opacity]);

  useEffect(() => {
    const grp = boundaryGroupRef.current;
    if (!grp) return;
    grp.clearLayers();
    if (!showNativeBounds || !layers?.native_weather_boundaries?.length) return;
    for (const seg of layers.native_weather_boundaries) {
      L.polyline(seg, {
        color: "#ffffff",
        weight: 1.5,
        dashArray: "4 4",
        opacity: 0.72,
        interactive: false,
      }).addTo(grp);
    }
  }, [mode, layers, showNativeBounds]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (cellRectRef.current) {
      map.removeLayer(cellRectRef.current);
      cellRectRef.current = null;
    }
    if (!selectedCell) return;
    cellRectRef.current = L.rectangle(selectedCell.bounds, {
      color: "#ffffff",
      weight: 2,
      fillOpacity: 0,
      interactive: false,
    }).addTo(map);
  }, [mode, selectedCell]);

  // Mode-scoped execution — writes strictly into targetMode's isolated state bucket!
  async function runAnalysis(overrideHorizon = null, overrideDate = null) {
    const targetMode = modeRef.current;
    const cur = statesRef.current[targetMode];
    if (!online) {
      patchMode(targetMode, {
        error: "Local backend is required to execute PREVENT v3 on a geographical BBOX.",
      });
      return;
    }
    if (!cur.bbox) {
      patchMode(targetMode, { error: "Select or draw a bounding box first." });
      return;
    }
    if (cur.validationError) {
      patchMode(targetMode, { error: cur.validationError });
      return;
    }
    if (targetMode === "historical" && !(overrideDate ?? cur.analysisDate)) {
      patchMode(targetMode, { error: "Select a historical target date in Historical replay mode." });
      return;
    }

    const reqDate =
      targetMode === "historical"
        ? (overrideDate !== null ? overrideDate : cur.analysisDate).trim()
        : null;
    const reqHorizon =
      targetMode === "historical"
        ? 0
        : overrideHorizon !== null
          ? overrideHorizon
          : cur.horizonHours;

    const gen = ++reqGenRef.current[targetMode];
    patchMode(targetMode, {
      busy: true,
      error: "",
      staleNotice: false,
      selectedCell: null,
      stage: "validating",
      ...(reqDate !== null ? { analysisDate: reqDate } : {}),
      horizonHours: reqHorizon,
    });

    try {
      const job = await api("prevent/region/analyze", {
        bbox: cur.bbox,
        grid_size: 64,
        horizon_hours: reqHorizon,
        analysis_date: reqDate || null,
        spinup_days: 120,
        include_sentinel_context: !cur.offlineOnly,
        include_legacy_relative: true,
        force_recompute_inference: cur.offlineOnly,
        offline_only: cur.offlineOnly,
      });
      const jobId = job.job_id;
      while (reqGenRef.current[targetMode] === gen) {
        await new Promise((r) => setTimeout(r, 380));
        if (reqGenRef.current[targetMode] !== gen) return;
        const st = await api(`prevent/region/jobs/${jobId}`);
        if (reqGenRef.current[targetMode] !== gen) return;
        patchMode(targetMode, { stage: st.stage || st.status });
        if (st.status === "succeeded") {
          const [res, lay] = await Promise.all([
            api(`prevent/region/results/${st.analysis_id}`),
            api(`prevent/region/results/${st.analysis_id}/layers`),
          ]);
          if (reqGenRef.current[targetMode] !== gen) return;
          patchMode(targetMode, (prev) => ({
            ...prev,
            result: res,
            layers: lay,
            horizonHours: res.forecast_horizon_hours ?? 0,
            layerKey: lay.rasters?.[prev.layerKey] ? prev.layerKey : "fwi_danger",
            cacheInfo: { cached: true, cached_at_utc: res.analysis_timestamp_utc },
            stage: "succeeded",
            busy: false,
          }));
          onResultChange?.({
            mode: targetMode,
            isKelly: !!res.geometry?.is_default_kelly || sameBbox(res.geometry?.bbox_wgs84, KELLY_FALLBACK_BBOX),
            isMudumalai: !!res.geometry?.is_default_mudumalai || sameBbox(res.geometry?.bbox_wgs84, MUDUMALAI_FALLBACK_BBOX),
            region_label:
              sameBbox(res.geometry?.bbox_wgs84, KELLY_FALLBACK_BBOX)
                ? "Kelly Fire (CA, USA)"
                : sameBbox(res.geometry?.bbox_wgs84, MUDUMALAI_FALLBACK_BBOX)
                  ? "Mudumalai (proposed BBOX, India)"
                  : "Custom BBOX",
            analysis_id: res.analysis_id,
            analysis_date: res.analysis_date_local,
            valid_time_utc: res.weather_summary?.observation_timestamp_utc,
            horizon_hours: res.forecast_horizon_hours ?? 0,
            fwi: res.raw_fwi_indices?.fwi_mean ?? res.raw_fwi_indices?.fwi,
            fwi_class_label:
              (res.raw_fwi_indices?.distinct_severity_classes || 0) > 1
                ? "Mixed classes"
                : res.raw_fwi_indices?.fwi_class_label || "—",
            data_origin: res.weather_summary?.day_data_origin || res.data_origin,
            analysis_mode: res.analysis_mode,
          });
          if (overrideHorizon === null && modeRef.current === targetMode && mapRef.current) {
            mapRef.current.fitBounds(lay.bounds_wgs84, { padding: [28, 28], animate: false });
          }
          break;
        }
        if (st.status === "failed") {
          throw new Error(st.error?.message || "PREVENT v3 regional analysis failed.");
        }
      }
    } catch (e) {
      if (reqGenRef.current[targetMode] === gen) {
        patchMode(targetMode, { error: e.message, stage: "failed", busy: false });
      }
    }
  }

  const prevSignal = useRef(runSignal);
  useEffect(() => {
    if (runSignal !== prevSignal.current) {
      prevSignal.current = runSignal;
      runAnalysis();
    }
  }, [runSignal]);

  const handleCancelJob = () => {
    reqGenRef.current[mode] += 1;
    patchMode(mode, { busy: false, stage: "" });
  };

  const resetCurrentDefault = () => {
    const mb = mudumalaiPreset?.bbox_wgs84 || MUDUMALAI_FALLBACK_BBOX;
    patchMode("current", { analysisDate: "", horizonHours: 0, offlineOnly: false });
    applyBbox("current", mb, { clearOverlay: true });
    if (modeRef.current === "current") {
      mapRef.current?.fitBounds(bboxToLeaflet(mb), { padding: [28, 28], animate: false });
    }
  };

  const resetHistoricalKelly = (dateStr = null) => {
    const kb = unifiedScenario?.bbox_wgs84 || KELLY_FALLBACK_BBOX;
    const kd = dateStr || unifiedScenario?.prevent_prefire_date || KELLY_FALLBACK_PREFIRE_DATE;
    patchMode("historical", { analysisDate: kd, horizonHours: 0 });
    applyBbox("historical", kb, { clearOverlay: true });
    if (modeRef.current === "historical") {
      mapRef.current?.fitBounds(bboxToLeaflet(kb), { padding: [28, 28], animate: false });
    }
  };

  const handleContinueToSatellite = () => {
    if (!bbox) return;
    if (mode === "historical" && isKellyRegion) {
      onContinueToSatellite?.({
        bbox: bbox.slice(),
        isHistoricalReplay: true,
        scenarioId: unifiedScenario?.scenario_id || "kelly_fire_smith_river_2023",
        assessmentDate: analysisDate || unifiedScenario?.prevent_prefire_date || KELLY_FALLBACK_PREFIRE_DATE,
        prefireValidTimeUtc:
          result?.weather_summary?.observation_timestamp_utc ||
          unifiedScenario?.prevent_prefire_valid_time_utc ||
          "2023-08-14T20:00:00Z",
        satelliteObservationDate: unifiedScenario?.satellite_observation_date || "2023-08-15",
        satelliteProductId: unifiedScenario?.satellite_product_id || "S2B_10TDM_20230815_0_L2A",
        satelliteAcquisitionUtc:
          unifiedScenario?.satellite_acquisition_utc || "2023-08-15T19:13:02.783000Z",
      });
      return;
    }
    if (mode === "historical") {
      // Arbitrary historical BBOX: transfer BBOX + explicit historical date only (never assume future fire!)
      onContinueToSatellite?.({
        bbox: bbox.slice(),
        isHistoricalReplay: false,
        searchDate: analysisDate || null,
      });
      return;
    }
    // Current conditions mode: transfer BBOX only and search latest suitable Sentinel-2 scene up to today
    onContinueToSatellite?.({
      bbox: bbox.slice(),
      isHistoricalReplay: false,
      searchLatest: true,
    });
  };

  const cellInfo = useMemo(() => {
    if (!selectedCell || !result?.cells) return null;
    const { row, col, lat, lon } = selectedCell;
    const c = result.cells;
    const wcCode = c.worldcover_class?.[row]?.[col];
    const fwiCls = c.fwi_class?.[row]?.[col] ?? 0;
    const lsCls = c.landscape_class?.[row]?.[col] ?? 0;
    const legCls = c.legacy_risk_class?.[row]?.[col] ?? 0;
    const ncId = c.native_cell_index?.[row]?.[col];
    const nativeMeta =
      ncId !== undefined && result.native_cells?.[ncId] ? result.native_cells[ncId] : null;
    return {
      id: `R${row}C${col}`,
      lat,
      lon,
      fwi: c.fwi?.[row]?.[col],
      fwiBand: EFFIS_INDEX_NAME[fwiCls] || "Unavailable",
      ffmc: c.ffmc?.[row]?.[col],
      dmc: c.dmc?.[row]?.[col],
      dc: c.dc?.[row]?.[col],
      isi: c.isi?.[row]?.[col],
      bui: c.bui?.[row]?.[col],
      dfmc: c.dfmc_pct?.[row]?.[col],
      wcLabel: result.worldcover_labels?.[String(wcCode)] || `Class ${wcCode}`,
      landscapeLabel: result.landscape_class_labels?.[String(lsCls)] || "Unknown",
      slope: c.slope_deg?.[row]?.[col],
      ndmi: c.ndmi?.[row]?.[col],
      legacyBand: LEGACY_INDEX_NAME[legCls] || "N/A",
      nativeMeta,
    };
  }, [selectedCell, result]);

  const wx = result?.weather_summary;
  const fwiInfo = result?.raw_fwi_indices;
  const lsSum = result?.landscape_summary;
  const resMeta = result?.resolution_metadata;
  const activeRaster = layers?.rasters?.[layerKey] || layers?.rasters?.fwi_danger;
  const isLegacyView = layerKey === "legacy_relative";
  const horizonAvail = result?.horizon_availability;

  const hasMultipleClasses = (fwiInfo?.distinct_severity_classes || 0) > 1;
  const primaryFwiValue = fwiInfo?.fwi_mean ?? fwiInfo?.fwi;
  const primaryFwiClassLabel = !result
    ? "—"
    : hasMultipleClasses
      ? "Mixed classes"
      : fwiInfo?.fwi_class_label || "—";

  const activeBandRows = useMemo(() => {
    if (!result) return [];
    if (isLegacyView) {
      const totalLeg = Object.entries(result.legacy_relative_counts || {})
        .filter(([k]) => k !== "invalid")
        .reduce((acc, [, v]) => acc + v, 0);
      return LEGACY_BAND_META.map(([key, label, range, color]) => {
        const cnt = result.legacy_relative_counts?.[key] ?? 0;
        const area = result.legacy_relative_areas_km2?.[key] ?? 0;
        return { key, label, range, color, cnt, area, pct: totalLeg ? (100 * cnt) / totalLeg : 0 };
      });
    }
    return EFFIS_BAND_META.map(([key, label, range, color]) => {
      const cnt = result.severity_class_counts?.[key] ?? 0;
      const area = result.severity_class_areas_km2?.[key] ?? 0;
      return {
        key,
        label,
        range,
        color,
        cnt,
        area,
        pct: result.valid_cell_count ? (100 * cnt) / result.valid_cell_count : 0,
      };
    });
  }, [result, isLegacyView]);

  const visibleBandRows = showAllClasses
    ? activeBandRows
    : activeBandRows.filter((r) => r.cnt > 0);

  return (
    <div className="pg-v3-page">
      {/* Dual-mode segmented bar (mirrors REACT Historical / Satellite selector) */}
      <div className="pg-mode-row">
        <div className="rf-mode-bar" role="tablist" aria-label="PREVENT assessment mode">
          <button
            role="tab"
            data-testid="pg-mode-current"
            aria-selected={mode === "current"}
            className={mode === "current" ? "active" : ""}
            onClick={() => setMode("current")}
          >
            <Clock3 size={14} /> Current conditions
          </button>
          <button
            role="tab"
            data-testid="pg-mode-historical"
            aria-selected={mode === "historical"}
            className={mode === "historical" ? "active" : ""}
            onClick={() => setMode("historical")}
          >
            <History size={14} /> Historical replay
          </button>
        </div>

        {mode === "historical" && (
          <div className="pg-hist-dates" aria-label="Kelly Fire pre-fire dates">
            {KELLY_PREFIRE_DATES.map((d) => (
              <button
                key={d.date}
                type="button"
                className={analysisDate === d.date && isKellyRegion ? "active" : ""}
                disabled={busy}
                onClick={() => resetHistoricalKelly(d.date)}
              >
                {d.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* B. Compact 4-card Summary Strip */}
      <section className="pg-strip" aria-label="Current fire-weather summary">
        <article className="pg-kpi accent">
          <small>
            <Flame size={14} /> Fire weather (mean FWI)
          </small>
          <strong>
            {result ? fmt(primaryFwiValue, 2) : "—"}{" "}
            <em className="pg-kpi-sev">{primaryFwiClassLabel}</em>
          </strong>
          <span className="pg-kpi-sub">
            {result
              ? fwiInfo?.fwi_max !== fwiInfo?.fwi_min
                ? `Range ${fmt(fwiInfo.fwi_min, 1)}–${fmt(fwiInfo.fwi_max, 1)} · 12:00 LST`
                : `Center cell · 12:00 LST`
              : mode === "historical"
                ? `Awaiting ${analysisDate || "historical"} run`
                : "Awaiting current-day run"}
          </span>
        </article>
        <article className="pg-kpi">
          <small>
            <Thermometer size={14} className="red" /> Temperature
          </small>
          <strong>
            {wx ? fmt(wx.temperature_c_mean, 1) : "—"} <em>°C</em>
          </strong>
          <span className="pg-kpi-sub">
            {wx ? shortUtc(wx.observation_timestamp_utc) : "12:00 LST model"}
          </span>
        </article>
        <article className="pg-kpi">
          <small>
            <Droplets size={14} className="teal" /> Humidity
          </small>
          <strong>
            {wx ? fmt(wx.relative_humidity_pct_mean, 0) : "—"} <em>%</em>
          </strong>
          <span className="pg-kpi-sub">
            {fwiInfo ? `DFMC est. ${fmt(fwiInfo.dfmc_pct, 1)}%` : "Relative humidity"}
          </span>
        </article>
        <article className="pg-kpi">
          <small>
            <Wind size={14} className="blue" /> Wind speed
          </small>
          <strong>
            {wx ? fmt(wx.wind_speed_kmh_mean, 1) : "—"} <em>km/h</em>
          </strong>
          <span className="pg-kpi-sub">
            {wx ? `From ${fmt(wx.wind_dir_from_deg_mean, 0)}° · 10 m` : "10 m wind"}
          </span>
        </article>
      </section>

      {/* C. Viewport-Bounded Main Geographical Workspace */}
      <div className="pg-workspace">
        <article className="mapCard pg-map-card">
          <div className="pg-top-bar">
            <select
              className="pg-layer-select"
              aria-label="Analysis layer"
              value={layerKey}
              onChange={(e) => {
                patchMode(mode, { layerKey: e.target.value });
                setOverlayVisible(true);
              }}
            >
              {PRIMARY_LAYERS.map((ly) => {
                const avail = !layers || !!layers.rasters?.[ly.key];
                return (
                  <option key={ly.key} value={ly.key} disabled={!avail}>
                    {ly.label}
                    {!avail ? " (unavailable)" : ""}
                  </option>
                );
              })}
            </select>

            <div className="tabs pg-horizon-tabs" role="group" aria-label="Forecast horizon">
              {HORIZONS.map((h) => {
                const avail =
                  mode === "historical"
                    ? h.hours === 0
                    : horizonAvail
                      ? !!horizonAvail[String(h.hours)]?.available
                      : true;
                const reason =
                  mode === "historical" && h.hours > 0
                    ? "Disabled in Historical replay to preserve strict temporal causality."
                    : horizonAvail?.[String(h.hours)]?.reason || "Unavailable";
                return (
                  <button
                    key={h.hours}
                    className={horizonHours === h.hours ? "active" : ""}
                    disabled={busy || !avail}
                    title={avail ? `${h.label} (${h.hours === 0 ? "12:00 LST" : "operational forecast"})` : reason}
                    onClick={() => {
                      patchMode(mode, { horizonHours: h.hours });
                      if (result && h.hours !== result.forecast_horizon_hours) {
                        runAnalysis(h.hours);
                      }
                    }}
                  >
                    {h.label}
                  </button>
                );
              })}
            </div>

            <div className="tabs pg-basemap-tabs" role="group" aria-label="Basemap style">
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
            ref={mapShellRef}
            className={"map pg-map-shell " + (expanded ? "expanded" : "")}
          >
            <div
              ref={mapDivRef}
              className={"pg-leaflet-v3 " + (drawing ? "drawing" : "")}
            />

            <div className="layer pg-toolbar-left">
              <button
                className={drawing ? "active-btn" : ""}
                onClick={() => setDrawing(!drawing)}
                title="Click and drag on map to draw custom BBOX"
              >
                <SquareDashedMousePointer size={14} />
                {drawing ? "Cancel" : "Draw BBOX"}
              </button>
              {mode === "current" ? (
                <button onClick={resetCurrentDefault} title="Reset to Mudumalai proposed BBOX">
                  <RotateCcw size={14} />
                  Mudumalai
                </button>
              ) : (
                <button onClick={() => resetHistoricalKelly()} title="Reset to Kelly Fire pre-fire historical replay">
                  <RotateCcw size={14} />
                  Kelly Fire
                </button>
              )}
              <button onClick={() => applyBbox(mode, null, { clearOverlay: true })} title="Clear BBOX">
                <Trash2 size={14} />
                Clear
              </button>
              <button onClick={() => setMenuOpen(!menuOpen)} title="Overlay display options">
                <Layers size={14} />
                Layers
              </button>
              {menuOpen && (
                <aside className="pg-layer-menu">
                  <label>
                    <input
                      type="checkbox"
                      checked={overlayVisible}
                      onChange={() => setOverlayVisible(!overlayVisible)}
                    />
                    Data overlay
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={showBboxBorder}
                      onChange={() => setShowBboxBorder(!showBboxBorder)}
                    />
                    BBOX boundary
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={showNativeBounds}
                      onChange={() => setShowNativeBounds(!showNativeBounds)}
                    />
                    Native weather cell edges
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={showLegend}
                      onChange={() => setShowLegend(!showLegend)}
                    />
                    Show legend
                  </label>
                  <label className="pg-opacity">
                    Opacity {Math.round(opacity * 100)}%
                    <input
                      type="range"
                      min="0.15"
                      max="1"
                      step="0.05"
                      value={opacity}
                      onChange={(e) => setOpacity(Number(e.target.value))}
                    />
                  </label>
                </aside>
              )}
            </div>

            <div className="controls">
              <button aria-label="Toggle full map" onClick={() => setExpanded(!expanded)}>
                {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
              </button>
              <div>
                <button aria-label="Zoom in" onClick={() => mapRef.current?.zoomIn()}>
                  <Plus size={16} />
                </button>
                <button aria-label="Zoom out" onClick={() => mapRef.current?.zoomOut()}>
                  <Minus size={16} />
                </button>
              </div>
              <button
                aria-label="Center map"
                onClick={() => {
                  if (bbox) mapRef.current?.fitBounds(bboxToLeaflet(bbox), { padding: [28, 28] });
                  else mapRef.current?.setView(mode === "historical" ? KELLY_FALLBACK_CENTER : MUDUMALAI_FALLBACK_CENTER, 12);
                }}
              >
                <LocateFixed size={16} />
              </button>
            </div>

            {tileErrorCount > 0 && basemap !== "offline" && (
              <div className="pg-tile-warn" role="status">
                <WifiOff size={13} /> Map tiles unavailable —{" "}
                <button onClick={() => setBasemap("offline")}>Switch to Grid</button>
              </div>
            )}

            {showLegend && activeRaster?.legend && overlayVisible && result && (
              <div className="pg-compact-legend" aria-label="Severity legend">
                <div className="pg-swatch-row">
                  {activeRaster.legend
                    .filter((item) => item.band !== "nodata" && item.band !== "invalid")
                    .slice()
                    .reverse()
                    .map((item) => (
                      <i key={item.band} style={{ background: item.color }} title={item.label} />
                    ))}
                </div>
                <span>
                  {isLegacyView
                    ? "Relative rank"
                    : layerKey === "landscape"
                      ? "Landscape"
                      : layerKey === "veg_moisture_ndmi"
                        ? "NDMI canopy"
                        : layerKey === "ffmc"
                          ? "FFMC severity"
                          : layerKey === "drought_dc"
                            ? "DC severity"
                            : layerKey === "isi"
                              ? "ISI severity"
                              : "FWI severity"}
                </span>
              </div>
            )}

            {!result && !busy && !error && (
              <div className="pg-empty-pill">
                <Info size={14} />
                {staleNotice
                  ? "BBOX changed — previous overlay cleared. Click Run risk analysis."
                  : bbox
                    ? mode === "historical"
                      ? `Historical replay (${analysisDate}) ready — click Run risk analysis.`
                      : `Current conditions (${isMudumalaiRegion ? "Mudumalai" : "selected BBOX"}) ready — click Run risk analysis.`
                    : `Draw a BBOX or click ${mode === "historical" ? "Kelly Fire" : "Mudumalai"}.`}
              </div>
            )}

            {busy && (
              <div className="pg-progress-pill" role="status">
                <Activity size={14} />
                <span>{STAGE_LABELS[stage] || "Processing…"}</span>
                <button onClick={handleCancelJob}>Cancel</button>
              </div>
            )}

            {cellInfo && (
              <div className="pg-cell-card" role="dialog" aria-label="Cell inspection">
                <div className="pg-cell-head">
                  <b>
                    {cellInfo.id} · {cellInfo.lat.toFixed(4)}°N, {cellInfo.lon.toFixed(4)}°E
                  </b>
                  <button
                    aria-label="Close cell details"
                    onClick={() => patchMode(mode, { selectedCell: null })}
                  >
                    <X size={14} />
                  </button>
                </div>
                <div className="pg-cell-grid">
                  <span>FWI / severity</span>
                  <b>{fmt(cellInfo.fwi, 2)} · {cellInfo.fwiBand}</b>
                  <span>FFMC / DFMC est.</span>
                  <b>{fmt(cellInfo.ffmc, 1)} / {fmt(cellInfo.dfmc, 1)}%</b>
                  <span>DMC / DC / ISI / BUI</span>
                  <b>{fmt(cellInfo.dmc, 0)} / {fmt(cellInfo.dc, 0)} / {fmt(cellInfo.isi, 1)} / {fmt(cellInfo.bui, 0)}</b>
                  <span>Native wx cell</span>
                  <b>
                    {cellInfo.nativeMeta
                      ? `#${cellInfo.nativeMeta.cell_id + 1} (${cellInfo.nativeMeta.snapped_lat.toFixed(2)}°, ${cellInfo.nativeMeta.snapped_lon.toFixed(2)}°)`
                      : "Single ~9–25 km"}
                  </b>
                  <span>Valid time</span>
                  <b>{shortUtc(wx?.observation_timestamp_utc)}</b>
                  <span>Landscape / slope</span>
                  <b>{cellInfo.wcLabel} · {fmt(cellInfo.slope, 1)}°</b>
                  <span>S2 NDMI (20 m)</span>
                  <b>{cellInfo.ndmi !== null && cellInfo.ndmi !== undefined ? fmt(cellInfo.ndmi, 3) : "Unavailable"}</b>
                </div>
              </div>
            )}

            {cursorLatLon && (
              <div className="pg-coords">
                {cursorLatLon[0].toFixed(4)}°N, {cursorLatLon[1].toFixed(4)}°E
              </div>
            )}
          </div>
        </article>

        {/* D. Compact Tabbed Analysis Details Panel */}
        <aside className="panel pg-side-panel" aria-label="Analysis details">
          <div className="pg-side-head">
            <h2>Analysis details</h2>
            <div className="pg-side-tabs" role="tablist">
              {[
                ["summary", "Summary"],
                ["indices", "Indices"],
                ["weather", "Weather"],
                ["region", "Region"],
              ].map(([id, lbl]) => (
                <button
                  key={id}
                  role="tab"
                  aria-selected={sideTab === id}
                  className={sideTab === id ? "active" : ""}
                  onClick={() => setSideTab(id)}
                >
                  {lbl}
                </button>
              ))}
            </div>
          </div>

          <div className="pg-side-body">
            {sideTab === "summary" && (
              <>
                <div className="pg-area-stat">
                  <small>Selected area</small>
                  <strong>{geomInfo ? `${fmt(geomInfo.area_km2, 2)} km²` : "—"}</strong>
                  <span>
                    {result
                      ? `${result.valid_cell_count} valid · ${result.invalid_cell_count} masked`
                      : geomInfo
                        ? `${geomInfo.grid_height}×${geomInfo.grid_width} display · ${fmt(geomInfo.resolution_x_m, 1)}×${fmt(geomInfo.resolution_y_m, 1)} m`
                        : "Select a BBOX"}
                  </span>
                </div>

                {result ? (
                  <>
                    <div className="pg-seg-bar" aria-label="Severity distribution bar">
                      {activeBandRows
                        .filter((r) => r.pct > 0)
                        .map((r) => (
                          <div
                            key={r.key}
                            style={{ width: r.pct + "%", background: r.color }}
                            title={`${r.label}: ${r.pct.toFixed(1)}% (${fmt(r.area, 2)} km²)`}
                          />
                        ))}
                    </div>

                    {visibleBandRows.map((r) => (
                      <div key={r.key} className="pg-sev-row">
                        <div className="pg-sev-label">
                          <span>
                            <i style={{ background: r.color }} />
                            {r.label} <small>({r.range})</small>
                          </span>
                          <b>{r.pct.toFixed(1)}% · {fmt(r.area, 2)} km²</b>
                        </div>
                        <div className="pg-sev-track">
                          <i style={{ width: r.pct + "%", background: r.color }} />
                        </div>
                      </div>
                    ))}

                    {activeBandRows.some((r) => r.cnt === 0) && (
                      <button className="pg-link-btn" onClick={() => setShowAllClasses(!showAllClasses)}>
                        {showAllClasses ? "Hide zero-count classes" : "Show all classes (incl. 0%)"}
                      </button>
                    )}

                    <div className="pg-meta-rows">
                      <div className="item">
                        Weather resolution{" "}
                        <b>~9–25 km ({resMeta?.distinct_native_weather_cells || 1} cell{(resMeta?.distinct_native_weather_cells || 1) === 1 ? "" : "s"})</b>
                      </div>
                      <div className="item">
                        Valid time <b>{shortUtc(wx?.observation_timestamp_utc)}</b>
                      </div>
                      <div className="item">
                        Source <b>{wx?.day_data_origin || result.data_origin}</b>
                      </div>
                      <div className="item">
                        Ignition prob. <b>Unavailable (null)</b>
                      </div>
                    </div>

                    <button className="pg-more-link" onClick={() => setSideTab("indices")}>
                      View all details <ChevronRight size={14} />
                    </button>
                  </>
                ) : (
                  <p className="bo-note">
                    Click <strong>Run risk analysis</strong> to compute CFFDRS/FWI
                    fire-weather severity and separate 10–30 m landscape descriptors.
                    PREVENT evaluates conditions favorable to wildfire occurrence and spread —
                    not guaranteed ignition.
                  </p>
                )}

                {bbox && onContinueToSatellite && (
                  <div className="rf-handover-box" style={{ marginTop: 10 }}>
                    <div className="rf-hb-text">
                      <b><Satellite size={14} /> Next stage · REACT</b>
                      <small>
                        {mode === "historical" && isKellyRegion
                          ? `Links shared Kelly BBOX & curated recorded S2 observation (2023-08-15). PREVENT (${analysisDate}) did not predict ignition timing.`
                          : mode === "historical"
                            ? `Transfers selected BBOX & date (${analysisDate}). No future wildfire assumed.`
                            : "Transfers current BBOX to search latest suitable Sentinel-2 imagery (no future date fabricated)."}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="primary rf-ho-btn"
                      onClick={handleContinueToSatellite}
                    >
                      Continue to satellite detection <ArrowRight size={14} />
                    </button>
                  </div>
                )}

                {(validationError || error) && (
                  <p role="alert" className="pg-alert">
                    <AlertTriangle size={14} /> {error || validationError}
                  </p>
                )}
              </>
            )}

            {sideTab === "indices" && (
              <>
                {result ? (
                  <>
                    <div className="pg-index-grid">
                      {[
                        ["FWI", fmt(fwiInfo?.fwi, 2), fwiInfo?.fwi_class_label || "—", "Center cell (12:00 LST)"],
                        ["FFMC", fmt(fwiInfo?.ffmc, 1), fwiInfo?.ffmc_class || "—", `${fmt(fwiInfo?.dfmc_pct, 1)}% DFMC est.`],
                        ["DMC", fmt(fwiInfo?.dmc, 1), fwiInfo?.dmc_class || "—", "Medium organic"],
                        ["DC", fmt(fwiInfo?.dc, 0), fwiInfo?.dc_class || "—", "Deep drought"],
                        ["ISI", fmt(fwiInfo?.isi, 2), fwiInfo?.isi_class || "—", "Spread potential"],
                        ["BUI", fmt(fwiInfo?.bui, 1), fwiInfo?.bui_class || "—", "Available fuel"],
                      ].map(([k, val, cls, sub]) => (
                        <div className="pg-index-chip" key={k}>
                          <small className="pg-chip-head">
                            {k}
                            <button
                              type="button"
                              className="pg-tip-btn"
                              aria-label={`Explain ${k}`}
                              onClick={() => setActiveTip(activeTip === k ? null : k)}
                            >
                              <HelpCircle size={11} />
                            </button>
                          </small>
                          <b>{val}</b>
                          <span>{cls}</span>
                          <span style={{ opacity: 0.7 }}>{sub}</span>
                        </div>
                      ))}
                    </div>

                    {activeTip && (
                      <div className="pg-tip-box">
                        <b>{activeTip}:</b> {GLOSSARY.find(([g]) => g === activeTip)?.[1]}
                      </div>
                    )}

                    <div className="pg-meta-rows">
                      <div className="item">
                        FWI aggregation <b>Mean {fmt(fwiInfo?.fwi_mean, 2)} · Max {fmt(fwiInfo?.fwi_max, 2)}</b>
                      </div>
                      <div className="item">
                        Center / min <b>{fmt(fwiInfo?.fwi, 2)} / {fmt(fwiInfo?.fwi_min, 2)}</b>
                      </div>
                      <div className="item">
                        Afternoon peak (diag.) <b>{fmt(fwiInfo?.diag_afternoon_peak_fwi, 2)}</b>
                      </div>
                      {lsSum && (
                        <div className="item">
                          Local landscape <b>{lsSum.burnable_pct}% burnable · {fmt(lsSum.slope_mean_deg, 1)}°</b>
                        </div>
                      )}
                    </div>
                  </>
                ) : (
                  <p className="bo-note">Run risk analysis to inspect individual CFFDRS indices.</p>
                )}
              </>
            )}

            {sideTab === "weather" && (
              <>
                {wx ? (
                  <div className="pg-meta-rows">
                    <div className="item">Status <b>{validStatusLabel(wx.valid_time_status)}</b></div>
                    <div className="item">Valid (12:00 LST) <b>{shortUtc(wx.observation_timestamp_utc)}</b></div>
                    <div className="item">Data retrieved <b>{shortUtc(wx.retrieved_utc)}</b></div>
                    <div className="item">Analysis computed <b>{shortUtc(result.analysis_timestamp_utc)}</b></div>
                    <div className="item">Upstream issuance <b>Not supplied</b></div>
                    <div className="item">Source origin <b>{wx.day_data_origin}</b></div>
                    <div className="item">
                      Temp / RH / VPD <b>{fmt(wx.temperature_c_mean, 1)}°C · {fmt(wx.relative_humidity_pct_mean, 0)}% · {fmt(wx.vpd_kpa, 2)} kPa</b>
                    </div>
                    <div className="item">
                      Wind / 24h rain <b>{fmt(wx.wind_speed_kmh_mean, 1)} km/h ({fmt(wx.wind_dir_from_deg_mean, 0)}°) · {fmt(wx.precipitation_24h_mm_mean, 1)} mm</b>
                    </div>
                    <div className="item">Fine FM (FFMC est.) <b>{fmt(fwiInfo?.dfmc_pct, 1)}%</b></div>
                  </div>
                ) : (
                  <p className="bo-note">Weather inputs appear after running analysis.</p>
                )}

                {mode === "historical" && (
                  <div className="pg-date-row">
                    <label>
                      Historical ERA5 target date
                      <input
                        type="date"
                        value={analysisDate}
                        aria-label="Historical analysis date"
                        onChange={(e) => {
                          patchMode("historical", {
                            analysisDate: e.target.value,
                            horizonHours: 0,
                            result: null,
                            layers: null,
                            staleNotice: true,
                          });
                        }}
                      />
                    </label>
                  </div>
                )}
                <p className="bo-note">
                  {wx?.forecast_issue_time_note ||
                    (mode === "historical"
                      ? "Retrospective ERA5 reanalysis does not have an archived forecast issuance time."
                      : "Upstream NWP issuance time is not supplied by Open-Meteo /v1/forecast; retrieval time is recorded separately.")}
                </p>
              </>
            )}

            {sideTab === "region" && (
              <>
                <div className="pg-bbox-inputs">
                  {["West", "South", "East", "North"].map((lbl, i) => (
                    <label key={lbl}>
                      {lbl}
                      <input
                        type="number"
                        step="0.001"
                        value={bboxDraft[i]}
                        onChange={(e) => {
                          const next = bboxDraft.slice();
                          next[i] = e.target.value;
                          patchMode(mode, { bboxDraft: next });
                        }}
                        onBlur={() => {
                          const parsed = bboxDraft.map(Number);
                          if (parsed.every(Number.isFinite))
                            applyBbox(mode, parsed, { clearOverlay: true });
                        }}
                      />
                    </label>
                  ))}
                </div>
                <label className="pg-check">
                  <input
                    type="checkbox"
                    checked={offlineOnly}
                    onChange={() => patchMode(mode, { offlineOnly: !offlineOnly })}
                  />
                  Offline cache only (recompute locally)
                </label>
                {geomInfo && (
                  <div className="pg-meta-rows">
                    <div className="item">Area / CRS <b>{fmt(geomInfo.area_km2, 2)} km² · {geomInfo.projected_crs}</b></div>
                    <div className="item">Display cell <b>{fmt(geomInfo.resolution_x_m, 1)} × {fmt(geomInfo.resolution_y_m, 1)} m</b></div>
                    <div className="item">
                      Cache{" "}
                      <b>
                        {cacheInfo?.cached
                          ? cacheInfo.is_stale_forecast
                            ? "Cached (stale)"
                            : "Available"
                          : "Not cached"}
                      </b>
                    </div>
                  </div>
                )}
                {(validationError || error) && (
                  <p role="alert" className="pg-alert">
                    <AlertTriangle size={14} /> {error || validationError}
                  </p>
                )}
              </>
            )}
          </div>
        </aside>
      </div>

      {/* Slim contextual scientific notice bar */}
      <div className="pg-notice-bar">
        <Info size={14} />
        <span>
          {mode === "historical"
            ? isKellyRegion
              ? `Historical replay (${analysisDate || "2023-08-14"} 12:00 LST) · Retrospective ERA5 reanalysis (~25 km), not an archived operational forecast · FWI is not ignition probability (null) · Pre-fire conditions do not guarantee ignition`
              : `Historical replay (${analysisDate}) · Retrospective ERA5 reanalysis (~25 km) · FWI is not ignition probability (null)`
            : `Current conditions · ${geomInfo?.is_india_region ? "EFFIS/GWIS thresholds not locally calibrated for India · " : ""}FWI is not ignition probability (null) · Weather (~9–25 km) is coarser than display grid${isMudumalaiRegion ? " · Proposed Mudumalai BBOX (not official boundary)" : ""}`}
        </span>
      </div>

      {/* E. Expandable Data Provenance & Scientific Methodology */}
      <section className="panel pg-accordion">
        <button
          className="pg-accordion-trigger"
          aria-expanded={showMethodology}
          onClick={() => setShowMethodology(!showMethodology)}
        >
          <span>Data provenance &amp; scientific methodology</span>
          {showMethodology ? <ChevronDown size={16} /> : <Plus size={16} />}
        </button>

        {showMethodology && (
          <div className="pg-accordion-body">
            {result && (
              <div className="pg-res-list">
                <div>
                  <strong>Weather resolution:</strong> <code>{resMeta?.weather_resolution}</code> · Mode: <code>{resMeta?.weather_spatial_mode}</code>
                </div>
                <div>
                  <strong>Landscape resolution:</strong> DEM <code>{resMeta?.terrain_resolution_m} m</code> · WorldCover <code>{resMeta?.landcover_resolution_m} m</code> · S2 NDVI <code>{resMeta?.vegetation_resolution_m?.ndvi ?? 10} m</code> / NDMI <code>{resMeta?.vegetation_resolution_m?.ndmi ?? 20} m</code>
                </div>
                <div>
                  <strong>Timestamps:</strong> Valid <code>{wx?.observation_timestamp_utc}</code> · Retrieved <code>{wx?.retrieved_utc}</code> · Computed <code>{result.analysis_timestamp_utc}</code> · Upstream issue: <em>not supplied</em>
                </div>
              </div>
            )}

            <div className="pg-glossary">
              {GLOSSARY.map(([term, desc]) => (
                <div key={term}>
                  <b>{term}</b>: {desc}
                </div>
              ))}
            </div>

            {compatMatrix.length > 0 && (
              <div className="scroll">
                <table className="pg-compat-table">
                  <thead>
                    <tr>
                      <th>Feature</th>
                      <th>Source</th>
                      <th>Method</th>
                      <th>Verdict</th>
                      <th>Limitation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compatMatrix.map((row) => (
                      <tr key={row.feature}>
                        <td><code>{row.feature}</code></td>
                        <td>{row.proposed_source}</td>
                        <td>{row.resampling}</td>
                        <td><code>{row.verdict}</code></td>
                        <td>{row.limitation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
