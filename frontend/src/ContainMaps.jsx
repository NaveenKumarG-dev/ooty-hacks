import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Layers, LocateFixed, Maximize2, Minus, Plus, Minimize2, Crosshair, Navigation } from "lucide-react";
import { WindArrowLegendIcon, renderWindVectors } from "./windVectors";
import {
  CONTAIN_COLORS,
  LEGEND_TOOLTIPS,
  RESOURCE_META,
  bearingDeg,
  getMaskBoundaryUrl,
  getSemanticOverlayUrl,
  renderAgentBadgeSvg,
  summarizeWindField,
} from "./containVisuals";

const BASEMAPS = {
  satellite: {
    label: "Sat",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr: "Tiles © Esri",
  },
  topo: {
    label: "Topo",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    attr: "© OpenTopoMap",
  },
  street: {
    label: "Street",
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attr: "© OpenStreetMap",
  },
  grid: { label: "Grid", url: null, attr: "Offline grid canvas" },
};

const ENV_UNDERLAYS = [
  ["none", "Env: None"],
  ["fuel_group", "Fuel group (FBFM40)"],
  ["elevation_m", "Elevation (m)"],
  ["slope_deg", "Slope (°)"],
  ["canopy_cover_pct", "Canopy cover (%)"],
  ["terrain_barriers", "Terrain barriers"],
];

function makeAgentIcon(kind, state, selected, invalid = false, headingDeg = 0, labelId = "") {
  const size = selected ? 32 : 26;
  const svg = renderAgentBadgeSvg(kind, { selected, invalid, state, headingDeg });
  const badge = selected && labelId
    ? `<span class="ct-agent-id-tag">${labelId}</span>`
    : "";
  return L.divIcon({
    className: "ct-agent-icon",
    html: `<div class="ct-agent-wrap">${svg}${badge}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function makeInterventionIcon(actionType, status) {
  const isBad = status === "aborted" || status === "expired" || status === "failed";
  const color = isBad
    ? CONTAIN_COLORS.worse
    : actionType === "control_line"
      ? CONTAIN_COLORS.fireline
      : actionType === "retardant"
        ? CONTAIN_COLORS.retardant
        : CONTAIN_COLORS.water;
  const sym = isBad
    ? `<path d="M2.5 2.5 L9.5 9.5 M9.5 2.5 L2.5 9.5" stroke="${color}" stroke-width="2.1" stroke-linecap="round"/>`
    : actionType === "control_line"
      ? `<rect x="2" y="2" width="8" height="8" rx="1.5" fill="${color}" stroke="#09111c" stroke-width="1.2"/>`
      : actionType === "retardant"
        ? `<polygon points="6,1 11,6 6,11 1,6" fill="${color}" stroke="#09111c" stroke-width="1.1"/>`
        : `<circle cx="6" cy="6" r="4.2" fill="${color}" stroke="#09111c" stroke-width="1.1"/>`;
  return L.divIcon({
    className: "ct-int-icon",
    html: `<svg width="12" height="12" viewBox="0 0 12 12" style="display:block;overflow:visible">${sym}</svg>`,
    iconSize: [12, 12],
    iconAnchor: [6, 6],
  });
}

function useSemanticUrl(rawUrl, kind) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    let alive = true;
    if (!rawUrl) {
      setUrl(null);
      return () => { alive = false; };
    }
    getSemanticOverlayUrl(rawUrl, kind)
      .then((u) => { if (alive) setUrl(u); })
      .catch(() => { if (alive) setUrl(rawUrl); });
    return () => { alive = false; };
  }, [rawUrl, kind]);
  return url;
}

function useBoundaryUrl(rawUrl, enabled, rgb, dashed) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    let alive = true;
    if (!rawUrl || !enabled) {
      setUrl(null);
      return () => { alive = false; };
    }
    getMaskBoundaryUrl(rawUrl, rgb, dashed)
      .then((u) => { if (alive) setUrl(u); })
      .catch(() => { if (alive) setUrl(null); });
    return () => { alive = false; };
  }, [rawUrl, enabled, rgb[0], rgb[1], rgb[2], dashed]);
  return url;
}

function useSynchronizedMap({
  divRef,
  basemap,
  scenario,
  overlayUrl,
  extraOverlays,
  envUrl,
  opacity,
  showBounds,
  showWind,
  showInitialUrl,
  showAgents,
  showRoutes,
  showTrajectories,
  showTargets,
  pathVisibility,
  showAllInterventions,
  showActiveInterventions,
  showAborted,
  agents,
  timelineAgents,
  interventions,
  assignments,
  currentStep,
  selectedAgentId,
  onSelectAgent,
  deployFleetUnits,
  deployValidation,
  deployMode,
  deployKind,
  onMapClickDeploy,
  isControlledSide,
  peerRef,
  syncLockRef,
  onCursor,
  roleLabel,
}) {
  const mapRef = useRef(null);
  const baseLayerRef = useRef(null);
  const envOvRef = useRef(null);
  const initOvRef = useRef(null);
  const frameOvRef = useRef(null);
  const extraOvRefs = useRef([]);
  const boundsGroupRef = useRef(null);
  const windGroupRef = useRef(null);
  const pathGroupRef = useRef(null);
  const intGroupRef = useRef(null);
  const agentGroupRef = useRef(null);
  const clickCbRef = useRef(onMapClickDeploy);
  const deployModeRef = useRef(deployMode);
  const deployKindRef = useRef(deployKind);
  const selectCbRef = useRef(onSelectAgent);

  clickCbRef.current = onMapClickDeploy;
  deployModeRef.current = deployMode;
  deployKindRef.current = deployKind;
  selectCbRef.current = onSelectAgent;

  // Initialize Leaflet map once
  useEffect(() => {
    if (!divRef.current || mapRef.current) return;
    const map = L.map(divRef.current, {
      center: [41.858, -123.8455],
      zoom: 12,
      zoomControl: false,
      attributionControl: true,
    });
    L.control.scale({ metric: true, imperial: false, position: "bottomright" }).addTo(map);
    const windPane = map.createPane("ctWindPane");
    windPane.style.zIndex = "520"; // Beneath agents and critical fire outlines where practical
    const pathPane = map.createPane("ctPathPane");
    pathPane.style.zIndex = "560";
    const intPane = map.createPane("ctIntPane");
    intPane.style.zIndex = "590";
    const agentPane = map.createPane("ctAgentPane");
    agentPane.style.zIndex = "650";

    boundsGroupRef.current = L.layerGroup().addTo(map);
    windGroupRef.current = L.layerGroup([], { pane: "ctWindPane" }).addTo(map);
    pathGroupRef.current = L.layerGroup([], { pane: "ctPathPane" }).addTo(map);
    intGroupRef.current = L.layerGroup([], { pane: "ctIntPane" }).addTo(map);
    agentGroupRef.current = L.layerGroup([], { pane: "ctAgentPane" }).addTo(map);

    const syncToPeer = () => {
      const peer = peerRef?.current;
      if (!peer || !peer._loaded || !map._loaded || syncLockRef?.current) return;
      const c = map.getCenter();
      const z = map.getZoom();
      if (!c || !Number.isFinite(c.lat) || !Number.isFinite(c.lng) || !Number.isFinite(z)) return;
      const el = peer.getContainer?.();
      if (!el || el.offsetParent === null) return;
      syncLockRef.current = true;
      peer.setView(c, z, { animate: false });
      requestAnimationFrame(() => {
        syncLockRef.current = false;
      });
    };
    map.on("move", syncToPeer);
    map.on("zoom", syncToPeer);
    map.on("mousemove", (e) => {
      onCursor?.([e.latlng.lat.toFixed(4), e.latlng.lng.toFixed(4)]);
    });
    map.on("click", (e) => {
      if (deployModeRef.current && clickCbRef.current) {
        clickCbRef.current(e.latlng.lat, e.latlng.lng, deployKindRef.current);
      } else if (isControlledSide && selectCbRef.current) {
        selectCbRef.current(null);
      }
    });

    const ro = new ResizeObserver(() => {
      if (mapRef.current === map) map.invalidateSize(false);
    });
    ro.observe(divRef.current);

    mapRef.current = map;
    return () => {
      ro.disconnect();
      map.stop();
      map.remove();
      mapRef.current = null;
      baseLayerRef.current = null;
      envOvRef.current = null;
      initOvRef.current = null;
      frameOvRef.current = null;
      extraOvRefs.current = [];
    };
  }, []);

  // Basemap switching
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (baseLayerRef.current) {
      map.removeLayer(baseLayerRef.current);
      baseLayerRef.current = null;
    }
    const cfg = BASEMAPS[basemap] || BASEMAPS.satellite;
    if (cfg.url) {
      baseLayerRef.current = L.tileLayer(cfg.url, {
        attribution: cfg.attr,
        maxZoom: 18,
      }).addTo(map);
      baseLayerRef.current.bringToBack();
    }
  }, [basemap]);

  // Fit bounds on new scenario
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !scenario?.grid?.bounds_wgs84) return;
    const [s, w, n, e] = scenario.grid.bounds_wgs84;
    if (syncLockRef?.current) return;
    map.fitBounds([[s, w], [n, e]], { padding: [20, 20], animate: false });
  }, [scenario?.scenario_ref]);

  // Bounds polygon + optional sparse pixel-clamped wind arrows
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const bg = boundsGroupRef.current;
    bg.clearLayers();
    if (showBounds && scenario?.grid?.window_geojson) {
      L.geoJSON(scenario.grid.window_geojson, {
        style: { color: "#ff804a", weight: 1.8, fillOpacity: 0, opacity: 0.78 },
      })
        .bindTooltip(`${roleLabel} · 64×64 @ 100 m (${scenario.grid.crs})`)
        .addTo(bg);
    }
    const wg = windGroupRef.current;
    const cleanup =
      showWind && scenario?.wind_vectors_geojson?.features?.length
        ? renderWindVectors(map, wg, scenario.wind_vectors_geojson.features, {
            pane: "ctWindPane",
            color: "#7fd4ff",
            strokeColor: "#09111c",
            weight: 1.7,
            opacity: 0.76,
            stride: 2,
            maxLengthPx: 30,
            minLengthPx: 14,
          })
        : (() => {
            wg.clearLayers();
            return () => {};
          })();
    return cleanup;
  }, [scenario?.scenario_ref, showBounds, showWind]);

  // Env underlay
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (envOvRef.current) {
      map.removeLayer(envOvRef.current);
      envOvRef.current = null;
    }
    if (envUrl && scenario?.grid?.bounds_wgs84) {
      const [s, w, n, e] = scenario.grid.bounds_wgs84;
      envOvRef.current = L.imageOverlay(envUrl, [[s, w], [n, e]], {
        opacity: Math.min(0.8, opacity),
        interactive: false,
        className: "rf-crisp-overlay",
      }).addTo(map);
    }
  }, [envUrl, scenario?.scenario_ref, opacity]);

  // Initial fire overlay (semantic recolored)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (initOvRef.current) {
      map.removeLayer(initOvRef.current);
      initOvRef.current = null;
    }
    if (showInitialUrl && scenario?.grid?.bounds_wgs84) {
      const [s, w, n, e] = scenario.grid.bounds_wgs84;
      initOvRef.current = L.imageOverlay(showInitialUrl, [[s, w], [n, e]], {
        opacity: 0.72,
        interactive: false,
        className: "rf-crisp-overlay",
      }).addTo(map);
    }
  }, [showInitialUrl, scenario?.scenario_ref]);

  // Primary semantic frame overlay
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!overlayUrl || !scenario?.grid?.bounds_wgs84) {
      if (frameOvRef.current) {
        map.removeLayer(frameOvRef.current);
        frameOvRef.current = null;
      }
      return;
    }
    const [s, w, n, e] = scenario.grid.bounds_wgs84;
    if (frameOvRef.current) {
      frameOvRef.current.setUrl(overlayUrl);
      frameOvRef.current.setOpacity(opacity);
    } else {
      frameOvRef.current = L.imageOverlay(overlayUrl, [[s, w], [n, e]], {
        opacity,
        interactive: false,
        className: "rf-crisp-overlay",
      }).addTo(map);
    }
  }, [overlayUrl, scenario?.scenario_ref, opacity]);

  // Extra exact-mask boundary overlays (used in Avoided-area mode)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    for (const layer of extraOvRefs.current) map.removeLayer(layer);
    extraOvRefs.current = [];
    if (!extraOverlays?.length || !scenario?.grid?.bounds_wgs84) return;
    const [s, w, n, e] = scenario.grid.bounds_wgs84;
    for (const ov of extraOverlays) {
      if (!ov?.url) continue;
      const layer = L.imageOverlay(ov.url, [[s, w], [n, e]], {
        opacity: ov.opacity ?? 0.95,
        interactive: false,
        className: "rf-crisp-overlay",
      }).addTo(map);
      extraOvRefs.current.push(layer);
    }
  }, [extraOverlays, scenario?.scenario_ref]);

  // Routes, trajectories, interventions, and professional agent badges
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const pg = pathGroupRef.current;
    const ig = intGroupRef.current;
    const ag = agentGroupRef.current;
    pg.clearLayers();
    ig.clearLayers();
    ag.clearLayers();

    if (!isControlledSide) return;

    // Pre-run deployment preview markers
    if (!agents && deployFleetUnits?.length) {
      const valMap = new Map((deployValidation?.units || []).map((u) => [u.id, u]));
      for (const u of deployFleetUnits) {
        const vu = valMap.get(u.id);
        if (!vu || !Number.isFinite(vu.lat) || !Number.isFinite(vu.lon)) continue;
        const issueMsg = vu.valid ? "Valid deployment" : `INVALID: ${vu.issues.join(" ")}`;
        L.marker([vu.lat, vu.lon], {
          pane: "ctAgentPane",
          icon: makeAgentIcon(u.kind, "idle", u.id === selectedAgentId, !vu.valid, 0, u.id),
        })
          .bindTooltip(`<b>${u.id}</b> (${RESOURCE_META[u.kind]?.label || vu.label}) · (${u.row}, ${u.col}) · ${issueMsg}`)
          .on("click", () => selectCbRef.current?.(u.id))
          .addTo(ag);
      }
      return;
    }

    if (!agents) return;

    const hasSelection = Boolean(selectedAgentId);
    const shouldRenderAgentPaths = (agentId) => {
      if (pathVisibility === "off") return false;
      if (pathVisibility === "all") return true;
      return hasSelection && agentId === selectedAgentId;
    };

    // Actual travelled trajectories — strictly built from timelineAgents[0..currentStep] (zero future leak!)
    if (showTrajectories && pathVisibility !== "off" && Array.isArray(timelineAgents)) {
      const endStep = Math.min(currentStep, timelineAgents.length - 1);
      for (const a of agents) {
        if (!shouldRenderAgentPaths(a.id)) continue;
        const isSel = a.id === selectedAgentId;
        const pts = [];
        for (let s = 0; s <= endStep; s += 1) {
          const snap = timelineAgents[s]?.find((u) => u.id === a.id);
          if (!snap || !Number.isFinite(snap.lat) || !Number.isFinite(snap.lon)) continue;
          const prev = pts[pts.length - 1];
          if (!prev || Math.abs(prev[0] - snap.lat) > 1e-6 || Math.abs(prev[1] - snap.lon) > 1e-6) {
            pts.push([snap.lat, snap.lon]);
          }
        }
        if (pts.length >= 2) {
          const accent = RESOURCE_META[a.kind]?.accent || a.color;
          const dimmed = pathVisibility === "all" && hasSelection && !isSel;
          // Subtle dark backing stroke for satellite contrast
          L.polyline(pts, {
            pane: "ctPathPane",
            color: "#09111c",
            weight: isSel ? 4.4 : 3.4,
            opacity: dimmed ? 0.18 : 0.72,
            lineCap: "round",
            lineJoin: "round",
            interactive: false,
          }).addTo(pg);
          // Crisp 2px solid travelled trajectory
          L.polyline(pts, {
            pane: "ctPathPane",
            color: accent,
            weight: isSel ? 2.4 : 2.0,
            opacity: dimmed ? 0.25 : 0.94,
            lineCap: "round",
            lineJoin: "round",
          })
            .bindTooltip(`${a.id} travelled path (≤ step ${currentStep})`)
            .addTo(pg);
        }
      }
    }

    // Dashed planned routes & small assignment destination markers
    if ((showRoutes || showTargets) && pathVisibility !== "off") {
      for (const a of agents) {
        if (!shouldRenderAgentPaths(a.id)) continue;
        const isSel = a.id === selectedAgentId;
        const accent = RESOURCE_META[a.kind]?.accent || a.color;
        const dimmed = pathVisibility === "all" && hasSelection && !isSel;
        if (showRoutes && a.planned_route_wgs84?.length) {
          const pts = [[a.lat, a.lon], ...a.planned_route_wgs84];
          L.polyline(pts, {
            pane: "ctPathPane",
            color: "#09111c",
            weight: isSel ? 3.8 : 3.0,
            opacity: dimmed ? 0.14 : 0.55,
            dashArray: "5 5",
            interactive: false,
          }).addTo(pg);
          L.polyline(pts, {
            pane: "ctPathPane",
            color: accent,
            weight: isSel ? 2.2 : 1.8,
            opacity: dimmed ? 0.22 : 0.92,
            dashArray: "5 5",
          })
            .bindTooltip(`${a.id} planned route (${a.planned_route_wgs84.length} cells)`)
            .addTo(pg);
        }
        if (showTargets && a.active_task && Number.isFinite(a.active_task.target_lat)) {
          L.circleMarker([a.active_task.target_lat, a.active_task.target_lon], {
            pane: "ctIntPane",
            radius: isSel ? 5.5 : 4.5,
            color: "#09111c",
            weight: 3,
            fillColor: accent,
            fillOpacity: dimmed ? 0.25 : 0.85,
          }).addTo(ig);
          L.circleMarker([a.active_task.target_lat, a.active_task.target_lon], {
            pane: "ctIntPane",
            radius: isSel ? 5.5 : 4.5,
            color: accent,
            weight: 1.8,
            fillOpacity: 0.15,
          })
            .bindTooltip(`Target: ${a.id} → ${a.active_task.action.replace("_", " ")} (${a.active_task.purpose})`)
            .addTo(ig);
        }
      }
    }

    // Intervention markers: active tick only by default, full history optional
    if (showAllInterventions || showActiveInterventions) {
      for (const ev of interventions || []) {
        const isNow = Math.abs(ev.step_index - currentStep) === 0;
        if (!showAllInterventions) {
          if (!showActiveInterventions || !isNow) continue;
        } else if (ev.step_index > currentStep) {
          continue;
        }
        L.marker([ev.lat, ev.lon], {
          pane: "ctIntPane",
          icon: makeInterventionIcon(ev.action_type, "executed"),
        })
          .bindTooltip(
            `Executed ${ev.action_type.replace("_", " ")} · ${ev.agent_id} @ step ${ev.step_index} (+${ev.time_min}m)`,
          )
          .addTo(ig);
      }
    }
    if (showAborted && showAllInterventions) {
      for (const job of assignments || []) {
        if (job.status !== "aborted" && job.status !== "expired") continue;
        if (job.assigned_step > currentStep) continue;
        if (!Number.isFinite(job.target_lat)) continue;
        L.marker([job.target_lat, job.target_lon], {
          pane: "ctIntPane",
          icon: makeInterventionIcon(job.action, job.status),
        })
          .bindTooltip(
            `${job.status.toUpperCase()}: ${job.agent_id} ${job.action} (${job.abort_reason || "constraint"})`,
          )
          .addTo(ig);
      }
    }

    // Live professional vector agent markers
    if (showAgents) {
      for (const a of agents) {
        const heading =
          a.planned_route_wgs84?.length > 0
            ? bearingDeg(a.lat, a.lon, a.planned_route_wgs84[0][0], a.planned_route_wgs84[0][1]) ?? 0
            : 0;
        const taskStr = a.active_task
          ? `${a.active_task.action.replace("_", " ")} (${a.active_task.progress}/${a.active_task.duration})`
          : "Idle";
        const cdStr = a.cooldown_remaining_min > 0 ? ` · CD ${a.cooldown_remaining_min}m` : "";
        const etaStr = a.eta_arrival_ticks != null ? ` · ETA ${a.eta_arrival_ticks * 10}m` : "";
        const unitLabel = a.action === "control_line" ? "cells" : "L";
        const resLabel = RESOURCE_META[a.kind]?.label || a.label;
        L.marker([a.lat, a.lon], {
          pane: "ctAgentPane",
          icon: makeAgentIcon(a.kind, a.state, a.id === selectedAgentId, false, heading, a.id),
        })
          .bindTooltip(
            `<b>${a.id}</b> · ${resLabel}<br/>State: ${a.state}${cdStr}${etaStr}<br/>Task: ${taskStr}<br/>Stock: ${a.stock}/${a.capacity} ${unitLabel}`,
            { direction: "top", offset: [0, -12] },
          )
          .on("click", (e) => {
            L.DomEvent.stopPropagation(e);
            selectCbRef.current?.(a.id);
          })
          .addTo(ag);
      }
    }
  }, [
    isControlledSide,
    agents,
    timelineAgents,
    interventions,
    assignments,
    currentStep,
    selectedAgentId,
    deployFleetUnits,
    deployValidation,
    showAgents,
    showRoutes,
    showTrajectories,
    showTargets,
    pathVisibility,
    showAllInterventions,
    showActiveInterventions,
    showAborted,
  ]);

  return mapRef;
}

export default function ContainMaps({
  scenario,
  runResult,
  currentStep,
  basemap,
  onBasemap,
  deployFleet,
  deployValidation,
  deployMode,
  deployKind,
  onMapClickDeploy,
  selectedAgentId,
  onSelectAgent,
}) {
  const [viewMode, setViewMode] = useState("split"); // "split" | "diff" | "avoided"
  const [envKey, setEnvKey] = useState("none");
  const [opacity, setOpacity] = useState(0.86);
  const [layersOpen, setLayersOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [cursorLatLon, setCursorLatLon] = useState(null);

  // Clean Phase 10.8.4+ default layer profile
  const [showBounds, setShowBounds] = useState(true);
  const [showWind, setShowWind] = useState(false);            // OFF by default; compact pill shown
  const [showInitial, setShowInitial] = useState(false);
  const [showAgents, setShowAgents] = useState(true);         // ON by default
  const [showActiveInterventions, setShowActiveInterventions] = useState(true); // current-step only
  const [pathVisibility, setPathVisibility] = useState("selected"); // "off" | "selected" | "all"
  const [showTrajectories, setShowTrajectories] = useState(true);   // independent toggle for travelled paths
  const [showRoutes, setShowRoutes] = useState(true);               // independent toggle for planned routes
  const [showTargets, setShowTargets] = useState(true);             // independent toggle for destination markers
  const [showAllInterventions, setShowAllInterventions] = useState(false); // OFF by default
  const [showAborted, setShowAborted] = useState(true);
  const [showUncBoundary, setShowUncBoundary] = useState(true);
  const [showCtrlBoundary, setShowCtrlBoundary] = useState(true);

  const uncDivRef = useRef(null);
  const ctrlDivRef = useRef(null);
  const syncLockRef = useRef(false);
  const uncMapHolder = useRef(null);
  const ctrlMapHolder = useRef(null);

  const windSummary = useMemo(
    () => summarizeWindField(scenario?.wind_vectors_geojson?.features),
    [scenario?.wind_vectors_geojson],
  );

  // Raw backend URLs
  const envUrl = useMemo(() => {
    if (envKey === "none" || !scenario?.scenario_ref) return null;
    if (!scenario.available_overlays?.includes(envKey)) return null;
    return `/api/v1/contain/interactive/scenarios/${scenario.scenario_ref}/overlay/${envKey}.png`;
  }, [envKey, scenario?.scenario_ref, scenario?.available_overlays]);

  const rawInitUrl = useMemo(() => {
    if (!scenario?.scenario_ref || !(showInitial || !runResult)) return null;
    return `/api/v1/contain/interactive/scenarios/${scenario.scenario_ref}/overlay/initial_fire.png`;
  }, [scenario?.scenario_ref, showInitial, runResult]);

  const rawUncUrl = useMemo(() => {
    if (!runResult?.run_id) return null;
    return `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${currentStep}/overlay/uncontrolled.png`;
  }, [runResult?.run_id, currentStep]);

  const rawCtrlUrl = useMemo(() => {
    if (!runResult?.run_id) return null;
    return `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${currentStep}/overlay/controlled.png`;
  }, [runResult?.run_id, currentStep]);

  const rawRightUrl = useMemo(() => {
    if (!runResult?.run_id) return null;
    const kind = viewMode === "split" ? "controlled" : viewMode;
    return `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${currentStep}/overlay/${kind}.png`;
  }, [runResult?.run_id, currentStep, viewMode]);

  // Semantic palette-remapped URLs (zero backend changes!)
  const semInitUrl = useSemanticUrl(rawInitUrl, "initial");
  const semUncUrl = useSemanticUrl(viewMode === "split" ? rawUncUrl : null, "uncontrolled");
  const semRightUrl = useSemanticUrl(rawRightUrl, viewMode === "split" ? "controlled" : viewMode);

  // Exact mask-derived boundary overlays for Avoided-area mode
  const uncBoundaryUrl = useBoundaryUrl(
    viewMode === "avoided" ? rawUncUrl : null,
    showUncBoundary,
    [255, 72, 45],
    true,
  );
  const ctrlBoundaryUrl = useBoundaryUrl(
    viewMode === "avoided" ? rawCtrlUrl : null,
    showCtrlBoundary,
    [226, 232, 240],
    false,
  );
  const extraRightOverlays = useMemo(() => {
    if (viewMode !== "avoided") return [];
    const arr = [];
    if (uncBoundaryUrl) arr.push({ url: uncBoundaryUrl, opacity: 0.92 });
    if (ctrlBoundaryUrl) arr.push({ url: ctrlBoundaryUrl, opacity: 0.85 });
    return arr;
  }, [viewMode, uncBoundaryUrl, ctrlBoundaryUrl]);

  // Preload next 3 frames + semantic canvases for silky zero-API playback
  useEffect(() => {
    if (!runResult?.run_id) return;
    const maxStep = (runResult.frames_metrics?.length || 1) - 1;
    for (let d = 1; d <= 3; d += 1) {
      const s = currentStep + d;
      if (s > maxStep) break;
      const u1 = `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${s}/overlay/uncontrolled.png`;
      const u2 = `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${s}/overlay/controlled.png`;
      getSemanticOverlayUrl(u1, "uncontrolled").catch(() => {});
      getSemanticOverlayUrl(u2, "controlled").catch(() => {});
    }
  }, [runResult?.run_id, currentStep]);

  const stepAgents = runResult?.timeline_agents?.[currentStep] || null;
  const curMetrics = runResult?.frames_metrics?.[currentStep] || null;

  const uncRef = useSynchronizedMap({
    divRef: uncDivRef,
    basemap,
    scenario,
    overlayUrl: viewMode === "split" ? semUncUrl : null,
    extraOverlays: null,
    envUrl,
    opacity,
    showBounds,
    showWind,
    showInitialUrl: semInitUrl,
    showAgents: false,
    showRoutes: false,
    showTrajectories: false,
    showTargets: false,
    pathVisibility: "off",
    showAllInterventions: false,
    showActiveInterventions: false,
    showAborted: false,
    agents: null,
    timelineAgents: null,
    interventions: null,
    assignments: null,
    currentStep,
    selectedAgentId: null,
    onSelectAgent: null,
    deployFleetUnits: null,
    deployValidation: null,
    deployMode: false,
    deployKind,
    onMapClickDeploy: null,
    isControlledSide: false,
    peerRef: ctrlMapHolder,
    syncLockRef,
    onCursor: setCursorLatLon,
    roleLabel: "Uncontrolled baseline",
  });
  uncMapHolder.current = uncRef.current;

  const ctrlRef = useSynchronizedMap({
    divRef: ctrlDivRef,
    basemap,
    scenario,
    overlayUrl: semRightUrl,
    extraOverlays: extraRightOverlays,
    envUrl,
    opacity,
    showBounds,
    showWind,
    showInitialUrl: semInitUrl,
    showAgents,
    showRoutes,
    showTrajectories,
    showTargets,
    pathVisibility,
    showAllInterventions,
    showActiveInterventions,
    showAborted,
    agents: stepAgents,
    timelineAgents: runResult?.timeline_agents || null,
    interventions: runResult?.interventions || null,
    assignments: runResult?.assignments || null,
    currentStep,
    selectedAgentId,
    onSelectAgent,
    deployFleetUnits: deployFleet?.units || null,
    deployValidation,
    deployMode,
    deployKind,
    onMapClickDeploy,
    isControlledSide: true,
    peerRef: viewMode === "split" ? uncMapHolder : null,
    syncLockRef,
    onCursor: setCursorLatLon,
    roleLabel: viewMode === "split" ? "Controlled simulation" : viewMode === "diff" ? "Difference overlay" : "Avoided area",
  });
  ctrlMapHolder.current = ctrlRef.current;

  // Keep synchronized sizes/tiles when switching view mode or fullscreen — NEVER resets currentStep!
  useEffect(() => {
    const syncLayout = () => {
      const unc = uncRef.current;
      const ctrl = ctrlRef.current;
      syncLockRef.current = true;
      if (viewMode === "split") unc?.invalidateSize({ animate: false, pan: false });
      ctrl?.invalidateSize({ animate: false, pan: false });
      ctrl?.eachLayer((l) => {
        if (typeof l.redraw === "function" && l._url) l.redraw();
      });
      if (viewMode === "split") {
        unc?.eachLayer((l) => {
          if (typeof l.redraw === "function" && l._url) l.redraw();
        });
      }
      if (scenario?.grid?.bounds_wgs84) {
        const [s, w, n, e] = scenario.grid.bounds_wgs84;
        ctrl?.fitBounds([[s, w], [n, e]], { padding: [20, 20], animate: false });
        if (viewMode === "split") {
          unc?.fitBounds([[s, w], [n, e]], { padding: [20, 20], animate: false });
        }
      }
      requestAnimationFrame(() => {
        syncLockRef.current = false;
      });
    };
    let r2 = 0;
    const r1 = requestAnimationFrame(() => {
      r2 = requestAnimationFrame(syncLayout);
    });
    const t1 = setTimeout(syncLayout, 140);
    return () => {
      cancelAnimationFrame(r1);
      if (r2) cancelAnimationFrame(r2);
      clearTimeout(t1);
    };
  }, [viewMode, expanded, scenario?.scenario_ref]);

  useEffect(() => {
    const esc = (e) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);

  const fitScenario = () => {
    if (!scenario?.grid?.bounds_wgs84) return;
    const [s, w, n, e] = scenario.grid.bounds_wgs84;
    ctrlRef.current?.fitBounds([[s, w], [n, e]], { padding: [20, 20], animate: false });
    if (viewMode === "split") {
      uncRef.current?.fitBounds([[s, w], [n, e]], { padding: [20, 20], animate: false });
    }
  };

  return (
    <div className={`ct-map-card ${expanded ? "fullscreen" : ""}`}>
      {/* Clean Map Toolbar */}
      <div className="rf-map-toolbar ct-toolbar">
        <div className="ct-toolbar-group">
          <div className="ct-seg" role="tablist" aria-label="Comparison view mode">
            <button role="tab" aria-selected={viewMode === "split"} className={viewMode === "split" ? "active" : ""} onClick={() => setViewMode("split")}>
              Side-by-side
            </button>
            <button role="tab" aria-selected={viewMode === "diff"} className={viewMode === "diff" ? "active" : ""} onClick={() => setViewMode("diff")}>
              Difference
            </button>
            <button role="tab" aria-selected={viewMode === "avoided"} className={viewMode === "avoided" ? "active" : ""} onClick={() => setViewMode("avoided")}>
              Avoided area
            </button>
          </div>
          <select
            className="rf-mini-select"
            value={envKey}
            onChange={(e) => setEnvKey(e.target.value)}
            aria-label="Environment underlay"
          >
            {ENV_UNDERLAYS.map(([k, l]) => (
              <option key={k} value={k} disabled={k !== "none" && !scenario?.available_overlays?.includes(k)}>
                {l}
              </option>
            ))}
          </select>
          {viewMode === "avoided" && runResult && (
            <div className="ct-bnd-toggles" role="group" aria-label="Avoided view boundaries">
              <button type="button" className={`ct-mini-chip ${showUncBoundary ? "active" : ""}`} onClick={() => setShowUncBoundary((v) => !v)}>
                <i style={{ background: CONTAIN_COLORS.activeFire }} /> Unc. outline
              </button>
              <button type="button" className={`ct-mini-chip ${showCtrlBoundary ? "active" : ""}`} onClick={() => setShowCtrlBoundary((v) => !v)}>
                <i style={{ background: "#e2e8f0" }} /> Ctrl. outline
              </button>
            </div>
          )}
        </div>

        <div className="ct-toolbar-group">
          <div className="ct-seg ct-path-seg" role="group" aria-label="Agent paths visibility">
            {[
              ["off", "Off"],
              ["selected", "Selected"],
              ["all", "All"],
            ].map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                data-testid={`ct-paths-${k}`}
                title={`Agent paths: ${lbl}`}
                className={pathVisibility === k ? "active" : ""}
                onClick={() => setPathVisibility(k)}
              >
                {lbl}
              </button>
            ))}
          </div>

          <button
            className={`rf-tool-btn ${layersOpen ? "active" : ""}`}
            data-testid="ct-layers-btn"
            aria-expanded={layersOpen}
            onClick={() => setLayersOpen((v) => !v)}
          >
            <Layers size={14} /> Layers
          </button>

          <label className="rf-opac">
            <span>Opac.</span>
            <input type="range" min="0.2" max="1" step="0.05" value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} />
          </label>

          <div className="rf-basemaps">
            {Object.entries(BASEMAPS).map(([k, cfg]) => (
              <button key={k} className={basemap === k ? "active" : ""} onClick={() => onBasemap(k)}>
                {cfg.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {deployMode && (
        <div className="ct-deploy-banner" role="status">
          <Crosshair size={14} />
          Click inside the <b>64×64 grid</b> to deploy a <b>{(RESOURCE_META[deployKind]?.label || deployKind)}</b>. Invalid terrain cells are flagged (never silently moved).
        </div>
      )}

      {/* Synchronized Split / Difference / Avoided Map Area */}
      <div className={`ct-maps-wrap ${viewMode === "split" ? "split" : "single"} ${deployMode ? "deploying" : ""}`}>
        <div
          className="ct-map-pane"
          data-testid="ct-map-uncontrolled"
          style={viewMode === "split" ? undefined : { display: "none" }}
        >
          <div className="ct-pane-badge unc">
            <span>Uncontrolled baseline</span>
            <b>{curMetrics ? `${curMetrics.uncontrolled_area_km2.toFixed(2)} km²` : "t0"}</b>
          </div>
          {windSummary && (
            <button
              type="button"
              className={`ct-wind-pill ${showWind ? "active" : ""}`}
              data-testid="ct-wind-pill"
              title="Click to toggle optional sparse wind-field arrows"
              onClick={() => setShowWind((v) => !v)}
            >
              <Navigation
                size={12}
                style={{ transform: `rotate(${windSummary.toDeg.toFixed(1)}deg)` }}
                aria-hidden="true"
              />
              <span>
                Wind ·{" "}
                {windSummary.uniform
                  ? `${windSummary.speedMean.toFixed(1)} m/s`
                  : `${windSummary.speedMin.toFixed(1)}–${windSummary.speedMax.toFixed(1)} (avg ${windSummary.speedMean.toFixed(1)}) m/s`}{" "}
                · Toward {windSummary.cardinalTo}
                {!windSummary.uniform ? " (varies)" : ""}
              </span>
            </button>
          )}
          <div ref={uncDivRef} className="ct-leaflet" />
        </div>

        <div className="ct-map-pane" data-testid="ct-map-controlled">
          <div className={`ct-pane-badge ${viewMode === "split" ? "ctrl" : "diff"}`}>
            <span>
              {viewMode === "split"
                ? "Controlled simulation"
                : viewMode === "diff"
                  ? "Cellwise difference (Unc vs Ctrl)"
                  : "Avoided area"}
            </span>
            <b>
              {curMetrics
                ? viewMode === "split"
                  ? `${curMetrics.controlled_area_km2.toFixed(2)} km²`
                  : `${curMetrics.net_avoided_area_km2 >= 0 ? "+" : ""}${curMetrics.net_avoided_area_km2.toFixed(2)} km² net`
                : "Deploy / t0"}
            </b>
          </div>

          {viewMode !== "split" && windSummary && (
            <button
              type="button"
              className={`ct-wind-pill ${showWind ? "active" : ""}`}
              title="Click to toggle optional sparse wind-field arrows"
              onClick={() => setShowWind((v) => !v)}
            >
              <Navigation size={12} style={{ transform: `rotate(${windSummary.toDeg.toFixed(1)}deg)` }} aria-hidden="true" />
              <span>
                Wind · {windSummary.uniform ? `${windSummary.speedMean.toFixed(1)} m/s` : `avg ${windSummary.speedMean.toFixed(1)} m/s`} · Toward {windSummary.cardinalTo}
              </span>
            </button>
          )}

          {viewMode === "avoided" && curMetrics && (
            <div className="ct-avoided-strip" data-testid="ct-avoided-strip">
              <div>
                <small>Gross avoided</small>
                <b style={{ color: CONTAIN_COLORS.avoided }}>
                  {curMetrics.spatially_avoided_area_km2.toFixed(2)} km² <em>({(curMetrics.spatially_avoided_area_km2 * 100).toFixed(0)} ha)</em>
                </b>
              </div>
              <div>
                <small>Additional (ctrl-only)</small>
                <b style={{ color: curMetrics.spatially_worse_area_km2 > 0 ? CONTAIN_COLORS.worse : undefined }}>
                  {curMetrics.spatially_worse_area_km2.toFixed(2)} km² <em>({(curMetrics.spatially_worse_area_km2 * 100).toFixed(0)} ha)</em>
                </b>
              </div>
              <div>
                <small>Net avoided</small>
                <b style={{ color: curMetrics.net_avoided_area_km2 < 0 ? CONTAIN_COLORS.worse : CONTAIN_COLORS.avoided }}>
                  {curMetrics.net_avoided_area_km2 >= 0 ? "+" : ""}{curMetrics.net_avoided_area_km2.toFixed(2)} km²{" "}
                  <em>({(curMetrics.net_avoided_area_km2 * 100).toFixed(0)} ha)</em>
                </b>
              </div>
            </div>
          )}

          <div ref={ctrlDivRef} className="ct-leaflet" />

          {layersOpen && (
            <aside className="rf-overlay-menu ct-layer-menu" aria-label="Layer visibility" data-testid="ct-layers-menu">
              <div className="rf-om-sep">Fire &amp; environment</div>
              <label><input type="checkbox" checked={showInitial} onChange={(e) => setShowInitial(e.target.checked)} /> Initial fire mask (t0)</label>
              <label><input type="checkbox" checked={showBounds} onChange={(e) => setShowBounds(e.target.checked)} /> 64×64 domain border</label>
              <label><input type="checkbox" checked={showWind} onChange={(e) => setShowWind(e.target.checked)} /> Sparse wind arrows (t0)</label>
              <div className="rf-om-sep">Resources &amp; paths</div>
              <label><input type="checkbox" checked={showAgents} onChange={(e) => setShowAgents(e.target.checked)} /> Agent positions</label>
              <label><input type="checkbox" checked={showTrajectories} onChange={(e) => setShowTrajectories(e.target.checked)} /> Travelled paths (solid)</label>
              <label><input type="checkbox" checked={showRoutes} onChange={(e) => setShowRoutes(e.target.checked)} /> Planned routes (dashed)</label>
              <label><input type="checkbox" checked={showTargets} onChange={(e) => setShowTargets(e.target.checked)} /> Assignment targets</label>
              <div className="rf-om-sep">Intervention markers</div>
              <label><input type="checkbox" checked={showActiveInterventions} onChange={(e) => setShowActiveInterventions(e.target.checked)} /> Active step markers</label>
              <label><input type="checkbox" checked={showAllInterventions} onChange={(e) => setShowAllInterventions(e.target.checked)} /> Full history markers</label>
              <label><input type="checkbox" checked={showAborted} onChange={(e) => setShowAborted(e.target.checked)} /> Aborted / expired (with history)</label>
            </aside>
          )}

          <div className="controls">
            <button aria-label="Toggle full map" onClick={() => setExpanded((v) => !v)}>
              {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
            </button>
            <div>
              <button aria-label="Zoom in" onClick={() => ctrlRef.current?.zoomIn()}><Plus size={16} /></button>
              <button aria-label="Zoom out" onClick={() => ctrlRef.current?.zoomOut()}><Minus size={16} /></button>
            </div>
            <button aria-label="Fit to scenario" onClick={fitScenario}><LocateFixed size={16} /></button>
          </div>
        </div>
      </div>

      {/* Consistent Semantic Legend with Tooltips */}
      <div className="ct-legend" aria-label="Containment map legend">
        {viewMode === "split" ? (
          <>
            <span title={LEGEND_TOOLTIPS.activeFire}><i style={{ background: CONTAIN_COLORS.activeFire }} /> Active fire</span>
            <span title={LEGEND_TOOLTIPS.burned}><i style={{ background: CONTAIN_COLORS.burned, border: `1px solid ${CONTAIN_COLORS.burnedEdge}` }} /> Previously burned</span>
          </>
        ) : (
          <>
            <span title={LEGEND_TOOLTIPS.avoided}><i style={{ background: CONTAIN_COLORS.avoided }} /> Avoided (unc-only)</span>
            <span title={LEGEND_TOOLTIPS.worse}><i style={{ background: CONTAIN_COLORS.worse }} /> Additional (ctrl-only)</span>
            {viewMode === "diff" && <span title={LEGEND_TOOLTIPS.bothAffected}><i style={{ background: CONTAIN_COLORS.bothAffected, border: `1px solid ${CONTAIN_COLORS.burnedEdge}` }} /> Both affected</span>}
          </>
        )}
        <span title={LEGEND_TOOLTIPS.fireline}><i style={{ background: CONTAIN_COLORS.fireline }} /> Fireline</span>
        <span title={LEGEND_TOOLTIPS.water}><i style={{ background: CONTAIN_COLORS.water }} /> Water</span>
        <span title={LEGEND_TOOLTIPS.retardant}><i style={{ background: CONTAIN_COLORS.retardant }} /> Retardant</span>
        {showWind && scenario?.wind_vectors_geojson?.features?.length > 0 && (
          <span title="Wind blowing toward arrow direction (t0)"><WindArrowLegendIcon color="#7fd4ff" /> Wind</span>
        )}
        <span className="ct-coords-inline">
          {cursorLatLon ? `${cursorLatLon[0]}, ${cursorLatLon[1]} · ` : ""}
          {scenario?.grid ? `${scenario.grid.crs} · 64×64 @ 100 m` : ""}
        </span>
      </div>
    </div>
  );
}
