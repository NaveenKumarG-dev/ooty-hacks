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

const STAGE_LABELS = {
  queued: "Queued analysis job…",
  validating: "1/7 Validating selected region…",
  acquiring_terrain: "2/7 Retrieving Copernicus DEM 30 m terrain…",
  acquiring_landcover: "3/7 Retrieving ESA WorldCover 10 m land cover…",
  acquiring_weather: "4/7 Retrieving Open-Meteo weather & 24h precip…",
  acquiring_vegetation: "5/7 Checking Sentinel-2 L2A vegetation context…",
  preparing_grid: "6/7 Preparing projected UTM metric grid…",
  executing_prevent: "6/7 Executing within_grid_rank_v1 PREVENT model…",
  building_overlay: "7/7 Generating georeferenced raster overlay…",
  succeeded: "Analysis complete",
  failed: "Analysis failed",
};

const BAND_META = [
  ["extreme", "Extreme", "#e43822"],
  ["very_high", "Very high", "#fa7926"],
  ["high", "High", "#ffca45"],
  ["moderate", "Moderate", "#c1d561"],
  ["low", "Low", "#2cb99b"],
];

const BAND_INDEX_NAME = [
  "Non-burnable / nodata",
  "Low (0–20th pct)",
  "Moderate (20–40th pct)",
  "High (40–60th pct)",
  "Very high (60–80th pct)",
  "Extreme (80–100th pct)",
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
  const [layerKey, setLayerKey] = useState("susceptibility");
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

  useEffect(() => {
    onStatusChange?.({ busy, stage, hasBbox: !!bbox });
  }, [busy, stage, bbox, onStatusChange]);

  // Clear stale overlay immediately whenever BBOX changes.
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

  // Load default Mudumalai metadata on mount (NO fabricated scores!).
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

  // Validate BBOX with backend whenever bbox changes.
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

  // Initialize Leaflet map once.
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

  // Resize Leaflet when fullscreen toggles.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const t = setTimeout(() => map.invalidateSize(), 60);
    return () => clearTimeout(t);
  }, [expanded]);

  // Swap basemap tiles cleanly.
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
      layer.on("tileerror", () => {
        // Silent graceful degradation when offline.
      });
      layer.addTo(map);
      tileRef.current = layer;
    }
  }, [basemap]);

  // Render editable BBOX rectangle + corner resize + center move handles.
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

  // Render georeferenced PNG raster overlay cleanly on Leaflet.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (overlayRef.current) {
      map.removeLayer(overlayRef.current);
      overlayRef.current = null;
    }
    if (!layers || !overlayVisible) return;
    const raster = layers.rasters?.[layerKey] || layers.rasters?.susceptibility;
    if (!raster?.url) return;
    const ov = L.imageOverlay(raster.url, layers.bounds_wgs84, {
      opacity,
      className: "pg-raster-overlay",
      interactive: false,
    }).addTo(map);
    overlayRef.current = ov;
  }, [layers, layerKey, overlayVisible, opacity]);

  // Highlight clicked cell rectangle.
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

  // Execute live PREVENT pipeline for current BBOX (triggered by Run simulation button or internal runSignal).
  async function runAnalysis() {
    if (!online) {
      setError("Local backend is required to execute PREVENT on a geographical BBOX.");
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
    abortRef.current = false;
    setBusy(true);
    setError("");
    setStaleNotice(false);
    setSelectedCell(null);
    setStage("validating");

    try {
      const job = await api("prevent/region/analyze", {
        bbox,
        grid_size: 64,
        include_sentinel_context: !offlineOnly,
        force_recompute_inference: offlineOnly,
        offline_only: offlineOnly,
      });
      const jobId = job.job_id;
      while (!abortRef.current) {
        await new Promise((r) => setTimeout(r, 450));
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
          setCacheInfo({ cached: true, cached_at_utc: res.analysis_timestamp_utc });
          setStage("succeeded");
          if (mapRef.current) {
            mapRef.current.fitBounds(lay.bounds_wgs84, { padding: [26, 26] });
          }
          break;
        }
        if (st.status === "failed") {
          throw new Error(st.error?.message || "PREVENT regional analysis failed.");
        }
      }
    } catch (e) {
      if (!abortRef.current) setError(e.message);
      setStage("failed");
    } finally {
      if (!abortRef.current) setBusy(false);
    }
  }

  // Trigger runAnalysis whenever the shared top-right "Run simulation" button fires runSignal.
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
    const bandIdx = c.risk_class?.[row]?.[col] ?? 0;
    return {
      id: `R${row}C${col}`,
      lat,
      lon,
      percentile: c.relative_percentile?.[row]?.[col],
      band: BAND_INDEX_NAME[bandIdx] || "Invalid",
      valid: c.valid_mask?.[row]?.[col],
      elev: c.elevation_m?.[row]?.[col],
      slope: c.slope_deg?.[row]?.[col],
      aspect: c.aspect_deg?.[row]?.[col],
      wcLabel: result.worldcover_labels?.[String(wcCode)] || `Class ${wcCode}`,
      fbfm: c.fuel_model_40_provisional?.[row]?.[col],
      temp: c.temperature_c?.[row]?.[col],
      rh: c.relative_humidity_pct?.[row]?.[col],
      wind: c.wind_speed_ms?.[row]?.[col],
      windDir: c.wind_dir_from_deg?.[row]?.[col],
      rain: c.precipitation_24h_mm?.[row]?.[col],
      fm1: c.dead_fm_1h_pct?.[row]?.[col],
      ndvi: c.ndvi?.[row]?.[col],
    };
  }, [selectedCell, result]);

  const wx = result?.weather_summary;
  const availableRasters = layers ? Object.entries(layers.rasters || {}) : [];

  return (
    <>
      <section className="bo-badges" aria-label="PREVENT scientific compatibility badges">
        <span className="bo-badge accent">Model: within_grid_rank_v1</span>
        <span className="bo-badge warn">
          Experimental · Unvalidated for India
        </span>
        <span className="bo-badge">Ignition prob: Unavailable (null)</span>
        <span className="bo-badge">
          Data:{" "}
          {result
            ? result.data_origin === "cached_real_data"
              ? "Cached real data (newly executed)"
              : "Live real data"
            : cacheInfo?.cached
              ? "Cache ready"
              : "Pending acquisition"}
        </span>
      </section>

      <div className="layout">
        <article className="mapCard">
          <h2 className="bo-card-head">
            <span>
              <Navigation size={17} />
              Geographical susceptibility map
              {geomInfo?.is_default_mudumalai && (
                <small style={{ marginLeft: 6 }}>Mudumalai (proposed BBOX)</small>
              )}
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
                      {info.label}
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

            {!result && !busy && !error && (
              <div className="pg-empty-pill">
                <Info size={14} />
                {staleNotice
                  ? "Region updated — previous results cleared. Click Run simulation."
                  : bbox
                    ? "BBOX ready — click Run simulation to run PREVENT on real environmental data."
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
                <div className="pg-cell-grid">
                  <span>Relative band</span>
                  <b>{cellInfo.band}</b>
                  <span>Within-grid pct</span>
                  <b>{cellInfo.valid ? fmt(cellInfo.percentile, 1) + "%" : "N/A"}</b>
                  <span>Elevation (30m)</span>
                  <b>{fmt(cellInfo.elev, 1)} m</b>
                  <span>Slope / Aspect</span>
                  <b>
                    {fmt(cellInfo.slope, 1)}° / {fmt(cellInfo.aspect, 0)}°
                  </b>
                  <span>WorldCover (10m)</span>
                  <b>{cellInfo.wcLabel}</b>
                  <span>Fuel (provisional)</span>
                  <b>FBFM40 #{cellInfo.fbfm}</b>
                  <span>Temp / RH</span>
                  <b>
                    {fmt(cellInfo.temp, 1)}°C / {fmt(cellInfo.rh, 0)}%
                  </b>
                  <span>Wind / Rain 24h</span>
                  <b>
                    {fmt(cellInfo.wind, 1)} m/s ({fmt(cellInfo.windDir, 0)}°) ·{" "}
                    {fmt(cellInfo.rain, 1)} mm
                  </b>
                  <span>1h FM (EMC proxy)</span>
                  <b>{fmt(cellInfo.fm1, 1)}%</b>
                  {cellInfo.ndvi !== null && cellInfo.ndvi !== undefined && (
                    <>
                      <span>S2 NDVI (context)</span>
                      <b>{fmt(cellInfo.ndvi, 3)}</b>
                    </>
                  )}
                </div>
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
                ? `${geomInfo.grid_height}×${geomInfo.grid_width} (${geomInfo.cell_count}) · ${fmt(geomInfo.resolution_x_m, 1)}×${fmt(geomInfo.resolution_y_m, 1)} m · ${fmt(geomInfo.area_km2, 2)} km²`
                : "No valid region selected"}
            </span>
            <span>{geomInfo?.projected_crs || "WGS84"} · North up</span>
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
            <label className="pg-check">
              <input
                type="checkbox"
                checked={offlineOnly}
                onChange={() => setOfflineOnly(!offlineOnly)}
              />
              Offline cache only (re-run PREVENT locally)
            </label>
            {geomInfo && (
              <div className="pg-meta-rows">
                <div className="item">
                  Area <b>{fmt(geomInfo.area_km2, 2)} km²</b>
                </div>
                <div className="item">
                  Resolution{" "}
                  <b>
                    {fmt(geomInfo.resolution_x_m, 1)} × {fmt(geomInfo.resolution_y_m, 1)} m
                  </b>
                </div>
                <div className="item">
                  Cache{" "}
                  <b>{cacheInfo?.cached ? "Available" : "Not cached yet"}</b>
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
              Susceptibility bands{" "}
              <small>
                {result
                  ? `${result.valid_cell_count} valid · ${result.invalid_cell_count} masked`
                  : "Awaiting run"}
              </small>
            </h2>
            {result ? (
              <>
                {BAND_META.map(([key, label, color]) => {
                  const cnt = result.risk_class_counts?.[key] ?? 0;
                  const area = result.risk_class_areas_km2?.[key] ?? 0;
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
                <p className="bo-note">
                  Within-grid percentile bands (~20% each by construction).{" "}
                  <strong>Not</strong> absolute wildfire ignition probability.
                </p>
              </>
            ) : (
              <p className="bo-note">
                Click <strong>Run simulation</strong> to compute cell-level
                relative susceptibility for the selected BBOX.
              </p>
            )}
          </article>

          <article className="weather">
            <h2>
              Weather conditions{" "}
              <small>
                {wx
                  ? "Interpolated ~10 km model"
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
                  {wx ? fmt(wx.wind_speed_ms_mean * 3.6, 1) : "—"}{" "}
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
              <p className="bo-note">
                <Gauge size={13} /> 1h dead FM (Simard EMC proxy):{" "}
                <b>{fmt(wx.dead_fm_1h_pct_mean, 1)}%</b> · Obs:{" "}
                {wx.observation_timestamp_utc}
              </p>
            )}
          </article>
        </div>
      </div>

      <article className="panel details">
        <h2 style={{ cursor: "pointer" }} onClick={() => setShowCompat(!showCompat)}>
          <span>Data provenance &amp; India feature compatibility</span>
          <small>{showCompat ? "Hide" : "Show matrix"}</small>
        </h2>
        <p className="bo-note">
          Proposed Mudumalai BBOX is not an official protected-area boundary.{" "}
          {result?.compatibility_notice ||
            "Uses Copernicus DEM GLO-30 (30 m), ESA WorldCover 10 m v200 (provisional FBFM40 crosswalk), Open-Meteo (~10 km + Simard EMC proxy), and optional Sentinel-2 L2A NDVI context."}
        </p>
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
