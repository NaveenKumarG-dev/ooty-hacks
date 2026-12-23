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
  CloudRain,
  AlertTriangle,
  Navigation,
  X,
  Activity,
  Info,
  Gauge,
} from "lucide-react";
import { api } from "./data";

const DEFAULT_BBOX = [76.5407, 11.5512, 76.5993, 11.6088]; // [west, south, east, north]
const DEFAULT_CENTER = [11.58, 76.57];

const BASEMAPS = {
  satellite: {
    label: "Satellite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "Tiles &copy; Esri &mdash; Esri, Maxar, Earthstar Geographics",
    maxZoom: 18,
  },
  terrain: {
    label: "Terrain",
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
    label: "Offline Grid",
    url: null,
    attribution: "Local offline coordinate canvas (no external tiles)",
    maxZoom: 18,
  },
};

// Required 7 selectable primary layers (PREVENT v3)
const PRIMARY_LAYERS = [
  { key: "fwi_danger", label: "Fire weather danger" },
  { key: "ffmc", label: "FFMC" },
  { key: "drought_dc", label: "Drought (DC)" },
  { key: "isi", label: "ISI" },
  { key: "veg_moisture_ndmi", label: "Veg. moisture (NDMI)" },
  { key: "landscape", label: "Local landscape" },
  { key: "legacy_relative", label: "Relative (legacy)" },
];

const HORIZONS = [
  { hours: 0, label: "Current" },
  { hours: 24, label: "24h" },
  { hours: 48, label: "48h" },
  { hours: 72, label: "72h" },
  { hours: 96, label: "96h" },
];

const STAGE_LABELS = {
  queued: "Queued fire-weather analysis…",
  validating: "1/7 Validating selected BBOX…",
  acquiring_terrain: "2/7 Retrieving Copernicus DEM 30 m terrain…",
  acquiring_landcover: "3/7 Retrieving ESA WorldCover 10 m land cover…",
  acquiring_vegetation: "4/7 Checking Sentinel-2 L2A NDVI / NDMI…",
  acquiring_weather: "5/7 Acquiring 120d ERA5 history + gap bridge + forecast…",
  executing_cffdrs: "6/7 Computing CFFDRS/FWI + separate landscape layers…",
  building_overlay: "7/7 Rendering georeferenced overlays…",
  succeeded: "Risk analysis complete",
  failed: "Risk analysis failed",
};

const EFFIS_BAND_META = [
  ["very_extreme", "Very Extreme (≥ 70)", "#8f1d5e"],
  ["extreme", "Extreme (50–70)", "#e43822"],
  ["very_high", "Very High (38–50)", "#fa7926"],
  ["high", "High (21.3–38)", "#ffca45"],
  ["moderate", "Moderate (11.2–21.3)", "#a8cc60"],
  ["low", "Low (< 11.2)", "#2cb99b"],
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
  ["extreme", "Extreme (80–100th pct)", "#e43822"],
  ["very_high", "Very high (60–80th pct)", "#fa7926"],
  ["high", "High (40–60th pct)", "#ffca45"],
  ["moderate", "Moderate (20–40th pct)", "#c1d561"],
  ["low", "Low (0–20th pct)", "#2cb99b"],
];

const LEGACY_INDEX_NAME = [
  "Non-burnable / nodata",
  "Low (0–20th pct, relative)",
  "Moderate (20–40th pct, relative)",
  "High (40–60th pct, relative)",
  "Very high (60–80th pct, relative)",
  "Extreme (80–100th pct, relative)",
];

const fmt = (v, d = 1) =>
  v === null || v === undefined || !Number.isFinite(Number(v))
    ? "—"
    : Number(v).toFixed(d);

function bboxToLeaflet(b) {
  return [
    [b[1], b[0]],
    [b[3], b[2]],
  ];
}

function formatRegionSubtitle(geomInfo, bbox) {
  if (!bbox) return "No region selected · Draw a WGS84 BBOX";
  const lat = (bbox[1] + bbox[3]) / 2;
  const lon = (bbox[0] + bbox[2]) / 2;
  const isDefault = geomInfo?.is_default_mudumalai ?? (
    Math.abs(bbox[0] - DEFAULT_BBOX[0]) < 1e-4 &&
    Math.abs(bbox[1] - DEFAULT_BBOX[1]) < 1e-4 &&
    Math.abs(bbox[2] - DEFAULT_BBOX[2]) < 1e-4 &&
    Math.abs(bbox[3] - DEFAULT_BBOX[3]) < 1e-4
  );
  if (isDefault) return "PREVENT v3 (CFFDRS/FWI) · Mudumalai (proposed BBOX)";
  const ns = lat >= 0 ? "N" : "S";
  const ew = lon >= 0 ? "E" : "W";
  return `PREVENT v3 (CFFDRS/FWI) · Custom region (${Math.abs(lat).toFixed(3)}°${ns}, ${Math.abs(lon).toFixed(3)}°${ew})`;
}

function makeHandleIcon(cls, text = "") {
  return L.divIcon({
    className: "pg-handle " + cls,
    html: text ? `<span>${text}</span>` : "",
    iconSize: cls.includes("move") ? [22, 22] : [13, 13],
    iconAnchor: cls.includes("move") ? [11, 11] : [6.5, 6.5],
  });
}

export default function PreventRegion({
  online,
  runSignal,
  onStatusChange,
}) {
  const mapDivRef = useRef(null);
  const mapRef = useRef(null);
  const tileRef = useRef(null);
  const rectRef = useRef(null);
  const overlayRef = useRef(null);
  const cellRectRef = useRef(null);
  const handlesRef = useRef([]);
  const drawStartRef = useRef(null);
  const dragRectRef = useRef(null);
  const abortRef = useRef(false);
  const bboxRef = useRef(DEFAULT_BBOX);
  const resultRef = useRef(null);
  const drawingRef = useRef(false);

  const [bbox, setBbox] = useState(DEFAULT_BBOX);
  const [bboxDraft, setBboxDraft] = useState(DEFAULT_BBOX.map((x) => x.toFixed(4)));
  const [geomInfo, setGeomInfo] = useState(null);
  const [cacheInfo, setCacheInfo] = useState(null);
  const [compatMatrix, setCompatMatrix] = useState([]);
  const [validationError, setValidationError] = useState("");
  const [basemap, setBasemap] = useState("satellite");
  const [drawing, setDrawing] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [layerKey, setLayerKey] = useState("fwi_danger");
  const [horizonHours, setHorizonHours] = useState(0);
  const [analysisDate, setAnalysisDate] = useState("");
  const [overlayVisible, setOverlayVisible] = useState(true);
  const [opacity, setOpacity] = useState(0.78);
  const [offlineOnly, setOfflineOnly] = useState(false);
  const [cursorLatLon, setCursorLatLon] = useState(null);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [layers, setLayers] = useState(null);
  const [staleNotice, setStaleNotice] = useState(false);
  const [selectedCell, setSelectedCell] = useState(null);
  const [showCompat, setShowCompat] = useState(false);

  bboxRef.current = bbox;
  resultRef.current = result;
  drawingRef.current = drawing;

  const regionSubtitle = useMemo(
    () => formatRegionSubtitle(geomInfo, bbox),
    [geomInfo, bbox],
  );

  useEffect(() => {
    onStatusChange?.({
      busy,
      stage,
      hasBbox: !!bbox,
      subtitle: regionSubtitle,
    });
  }, [busy, stage, bbox, regionSubtitle, onStatusChange]);

  const applyBbox = (next, { clearOverlay = true } = {}) => {
    if (!next) {
      setBbox(null);
      setGeomInfo(null);
      setValidationError("No region selected. Draw a bounding box or restore Mudumalai.");
      if (clearOverlay) {
        setResult(null);
        setLayers(null);
        setSelectedCell(null);
        setStaleNotice(false);
      }
      return;
    }
    const rounded = next.map((x) => Number(x.toFixed(6)));
    setBbox(rounded);
    setBboxDraft(rounded.map((x) => x.toFixed(4)));
    setError("");
    if (clearOverlay && resultRef.current) {
      setResult(null);
      setLayers(null);
      setSelectedCell(null);
      setStaleNotice(true);
    }
  };

  useEffect(() => {
    if (!online) return;
    let active = true;
    api("prevent/region/default")
      .then((d) => {
        if (!active) return;
        setGeomInfo(d.geometry);
        setCacheInfo(d.cache);
        setCompatMatrix(d.feature_compatibility || []);
      })
      .catch((e) => {
        if (active) setValidationError(e.message);
      });
    return () => {
      active = false;
    };
  }, [online]);

  useEffect(() => {
    if (!online || !bbox) return;
    let active = true;
    api("prevent/region/validate", { bbox, grid_size: 64 })
      .then((d) => {
        if (!active) return;
        setGeomInfo(d.geometry);
        setCacheInfo(d.cache);
        setValidationError("");
      })
      .catch((e) => {
        if (!active) return;
        setGeomInfo(null);
        setValidationError(e.message);
      });
    return () => {
      active = false;
    };
  }, [online, bbox]);

  useEffect(() => {
    if (!mapDivRef.current || mapRef.current) return;
    const map = L.map(mapDivRef.current, {
      center: DEFAULT_CENTER,
      zoom: 13,
      zoomControl: false,
      attributionControl: true,
    });
    L.control.scale({ metric: true, imperial: false, position: "bottomright" }).addTo(map);
    map.fitBounds(bboxToLeaflet(DEFAULT_BBOX), { padding: [26, 26] });
    mapRef.current = map;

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
        applyBbox(next, { clearOverlay: true });
      }
    });

    map.on("click", (e) => {
      if (drawingRef.current) return;
      const res = resultRef.current;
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
      setSelectedCell({
        row,
        col,
        lat: (cSouth + cNorth) / 2,
        lon: (cWest + cEast) / 2,
        bounds: [
          [cSouth, cWest],
          [cNorth, cEast],
        ],
      });
    });

    const onEsc = (ev) => {
      if (ev.key === "Escape") {
        setExpanded(false);
        setDrawing(false);
      }
    };
    window.addEventListener("keydown", onEsc);
    return () => {
      window.removeEventListener("keydown", onEsc);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const t = setTimeout(() => map.invalidateSize(), 60);
    return () => clearTimeout(t);
  }, [expanded]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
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
      layer.on("tileerror", () => {});
      layer.addTo(map);
      tileRef.current = layer;
    }
  }, [basemap]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (rectRef.current) {
      map.removeLayer(rectRef.current);
      rectRef.current = null;
    }
    for (const h of handlesRef.current) map.removeLayer(h);
    handlesRef.current = [];

    if (!bbox) return;
    const [west, south, east, north] = bbox;
    const rect = L.rectangle(bboxToLeaflet(bbox), {
      color: "#ff804a",
      weight: 2.2,
      dashArray: result ? undefined : "7 5",
      fillColor: "#ff804a",
      fillOpacity: result ? 0.03 : 0.08,
      interactive: false,
    }).addTo(map);
    rectRef.current = rect;

    const corners = [
      ["nw", north, west],
      ["ne", north, east],
      ["sw", south, west],
      ["se", south, east],
    ];
    for (const [id, lat, lng] of corners) {
      const m = L.marker([lat, lng], {
        draggable: true,
        icon: makeHandleIcon("pg-corner"),
        title: `Drag to resize (${id.toUpperCase()})`,
      }).addTo(map);
      m.on("drag", (ev) => {
        const p = ev.target.getLatLng();
        let [w, s, e, n] = bboxRef.current;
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
        let [w, s, e, n] = bboxRef.current;
        if (id.includes("w")) w = p.lng;
        if (id.includes("e")) e = p.lng;
        if (id.includes("s")) s = p.lat;
        if (id.includes("n")) n = p.lat;
        applyBbox([Math.min(w, e), Math.min(s, n), Math.max(w, e), Math.max(s, n)]);
      });
      handlesRef.current.push(m);
    }

    const moveM = L.marker([(south + north) / 2, (west + east) / 2], {
      draggable: true,
      icon: makeHandleIcon("pg-move", "✥"),
      title: "Drag to move bounding box",
    }).addTo(map);
    moveM.on("dragstart", () => {
      moveM._origBbox = bboxRef.current.slice();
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
      applyBbox([w + dLng, s + dLat, e + dLng, n + dLat]);
    });
    handlesRef.current.push(moveM);
  }, [bbox, !!result]);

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
    const ov = L.imageOverlay(raster.url, layers.bounds_wgs84, {
      opacity,
      className: "pg-raster-overlay",
      interactive: false,
    }).addTo(map);
    overlayRef.current = ov;
  }, [layers, layerKey, overlayVisible, opacity]);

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
  }, [selectedCell]);

  async function runAnalysis(overrideHorizon = null, overrideDate = null) {
    if (!online) {
      setError("Local backend is required to execute PREVENT v3 on a geographical BBOX.");
      return;
    }
    if (!bbox) {
      setError("Select or draw a bounding box first.");
      return;
    }
    if (validationError) {
      setError(validationError);
      return;
    }
    if (busy) return;
    const reqDate = overrideDate !== null ? overrideDate : analysisDate;
    const reqHorizon = reqDate ? 0 : (overrideHorizon !== null ? overrideHorizon : horizonHours);
    if (reqDate && horizonHours !== 0) setHorizonHours(0);

    abortRef.current = false;
    setBusy(true);
    setError("");
    setStaleNotice(false);
    setSelectedCell(null);
    setStage("validating");

    try {
      const payload = {
        bbox,
        grid_size: 64,
        horizon_hours: reqHorizon,
        analysis_date: reqDate ? reqDate.trim() : null,
        spinup_days: 120,
        include_sentinel_context: !offlineOnly,
        include_legacy_relative: true,
        force_recompute_inference: offlineOnly,
        offline_only: offlineOnly,
      };
      const job = await api("prevent/region/analyze", payload);
      const jobId = job.job_id;
      while (!abortRef.current) {
        await new Promise((r) => setTimeout(r, 400));
        if (abortRef.current) return;
        const st = await api(`prevent/region/jobs/${jobId}`);
        setStage(st.stage || st.status);
        if (st.status === "succeeded") {
          const [res, lay] = await Promise.all([
            api(`prevent/region/results/${st.analysis_id}`),
            api(`prevent/region/results/${st.analysis_id}/layers`),
          ]);
          if (abortRef.current) return;
          setResult(res);
          setLayers(lay);
          setHorizonHours(res.forecast_horizon_hours ?? 0);
          if (layerKey && !lay.rasters?.[layerKey]) setLayerKey("fwi_danger");
          setCacheInfo({ cached: true, cached_at_utc: res.analysis_timestamp_utc });
          setStage("succeeded");
          if (overrideHorizon === null && mapRef.current) {
            mapRef.current.fitBounds(lay.bounds_wgs84, { padding: [26, 26] });
          }
          break;
        }
        if (st.status === "failed") {
          throw new Error(st.error?.message || "PREVENT v3 regional analysis failed.");
        }
      }
    } catch (e) {
      if (!abortRef.current) setError(e.message);
      setStage("failed");
    } finally {
      if (!abortRef.current) setBusy(false);
    }
  }

  const prevSignal = useRef(runSignal);
  useEffect(() => {
    if (runSignal !== prevSignal.current) {
      prevSignal.current = runSignal;
      runAnalysis();
    }
  }, [runSignal]);

  const cellInfo = useMemo(() => {
    if (!selectedCell || !result?.cells) return null;
    const { row, col, lat, lon } = selectedCell;
    const c = result.cells;
    const wcCode = c.worldcover_class?.[row]?.[col];
    const fwiCls = c.fwi_class?.[row]?.[col] ?? 0;
    const lsCls = c.landscape_class?.[row]?.[col] ?? 0;
    const legCls = c.legacy_risk_class?.[row]?.[col] ?? 0;
    return {
      id: `R${row}C${col}`,
      lat,
      lon,
      // Coarse fire weather
      fwi: c.fwi?.[row]?.[col],
      fwiBand: EFFIS_INDEX_NAME[fwiCls] || "Unavailable",
      ffmc: c.ffmc?.[row]?.[col],
      dmc: c.dmc?.[row]?.[col],
      dc: c.dc?.[row]?.[col],
      isi: c.isi?.[row]?.[col],
      bui: c.bui?.[row]?.[col],
      dfmc: c.dfmc_pct?.[row]?.[col],
      vpd: c.vpd_kpa?.[row]?.[col],
      temp: c.temperature_c?.[row]?.[col],
      rh: c.relative_humidity_pct?.[row]?.[col],
      windKmh: c.wind_speed_kmh?.[row]?.[col],
      windDir: c.wind_dir_from_deg?.[row]?.[col],
      rain: c.precipitation_24h_mm?.[row]?.[col],
      // Fine landscape
      elev: c.elevation_m?.[row]?.[col],
      slope: c.slope_deg?.[row]?.[col],
      aspect: c.aspect_deg?.[row]?.[col],
      wcLabel: result.worldcover_labels?.[String(wcCode)] || `Class ${wcCode}`,
      landscapeLabel: result.landscape_class_labels?.[String(lsCls)] || "Unknown",
      burnable: c.burnable_mask?.[row]?.[col],
      ndmi: c.ndmi?.[row]?.[col],
      ndvi: c.ndvi?.[row]?.[col],
      // Legacy relative
      legacyPct: c.legacy_relative_percentile?.[row]?.[col],
      legacyBand: LEGACY_INDEX_NAME[legCls] || "N/A",
    };
  }, [selectedCell, result]);

  const wx = result?.weather_summary;
  const fwiInfo = result?.raw_fwi_indices;
  const lsSum = result?.landscape_summary;
  const resMeta = result?.resolution_metadata;
  const availableRasters = layers ? Object.entries(layers.rasters || {}) : [];
  const activeRaster = layers?.rasters?.[layerKey] || layers?.rasters?.fwi_danger;
  const isLegacyView = layerKey === "legacy_relative";
  const horizonAvail = result?.horizon_availability;

  const isDefaultRegion = !!geomInfo?.is_default_mudumalai;

  return (
    <>
      <section className="bo-badges" aria-label="PREVENT v3 scientific provenance badges">
        <span className="bo-badge accent">
          Model: {isLegacyView ? "within_grid_rank_v1 (LEGACY)" : "cffdrs_fwi_v3"}
        </span>
        <span className="bo-badge warn">
          EFFIS/GWIS Thresholds · Uncalibrated for India
        </span>
        <span className="bo-badge">
          Ignition prob: Unavailable (null)
        </span>
        <span className="bo-badge">
          {result
            ? result.is_stale_forecast
              ? `STALE cached forecast (${fmt(result.weather_cache_age_hours, 1)}h old)`
              : result.data_origin === "cached_real_data"
                ? `Cached real inputs (${result.analysis_mode === "historical_reanalysis" ? "historical" : "recomputed"})`
                : result.analysis_mode === "historical_reanalysis"
                  ? "Live historical ERA5"
                  : "Live weather + forecast"
            : cacheInfo?.cached
              ? cacheInfo.is_stale_forecast
                ? "Cached (stale forecast)"
                : "Cache ready"
              : "Pending acquisition"}
        </span>
        {result && (
          <span className="bo-badge">
            Weather: {resMeta?.distinct_native_weather_cells || 1} native cell
            {(resMeta?.distinct_native_weather_cells || 1) === 1 ? "" : "s"} (~9–25 km)
          </span>
        )}
      </section>

      <div className="layout">
        <article className="mapCard">
          <h2 className="bo-card-head">
            <span>
              <Navigation size={17} />
              Fire-weather &amp; landscape map
              <small style={{ marginLeft: 6 }}>
                {isDefaultRegion
                  ? "Mudumalai (proposed BBOX)"
                  : bbox
                    ? `Custom BBOX · ${((bbox[1] + bbox[3]) / 2).toFixed(3)}°N, ${((bbox[0] + bbox[2]) / 2).toFixed(3)}°E`
                    : "No BBOX"}
              </small>
            </span>
            <div className="tabs bo-layer-tabs" role="group" aria-label="Basemap">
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
          </h2>

          <div className="pg-v3-bar" aria-label="Analysis layer and forecast horizon controls">
            <div className="pg-layer-row">
              <span className="pg-v3-label">Layer</span>
              <div className="tabs" role="group" aria-label="Overlay layers">
                {PRIMARY_LAYERS.map((ly) => {
                  const hasLayer = !layers || !!layers.rasters?.[ly.key];
                  return (
                    <button
                      key={ly.key}
                      className={layerKey === ly.key ? "active" : ""}
                      aria-pressed={layerKey === ly.key}
                      disabled={!!layers && !hasLayer}
                      title={
                        !hasLayer
                          ? `${ly.label} unavailable for this run (cloud mask or skipped)`
                          : ly.key === "legacy_relative"
                            ? "Relative susceptibility (within selected region) — NOT absolute danger"
                            : ly.label
                      }
                      onClick={() => {
                        setLayerKey(ly.key);
                        setOverlayVisible(true);
                      }}
                    >
                      {ly.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="pg-horizon-row">
              <span className="pg-v3-label">Horizon</span>
              <div className="tabs" role="group" aria-label="Forecast horizon">
                {HORIZONS.map((h) => {
                  const avail = horizonAvail
                    ? !!horizonAvail[String(h.hours)]?.available
                    : !analysisDate || h.hours === 0;
                  const reason = horizonAvail?.[String(h.hours)]?.reason || "Requires operational mode";
                  return (
                    <button
                      key={h.hours}
                      className={horizonHours === h.hours ? "active" : ""}
                      aria-pressed={horizonHours === h.hours}
                      disabled={busy || !avail}
                      title={avail ? `${h.label} valid forecast/analysis` : reason}
                      onClick={() => {
                        setHorizonHours(h.hours);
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
            </div>
          </div>

          <div className={"map pg-map " + (expanded ? "expanded" : "")}>
            <div
              ref={mapDivRef}
              className={"pg-leaflet " + (drawing ? "drawing" : "")}
            />

            <div className="layer pg-toolbar-left">
              <button
                className={drawing ? "active-btn" : ""}
                onClick={() => setDrawing(!drawing)}
                title="Click and drag on the map to draw a custom bounding box"
              >
                <SquareDashedMousePointer size={15} />
                {drawing ? "Cancel draw" : "Draw BBOX"}
              </button>
              <button
                onClick={() => {
                  applyBbox(DEFAULT_BBOX, { clearOverlay: true });
                  mapRef.current?.fitBounds(bboxToLeaflet(DEFAULT_BBOX), {
                    padding: [26, 26],
                  });
                }}
                title="Restore default Mudumalai region"
              >
                <RotateCcw size={15} />
                Mudumalai
              </button>
              <button
                onClick={() => applyBbox(null, { clearOverlay: true })}
                title="Clear bounding box and overlay"
              >
                <Trash2 size={15} />
                Clear
              </button>
              {availableRasters.length > 0 && (
                <button onClick={() => setMenuOpen(!menuOpen)}>
                  <Layers size={15} />
                  Layers
                </button>
              )}
              {menuOpen && availableRasters.length > 0 && (
                <aside className="pg-layer-menu">
                  <label>
                    <input
                      type="checkbox"
                      checked={overlayVisible}
                      onChange={() => setOverlayVisible(!overlayVisible)}
                    />
                    Show overlay
                  </label>
                  {availableRasters.map(([key, info]) => (
                    <label key={key}>
                      <input
                        type="radio"
                        name="pg-raster"
                        checked={layerKey === key}
                        onChange={() => setLayerKey(key)}
                      />
                      <span>
                        {info.label}
                        {info.resolution_tag && (
                          <small style={{ display: "block", fontSize: 10 }}>
                            {info.resolution_tag}
                          </small>
                        )}
                      </span>
                    </label>
                  ))}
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
              <button
                aria-label="Toggle full map"
                onClick={() => setExpanded(!expanded)}
              >
                {expanded ? <Minimize2 size={17} /> : <Maximize2 size={17} />}
              </button>
              <div>
                <button
                  aria-label="Zoom in"
                  onClick={() => mapRef.current?.zoomIn()}
                >
                  <Plus size={17} />
                </button>
                <button
                  aria-label="Zoom out"
                  onClick={() => mapRef.current?.zoomOut()}
                >
                  <Minus size={17} />
                </button>
              </div>
              <button
                aria-label="Center map"
                onClick={() => {
                  if (bbox)
                    mapRef.current?.fitBounds(bboxToLeaflet(bbox), {
                      padding: [26, 26],
                    });
                  else mapRef.current?.setView(DEFAULT_CENTER, 13);
                }}
              >
                <LocateFixed size={17} />
              </button>
            </div>

            {activeRaster?.legend && overlayVisible && result && (
              <div className="pg-map-legend" aria-label="Active layer legend">
                <b>{activeRaster.label}</b>
                {activeRaster.legend.slice(0, 8).map((item) => (
                  <div key={item.band}>
                    <i style={{ background: item.color }} />
                    <span>{item.label}</span>
                  </div>
                ))}
              </div>
            )}

            {!result && !busy && !error && (
              <div className="pg-empty-pill">
                <Info size={14} />
                {staleNotice
                  ? "Region updated — previous results cleared. Click Run risk analysis."
                  : bbox
                    ? "BBOX ready — click Run risk analysis to compute CFFDRS/FWI and landscape layers."
                    : "Draw a BBOX or click Mudumalai to begin."}
              </div>
            )}

            {busy && (
              <div className="pg-progress-pill" role="status">
                <Activity size={15} />
                <span>{STAGE_LABELS[stage] || "Processing…"}</span>
                <button
                  onClick={() => {
                    abortRef.current = true;
                    setBusy(false);
                    setStage("");
                  }}
                >
                  Cancel
                </button>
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
                    onClick={() => setSelectedCell(null)}
                  >
                    <X size={14} />
                  </button>
                </div>

                <div className="pg-cell-sec">
                  Fire weather (~9–25 km native · 12:00 LST)
                </div>
                <div className="pg-cell-grid">
                  <span>FWI / EFFIS class</span>
                  <b>
                    {fmt(cellInfo.fwi, 2)} · {cellInfo.fwiBand}
                  </b>
                  <span>FFMC / DFMC</span>
                  <b>
                    {fmt(cellInfo.ffmc, 1)} / {fmt(cellInfo.dfmc, 1)}%
                  </b>
                  <span>DMC / DC / BUI</span>
                  <b>
                    {fmt(cellInfo.dmc, 1)} / {fmt(cellInfo.dc, 0)} / {fmt(cellInfo.bui, 1)}
                  </b>
                  <span>ISI / VPD</span>
                  <b>
                    {fmt(cellInfo.isi, 2)} / {fmt(cellInfo.vpd, 2)} kPa
                  </b>
                  <span>Temp / RH</span>
                  <b>
                    {fmt(cellInfo.temp, 1)}°C / {fmt(cellInfo.rh, 0)}%
                  </b>
                  <span>Wind / Rain 24h</span>
                  <b>
                    {fmt(cellInfo.windKmh, 1)} km/h ({fmt(cellInfo.windDir, 0)}°) · {fmt(cellInfo.rain, 1)} mm
                  </b>
                </div>

                <div className="pg-cell-sec">
                  Local landscape (10–30 m native · separate)
                </div>
                <div className="pg-cell-grid">
                  <span>Landscape class</span>
                  <b>{cellInfo.landscapeLabel}</b>
                  <span>WorldCover (10 m)</span>
                  <b>{cellInfo.wcLabel}</b>
                  <span>Elevation (30 m)</span>
                  <b>{fmt(cellInfo.elev, 1)} m</b>
                  <span>Slope / Aspect</span>
                  <b>
                    {fmt(cellInfo.slope, 1)}° / {fmt(cellInfo.aspect, 0)}°
                  </b>
                  <span>S2 NDMI (20 m)</span>
                  <b>{cellInfo.ndmi !== null && cellInfo.ndmi !== undefined ? fmt(cellInfo.ndmi, 3) : "Unavailable"}</b>
                  <span>S2 NDVI (10 m)</span>
                  <b>{cellInfo.ndvi !== null && cellInfo.ndvi !== undefined ? fmt(cellInfo.ndvi, 3) : "Unavailable"}</b>
                </div>

                {cellInfo.legacyPct !== null && cellInfo.legacyPct !== undefined && (
                  <>
                    <div className="pg-cell-sec">
                      Legacy relative rank (NOT absolute danger)
                    </div>
                    <div className="pg-cell-grid">
                      <span>Within-BBOX rank</span>
                      <b>
                        {fmt(cellInfo.legacyPct, 1)}% ({cellInfo.legacyBand})
                      </b>
                    </div>
                  </>
                )}
              </div>
            )}

            {cursorLatLon && (
              <div className="pg-coords">
                {cursorLatLon[0].toFixed(4)}°N, {cursorLatLon[1].toFixed(4)}°E
              </div>
            )}
          </div>

          <div className="caption">
            <span>
              {geomInfo
                ? `${geomInfo.grid_height}×${geomInfo.grid_width} display · ${fmt(geomInfo.resolution_x_m, 1)}×${fmt(geomInfo.resolution_y_m, 1)} m · ${fmt(geomInfo.area_km2, 2)} km²`
                : "No valid region selected"}
            </span>
            <span>{geomInfo?.projected_crs || "WGS84"} · North up · {activeRaster?.resolution_tag || ""}</span>
          </div>
        </article>

        <div className="stack">
          <article className="panel">
            <h2>
              Selected region <small>[W, S, E, N]</small>
            </h2>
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
                      setBboxDraft(next);
                    }}
                    onBlur={() => {
                      const parsed = bboxDraft.map(Number);
                      if (parsed.every(Number.isFinite))
                        applyBbox(parsed, { clearOverlay: true });
                    }}
                  />
                </label>
              ))}
            </div>

            <div className="pg-date-row">
              <label>
                Historical date (optional causal ERA5 replay)
                <input
                  type="date"
                  value={analysisDate}
                  aria-label="Historical analysis date"
                  onChange={(e) => {
                    setAnalysisDate(e.target.value);
                    if (e.target.value) setHorizonHours(0);
                  }}
                />
              </label>
              {analysisDate && (
                <button
                  type="button"
                  onClick={() => {
                    setAnalysisDate("");
                    setHorizonHours(0);
                  }}
                >
                  Live
                </button>
              )}
            </div>

            <label className="pg-check">
              <input
                type="checkbox"
                checked={offlineOnly}
                onChange={() => setOfflineOnly(!offlineOnly)}
              />
              Offline cache only (recompute CFFDRS locally)
            </label>

            {geomInfo && (
              <div className="pg-meta-rows">
                <div className="item">
                  Area <b>{fmt(geomInfo.area_km2, 2)} km²</b>
                </div>
                <div className="item">
                  Display cell{" "}
                  <b>
                    {fmt(geomInfo.resolution_x_m, 1)} × {fmt(geomInfo.resolution_y_m, 1)} m
                  </b>
                </div>
                <div className="item">
                  Cache{" "}
                  <b>
                    {cacheInfo?.cached
                      ? cacheInfo.is_stale_forecast
                        ? "Cached (stale)"
                        : "Available"
                      : "Not cached yet"}
                  </b>
                </div>
              </div>
            )}
            {(validationError || error) && (
              <p role="alert" className="pg-alert">
                <AlertTriangle size={14} /> {error || validationError}
              </p>
            )}
          </article>

          <article className="panel">
            <h2>
              {isLegacyView
                ? "Relative susceptibility (legacy)"
                : "Fire-weather severity (EFFIS fixed)"}{" "}
              <small>
                {result
                  ? `${result.valid_cell_count} valid · ${result.invalid_cell_count} masked`
                  : "Awaiting run"}
              </small>
            </h2>

            {result ? (
              <>
                {!isLegacyView ? (
                  <>
                    <div className="pg-index-grid" aria-label="Raw CFFDRS indices">
                      <div className="pg-index-chip">
                        <small>FWI (12:00 LST)</small>
                        <b>{fmt(fwiInfo?.fwi, 2)}</b>
                        <span>{fwiInfo?.fwi_class_label || "—"}</span>
                      </div>
                      <div className="pg-index-chip">
                        <small>FFMC / DFMC</small>
                        <b>{fmt(fwiInfo?.ffmc, 1)}</b>
                        <span>{fmt(fwiInfo?.dfmc_pct, 1)}% fine FM</span>
                      </div>
                      <div className="pg-index-chip">
                        <small>ISI</small>
                        <b>{fmt(fwiInfo?.isi, 2)}</b>
                        <span>{fwiInfo?.isi_class || "—"}</span>
                      </div>
                      <div className="pg-index-chip">
                        <small>DMC</small>
                        <b>{fmt(fwiInfo?.dmc, 1)}</b>
                        <span>{fwiInfo?.dmc_class || "—"}</span>
                      </div>
                      <div className="pg-index-chip">
                        <small>DC (drought)</small>
                        <b>{fmt(fwiInfo?.dc, 0)}</b>
                        <span>{fwiInfo?.dc_class || "—"}</span>
                      </div>
                      <div className="pg-index-chip">
                        <small>BUI</small>
                        <b>{fmt(fwiInfo?.bui, 1)}</b>
                        <span>{fwiInfo?.bui_class || "—"}</span>
                      </div>
                    </div>

                    {EFFIS_BAND_META.map(([key, label, color]) => {
                      const cnt = result.severity_class_counts?.[key] ?? 0;
                      const area = result.severity_class_areas_km2?.[key] ?? 0;
                      const frac = result.valid_cell_count
                        ? (100 * cnt) / result.valid_cell_count
                        : 0;
                      return (
                        <div key={key} className="band">
                          {label}{" "}
                          <b>
                            {cnt} ({frac.toFixed(1)}% · {fmt(area, 2)} km²)
                          </b>
                          <div>
                            <i style={{ width: frac + "%", background: color }} />
                          </div>
                        </div>
                      );
                    })}

                    <div className="pg-ign-box">
                      <strong>Ignition probability: Unavailable</strong> —{" "}
                      {result.ignition_probability_message ||
                        "Calibrated ignition probability is not available for this region."}
                    </div>

                    {lsSum && (
                      <p className="bo-note">
                        Local landscape (separate): <b>{lsSum.burnable_pct}%</b> burnable ·{" "}
                        mean slope <b>{fmt(lsSum.slope_mean_deg, 1)}°</b> · S2 NDMI{" "}
                        <b>{lsSum.ndmi?.available ? fmt(lsSum.ndmi.mean, 3) : "unavailable"}</b>
                      </p>
                    )}

                    {result.warnings?.length > 0 && (
                      <div className="pg-warn-box">
                        <strong>Scientific &amp; resolution notices</strong>
                        <ul>
                          {result.warnings.slice(0, 4).map((w, idx) => (
                            <li key={idx}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </>
                ) : (
                  <>
                    <div className="pg-warn-box" style={{ marginBottom: 8 }}>
                      <strong>Relative susceptibility (within selected region)</strong> — Legacy{" "}
                      <code>within_grid_rank_v1</code> forces ~20% of valid cells into each band by
                      construction. Do <strong>NOT</strong> interpret this as absolute fire danger.
                    </div>
                    {LEGACY_BAND_META.map(([key, label, color]) => {
                      const cnt = result.legacy_relative_counts?.[key] ?? 0;
                      const area = result.legacy_relative_areas_km2?.[key] ?? 0;
                      const totalLeg = Object.entries(result.legacy_relative_counts || {})
                        .filter(([k]) => k !== "invalid")
                        .reduce((acc, [, v]) => acc + v, 0);
                      const frac = totalLeg ? (100 * cnt) / totalLeg : 0;
                      return (
                        <div key={key} className="band">
                          {label}{" "}
                          <b>
                            {cnt} ({frac.toFixed(1)}% · {fmt(area, 2)} km²)
                          </b>
                          <div>
                            <i style={{ width: frac + "%", background: color }} />
                          </div>
                        </div>
                      );
                    })}
                  </>
                )}
              </>
            ) : (
              <p className="bo-note">
                Click <strong>Run risk analysis</strong> to compute fixed CFFDRS/FWI
                fire-weather danger and separate local landscape descriptors for the
                selected BBOX.
              </p>
            )}
          </article>

          <article className="weather">
            <h2>
              Weather inputs{" "}
              <small>
                {wx
                  ? `12:00 LST · ${result.forecast_horizon_hours > 0 ? "+" + result.forecast_horizon_hours + "h fcst" : result.analysis_mode === "historical_reanalysis" ? "ERA5 history" : "Current"}`
                  : "Not fetched yet"}
              </small>
            </h2>
            <div>
              <div>
                <Thermometer className="red" size={18} />
                <small>Temperature</small>
                <b>
                  {wx ? fmt(wx.temperature_c_mean, 1) : "—"} <em>°C</em>
                </b>
              </div>
              <div>
                <Wind className="blue" size={18} />
                <small>Wind (10m)</small>
                <b>
                  {wx ? fmt(wx.wind_speed_kmh_mean, 1) : "—"}{" "}
                  <em>km/h {wx ? `(${fmt(wx.wind_dir_from_deg_mean, 0)}°)` : ""}</em>
                </b>
              </div>
              <div>
                <Droplets className="teal" size={18} />
                <small>Rel. humidity</small>
                <b>
                  {wx ? fmt(wx.relative_humidity_pct_mean, 0) : "—"} <em>%</em>
                </b>
              </div>
              <div>
                <CloudRain className="purple" size={18} />
                <small>24h precip</small>
                <b>
                  {wx ? fmt(wx.precipitation_24h_mm_mean, 1) : "—"} <em>mm</em>
                </b>
              </div>
            </div>
            {wx && (
              <>
                <p className="bo-note">
                  <Gauge size={13} /> Fine FM (FFMC):{" "}
                  <b>{fmt(fwiInfo?.dfmc_pct, 1)}%</b> · VPD:{" "}
                  <b>{fmt(wx.vpd_kpa, 2)} kPa</b> · Valid:{" "}
                  {wx.observation_timestamp_utc} ({wx.day_data_origin})
                </p>
                {fwiInfo?.diag_afternoon_peak_fwi !== null &&
                  fwiInfo?.diag_afternoon_peak_fwi !== undefined && (
                    <p className="bo-note">
                      Separate afternoon-peak diagnostic (T<sub>max</sub>{" "}
                      {fmt(fwiInfo.diag_afternoon_peak_tmax_c, 1)}°C / RH<sub>min</sub>{" "}
                      {fmt(fwiInfo.diag_afternoon_peak_rhmin_pct, 0)}%): FWI{" "}
                      <b>{fmt(fwiInfo.diag_afternoon_peak_fwi, 2)}</b> (NOT substituted
                      into primary 12:00 LST FWI).
                    </p>
                  )}
              </>
            )}
          </article>
        </div>
      </div>

      <article className="panel details">
        <h2 style={{ cursor: "pointer" }} onClick={() => setShowCompat(!showCompat)}>
          <span>Data provenance, spatial resolution &amp; India compatibility</span>
          <small>{showCompat ? "Hide" : "Show matrix"}</small>
        </h2>
        <p className="bo-note">
          Proposed Mudumalai BBOX is not an official protected-area boundary.{" "}
          {result?.compatibility_notice ||
            "PREVENT v3 uses independently implemented CFFDRS/FWI (Van Wagner 1987) with fixed EFFIS/GWIS 2021 thresholds (unvalidated for India), Copernicus DEM GLO-30 (30 m), ESA WorldCover 10 m v200, and optional Sentinel-2 L2A NDVI/NDMI canopy context."}
        </p>
        {resMeta && (
          <div className="pg-res-list">
            <div>
              <strong>Weather resolution:</strong> <code>{resMeta.weather_resolution}</code> · Mode:{" "}
              <code>{resMeta.weather_spatial_mode}</code>
            </div>
            <div>
              <strong>Landscape resolution:</strong> Terrain <code>{resMeta.terrain_resolution_m} m</code> · Land cover{" "}
              <code>{resMeta.landcover_resolution_m} m</code> · Sentinel-2 NDVI{" "}
              <code>{resMeta.vegetation_resolution_m?.ndvi ?? 10} m</code> / NDMI{" "}
              <code>{resMeta.vegetation_resolution_m?.ndmi ?? 20} m</code>
            </div>
            <div>
              <strong>Display grid:</strong>{" "}
              <code>
                {resMeta.output_visualization_resolution_m?.[0]} × {resMeta.output_visualization_resolution_m?.[1]} m
              </code>{" "}
              — Effective: {resMeta.effective_analysis_resolution}
            </div>
            {result?.sources?.weather?.forecast_issue_time_utc && (
              <div>
                <strong>Forecast issued:</strong>{" "}
                <code>{result.sources.weather.forecast_issue_time_utc}</code> · Valid:{" "}
                <code>{result.sources.weather.valid_time_utc}</code> · Spin-up:{" "}
                <code>{result.spinup_metadata?.spinup_days} days</code>
              </div>
            )}
          </div>
        )}
        {showCompat && compatMatrix.length > 0 && (
          <div className="scroll">
            <table className="pg-compat-table">
              <thead>
                <tr>
                  <th>Feature</th>
                  <th>Real-world source</th>
                  <th>Resampling</th>
                  <th>Verdict</th>
                  <th>Limitation</th>
                </tr>
              </thead>
              <tbody>
                {compatMatrix.map((row) => (
                  <tr key={row.feature}>
                    <td>
                      <code>{row.feature}</code>
                    </td>
                    <td>{row.proposed_source}</td>
                    <td>{row.resampling}</td>
                    <td>
                      <code>{row.verdict}</code>
                    </td>
                    <td>{row.limitation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </article>
    </>
  );
}
