import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Layers, LocateFixed, Maximize2, Minus, Plus, Minimize2, Crosshair } from "lucide-react";
import { WindArrowLegendIcon, renderWindVectors } from "./windVectors";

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

const AGENT_SHAPE_SVG = {
  hand_crew: (c) => `<rect x="4" y="4" width="14" height="14" rx="3" fill="${c}" stroke="#09111c" stroke-width="1.8"/><path d="M8 15 L11 7 L14 15" fill="none" stroke="#09111c" stroke-width="1.8" stroke-linecap="round"/>`,
  dozer: (c) => `<polygon points="11,2 20,7 20,15 11,20 2,15 2,7" fill="${c}" stroke="#09111c" stroke-width="1.8"/><rect x="7" y="8" width="8" height="6" fill="#09111c" rx="1"/>`,
  engine: (c) => `<circle cx="11" cy="11" r="8.5" fill="${c}" stroke="#09111c" stroke-width="1.8"/><path d="M11 6.2 C13.5 9.2 14.5 10.6 14.5 12.1 A3.5 3.5 0 0 1 7.5 12.1 C7.5 10.6 8.5 9.2 11 6.2 Z" fill="#09111c"/>`,
  helicopter: (c) => `<polygon points="11,2 20,11 11,20 2,11" fill="${c}" stroke="#09111c" stroke-width="1.8"/><line x1="6.5" y1="11" x2="15.5" y2="11" stroke="#09111c" stroke-width="2" stroke-linecap="round"/><line x1="11" y1="6.5" x2="11" y2="15.5" stroke="#09111c" stroke-width="2" stroke-linecap="round"/>`,
  air_tanker: (c) => `<polygon points="11,1.5 20.5,19 11,14.5 1.5,19" fill="${c}" stroke="#09111c" stroke-width="1.7" stroke-linejoin="round"/>`,
};

function makeAgentIcon(kind, color, state, selected, invalid = false) {
  const fn = AGENT_SHAPE_SVG[kind] || AGENT_SHAPE_SVG.engine;
  const ring = invalid
    ? `<circle cx="11" cy="11" r="10.5" fill="none" stroke="#ff3b30" stroke-width="2.2" stroke-dasharray="3 2"/>`
    : selected
      ? `<circle cx="11" cy="11" r="10.5" fill="none" stroke="#ffffff" stroke-width="2.1"/>`
      : "";
  const dim = state === "out_of_service" ? "opacity:0.45;filter:grayscale(0.9);" : state === "exhausted" ? "opacity:0.7;" : "";
  const size = selected ? 26 : 22;
  return L.divIcon({
    className: "ct-agent-icon",
    html: `<svg width="${size}" height="${size}" viewBox="0 0 22 22" style="display:block;overflow:visible;${dim}">${ring}${fn(invalid ? "#ff453a" : color)}</svg>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function makeInterventionIcon(actionType, status) {
  const color =
    status === "aborted" || status === "expired" || status === "failed"
      ? "#ff6b6b"
      : actionType === "control_line"
        ? "#38e8c6"
        : actionType === "retardant"
          ? "#e85cb8"
          : "#48baff";
  const sym =
    status === "aborted" || status === "expired" || status === "failed"
      ? `<path d="M2.5 2.5 L9.5 9.5 M9.5 2.5 L2.5 9.5" stroke="${color}" stroke-width="2" stroke-linecap="round"/>`
      : actionType === "control_line"
        ? `<rect x="2" y="2" width="8" height="8" rx="1" fill="${color}" stroke="#09111c" stroke-width="1"/>`
        : actionType === "retardant"
          ? `<polygon points="6,1 11,6 6,11 1,6" fill="${color}" stroke="#09111c" stroke-width="1"/>`
          : `<circle cx="6" cy="6" r="4.2" fill="${color}" stroke="#09111c" stroke-width="1"/>`;
  return L.divIcon({
    className: "ct-int-icon",
    html: `<svg width="12" height="12" viewBox="0 0 12 12" style="display:block;overflow:visible">${sym}</svg>`,
    iconSize: [12, 12],
    iconAnchor: [6, 6],
  });
}

function useSynchronizedMap({
  divRef,
  basemap,
  scenario,
  overlayUrl,
  envUrl,
  opacity,
  showBounds,
  showWind,
  showInitial,
  showAgents,
  showRoutes,
  showTrajectories,
  showInterventions,
  agents,
  unitTrajectories,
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
    windPane.style.zIndex = "610";
    const pathPane = map.createPane("ctPathPane");
    pathPane.style.zIndex = "540";
    const intPane = map.createPane("ctIntPane");
    intPane.style.zIndex = "580";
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
      }
    });

    const ro = new ResizeObserver(() => map.invalidateSize(false));
    ro.observe(divRef.current);

    mapRef.current = map;
    return () => {
      ro.disconnect();
      map.remove();
      mapRef.current = null;
      baseLayerRef.current = null;
      envOvRef.current = null;
      initOvRef.current = null;
      frameOvRef.current = null;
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

  // Bounds polygon + wind arrows
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const bg = boundsGroupRef.current;
    bg.clearLayers();
    if (showBounds && scenario?.grid?.window_geojson) {
      L.geoJSON(scenario.grid.window_geojson, {
        style: { color: "#ff804a", weight: 2, fillOpacity: 0, opacity: 0.92 },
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
            weight: 1.9,
            opacity: 0.88,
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
        opacity: Math.min(0.82, opacity),
        interactive: false,
        className: "rf-crisp-img",
      }).addTo(map);
    }
  }, [envUrl, scenario?.scenario_ref, opacity]);

  // Initial fire overlay
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (initOvRef.current) {
      map.removeLayer(initOvRef.current);
      initOvRef.current = null;
    }
    if (showInitial && scenario?.scenario_ref && scenario?.grid?.bounds_wgs84) {
      const [s, w, n, e] = scenario.grid.bounds_wgs84;
      const url = `/api/v1/contain/interactive/scenarios/${scenario.scenario_ref}/overlay/initial_fire.png`;
      initOvRef.current = L.imageOverlay(url, [[s, w], [n, e]], {
        opacity: 0.55,
        interactive: false,
        className: "rf-crisp-img",
      }).addTo(map);
    }
  }, [showInitial, scenario?.scenario_ref]);

  // Dynamic frame overlay (uncontrolled, controlled, diff, avoided)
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
        className: "rf-crisp-img",
      }).addTo(map);
    }
  }, [overlayUrl, scenario?.scenario_ref, opacity]);

  // Routes, trajectories, interventions, and agent markers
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
        const color = {
          hand_crew: "#38e8c6",
          dozer: "#f5b041",
          engine: "#58a6ff",
          helicopter: "#b78bff",
          air_tanker: "#ff6bb5",
        }[u.kind] || "#58a6ff";
        const issueMsg = vu.valid ? "Valid deployment" : `INVALID: ${vu.issues.join(" ")}`;
        L.marker([vu.lat, vu.lon], {
          pane: "ctAgentPane",
          icon: makeAgentIcon(u.kind, color, "idle", u.id === selectedAgentId, !vu.valid),
        })
          .bindTooltip(`${u.id} (${vu.label}) · (${u.row}, ${u.col}) · ${issueMsg}`)
          .on("click", () => selectCbRef.current?.(u.id))
          .addTo(ag);
      }
      return;
    }

    if (!agents) return;

    // Trajectories (actual travelled path recorded by simulation)
    if (showTrajectories && unitTrajectories) {
      for (const a of agents) {
        const full = unitTrajectories[a.id];
        if (!full || full.length < 2) continue;
        // Slice trajectory up to current agent pos cleanly
        const pts = [];
        for (const p of full) {
          pts.push(p);
          if (Math.abs(p[0] - a.lat) < 1e-5 && Math.abs(p[1] - a.lon) < 1e-5 && currentStep > 0) {
            break;
          }
        }
        if (pts.length >= 2) {
          L.polyline(pts, {
            pane: "ctPathPane",
            color: a.color,
            weight: 2.0,
            opacity: 0.65,
          }).addTo(pg);
        }
      }
    }

    // Planned routes & assigned targets
    if (showRoutes) {
      for (const a of agents) {
        if (a.planned_route_wgs84?.length) {
          const pts = [[a.lat, a.lon], ...a.planned_route_wgs84];
          L.polyline(pts, {
            pane: "ctPathPane",
            color: a.color,
            weight: 2.0,
            opacity: 0.85,
            dashArray: "5 4",
          })
            .bindTooltip(`${a.id} planned route (${a.planned_route_wgs84.length} cells)`)
            .addTo(pg);
        }
        if (a.active_task && Number.isFinite(a.active_task.target_lat)) {
          L.circleMarker([a.active_task.target_lat, a.active_task.target_lon], {
            pane: "ctIntPane",
            radius: 5.5,
            color: a.color,
            weight: 2,
            fillOpacity: 0.15,
            dashArray: "2 2",
          })
            .bindTooltip(`Assigned: ${a.id} → ${a.active_task.action} (${a.active_task.purpose})`)
            .addTo(ig);
        }
      }
    }

    // Executed & aborted/expired interventions up to currentStep
    if (showInterventions) {
      for (const ev of interventions || []) {
        if (ev.step_index > currentStep) continue;
        L.marker([ev.lat, ev.lon], {
          pane: "ctIntPane",
          icon: makeInterventionIcon(ev.action_type, "executed"),
        })
          .bindTooltip(
            `Executed ${ev.action_type} · ${ev.agent_id} @ step ${ev.step_index} (+${ev.time_min}m)`,
          )
          .addTo(ig);
      }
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

    // Live agent markers
    if (showAgents) {
      for (const a of agents) {
        const taskStr = a.active_task
          ? `${a.active_task.action} (${a.active_task.progress}/${a.active_task.duration})`
          : "None";
        const cdStr = a.cooldown_remaining_min > 0 ? ` · CD ${a.cooldown_remaining_min}m` : "";
        const etaStr = a.eta_arrival_ticks != null ? ` · ETA ${a.eta_arrival_ticks * 10}m` : "";
        const unitLabel = a.action === "control_line" ? "cells" : "L";
        L.marker([a.lat, a.lon], {
          pane: "ctAgentPane",
          icon: makeAgentIcon(a.kind, a.color, a.state, a.id === selectedAgentId),
        })
          .bindTooltip(
            `<b>${a.id}</b> (${a.label})<br/>State: ${a.state}${cdStr}${etaStr}<br/>Task: ${taskStr}<br/>Stock: ${a.stock}/${a.capacity} ${unitLabel}`,
            { direction: "top", offset: [0, -10] },
          )
          .on("click", () => selectCbRef.current?.(a.id))
          .addTo(ag);
      }
    }
  }, [
    isControlledSide,
    agents,
    unitTrajectories,
    interventions,
    assignments,
    currentStep,
    selectedAgentId,
    deployFleetUnits,
    deployValidation,
    showAgents,
    showRoutes,
    showTrajectories,
    showInterventions,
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
  const [opacity, setOpacity] = useState(0.84);
  const [layersOpen, setLayersOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [cursorLatLon, setCursorLatLon] = useState(null);

  const [showBounds, setShowBounds] = useState(true);
  const [showWind, setShowWind] = useState(true);
  const [showInitial, setShowInitial] = useState(false);
  const [showAgents, setShowAgents] = useState(true);
  const [showRoutes, setShowRoutes] = useState(true);
  const [showTrajectories, setShowTrajectories] = useState(true);
  const [showInterventions, setShowInterventions] = useState(true);

  const uncDivRef = useRef(null);
  const ctrlDivRef = useRef(null);
  const syncLockRef = useRef(false);
  const uncMapHolder = useRef(null);
  const ctrlMapHolder = useRef(null);

  // Build overlay URLs cleanly (cached by browser headers)
  const envUrl = useMemo(() => {
    if (envKey === "none" || !scenario?.scenario_ref) return null;
    if (!scenario.available_overlays?.includes(envKey)) return null;
    return `/api/v1/contain/interactive/scenarios/${scenario.scenario_ref}/overlay/${envKey}.png`;
  }, [envKey, scenario?.scenario_ref, scenario?.available_overlays]);

  const uncUrl = useMemo(() => {
    if (!runResult?.run_id) return null;
    return `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${currentStep}/overlay/uncontrolled.png`;
  }, [runResult?.run_id, currentStep]);

  const ctrlUrl = useMemo(() => {
    if (!runResult?.run_id) return null;
    const kind = viewMode === "split" ? "controlled" : viewMode;
    return `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${currentStep}/overlay/${kind}.png`;
  }, [runResult?.run_id, currentStep, viewMode]);

  // Subtle preload next 3 frames for silky playback (zero API JSON calls!)
  useEffect(() => {
    if (!runResult?.run_id) return;
    const maxStep = (runResult.frames_metrics?.length || 1) - 1;
    for (let d = 1; d <= 3; d += 1) {
      const s = currentStep + d;
      if (s > maxStep) break;
      const img1 = new Image();
      img1.src = `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${s}/overlay/uncontrolled.png`;
      const img2 = new Image();
      img2.src = `/api/v1/contain/interactive/runs/${runResult.run_id}/frames/${s}/overlay/controlled.png`;
    }
  }, [runResult?.run_id, currentStep]);

  const stepAgents = runResult?.timeline_agents?.[currentStep] || null;
  const curMetrics = runResult?.frames_metrics?.[currentStep] || null;

  const uncRef = useSynchronizedMap({
    divRef: uncDivRef,
    basemap,
    scenario,
    overlayUrl: viewMode === "split" ? uncUrl : null,
    envUrl,
    opacity,
    showBounds,
    showWind,
    showInitial: showInitial || !runResult,
    showAgents: false,
    showRoutes: false,
    showTrajectories: false,
    showInterventions: false,
    agents: null,
    unitTrajectories: null,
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
    overlayUrl: ctrlUrl,
    envUrl,
    opacity,
    showBounds,
    showWind,
    showInitial: showInitial || !runResult,
    showAgents,
    showRoutes,
    showTrajectories,
    showInterventions,
    agents: stepAgents,
    unitTrajectories: runResult?.unit_trajectories || null,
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
    roleLabel: viewMode === "split" ? "Controlled containment" : "Difference / avoided",
  });
  ctrlMapHolder.current = ctrlRef.current;

  // Invalidate map sizes & redraw basemap tiles cleanly when switching split vs single or fullscreen
  useEffect(() => {
    const syncLayout = () => {
      const unc = uncRef.current;
      const ctrl = ctrlRef.current;
      syncLockRef.current = true;
      if (viewMode === "split") {
        unc?.invalidateSize({ animate: false, pan: false });
      }
      ctrl?.invalidateSize({ animate: false, pan: false });
      // Force Leaflet tile layers to request newly exposed tiles after width doubles (split -> diff/avoided)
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
    ctrlRef.current?.fitBounds([[s, w], [n, e]], { padding: [20, 20] });
    if (viewMode === "split") {
      uncRef.current?.fitBounds([[s, w], [n, e]], { padding: [20, 20] });
    }
  };

  return (
    <div className={`ct-map-card ${expanded ? "fullscreen" : ""}`}>
      {/* Toolbar */}
      <div className="rf-map-toolbar ct-toolbar">
        <div className="ct-toolbar-group">
          <div className="ct-seg" role="tablist" aria-label="Comparison view mode">
            <button
              role="tab"
              aria-selected={viewMode === "split"}
              className={viewMode === "split" ? "active" : ""}
              onClick={() => setViewMode("split")}
            >
              Side-by-side
            </button>
            <button
              role="tab"
              aria-selected={viewMode === "diff"}
              className={viewMode === "diff" ? "active" : ""}
              onClick={() => setViewMode("diff")}
            >
              Diff overlay
            </button>
            <button
              role="tab"
              aria-selected={viewMode === "avoided"}
              className={viewMode === "avoided" ? "active" : ""}
              onClick={() => setViewMode("avoided")}
            >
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
              <option
                key={k}
                value={k}
                disabled={k !== "none" && !scenario?.available_overlays?.includes(k)}
              >
                {l}
              </option>
            ))}
          </select>
        </div>

        <div className="ct-toolbar-group">
          <button
            className={`rf-tool-btn ${layersOpen ? "active" : ""}`}
            onClick={() => setLayersOpen((v) => !v)}
          >
            <Layers size={14} /> Layers
          </button>

          <label className="rf-opac">
            <span>Opac.</span>
            <input
              type="range"
              min="0.15"
              max="1"
              step="0.05"
              value={opacity}
              onChange={(e) => setOpacity(Number(e.target.value))}
            />
          </label>

          <div className="rf-basemaps">
            {Object.entries(BASEMAPS).map(([k, cfg]) => (
              <button
                key={k}
                className={basemap === k ? "active" : ""}
                onClick={() => onBasemap(k)}
              >
                {cfg.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {deployMode && (
        <div className="ct-deploy-banner" role="status">
          <Crosshair size={14} />
          Click anywhere inside the <b>64×64 grid</b> on the{" "}
          {viewMode === "split" ? "Controlled (right)" : "main"} map to deploy a{" "}
          <b>{deployKind.replace("_", " ")}</b>. Invalid terrain cells will be flagged (never silently moved).
        </div>
      )}

      {/* Dual Synchronized Maps / Single Diff Map — keep BOTH panes mounted so Leaflet never detaches */}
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
          <div ref={uncDivRef} className="ct-leaflet" />
        </div>

        <div className="ct-map-pane" data-testid="ct-map-controlled">
          <div className={`ct-pane-badge ${viewMode === "split" ? "ctrl" : "diff"}`}>
            <span>
              {viewMode === "split"
                ? `Controlled (${runResult?.configuration?.effective_policy || "preview"})`
                : viewMode === "diff"
                  ? "Difference: Uncontrolled vs Controlled"
                  : "Simulated avoided / worse cells"}
            </span>
            <b>
              {curMetrics
                ? viewMode === "split"
                  ? `${curMetrics.controlled_area_km2.toFixed(2)} km²`
                  : `${curMetrics.net_avoided_area_km2 >= 0 ? "+" : ""}${curMetrics.net_avoided_area_km2.toFixed(2)} km² net`
                : "Deploy / t0"}
            </b>
          </div>
          <div ref={ctrlDivRef} className="ct-leaflet" />

          {layersOpen && (
            <aside className="rf-overlay-menu ct-layer-menu" aria-label="Layer visibility">
              <div className="rf-om-sep">Fire & domain</div>
              <label><input type="checkbox" checked={showInitial} onChange={(e) => setShowInitial(e.target.checked)} /> Initial fire mask (t0)</label>
              <label><input type="checkbox" checked={showBounds} onChange={(e) => setShowBounds(e.target.checked)} /> 64×64 domain border</label>
              <label><input type="checkbox" checked={showWind} onChange={(e) => setShowWind(e.target.checked)} /> Wind arrows (t0)</label>
              <div className="rf-om-sep">Autonomous agents</div>
              <label><input type="checkbox" checked={showAgents} onChange={(e) => setShowAgents(e.target.checked)} /> Agent positions</label>
              <label><input type="checkbox" checked={showRoutes} onChange={(e) => setShowRoutes(e.target.checked)} /> Planned routes & targets</label>
              <label><input type="checkbox" checked={showTrajectories} onChange={(e) => setShowTrajectories(e.target.checked)} /> Travelled trajectories</label>
              <label><input type="checkbox" checked={showInterventions} onChange={(e) => setShowInterventions(e.target.checked)} /> Executed / aborted actions</label>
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

      {/* Persistent Dynamic Legend */}
      <div className="ct-legend" aria-label="Containment map legend">
        {viewMode === "split" ? (
          <>
            <span><i style={{ background: "#ff3e24" }} /> Active burning</span>
            <span><i style={{ background: "#9e482a" }} /> Burned / cumulative</span>
          </>
        ) : (
          <>
            <span><i style={{ background: "#2ee6b6" }} /> Avoided by control</span>
            <span><i style={{ background: "#ff5666" }} /> Worse under control</span>
            {viewMode === "diff" && <span><i style={{ background: "#b46038" }} /> Both affected</span>}
          </>
        )}
        <span><i style={{ background: "#38e8c6" }} /> Line</span>
        <span><i style={{ background: "#48baff" }} /> Water</span>
        <span><i style={{ background: "#e85cb8" }} /> Retardant</span>
        {showInterventions && runResult && <span><i style={{ background: "#ff6b6b" }} /> Aborted/exp</span>}
        {showWind && scenario?.wind_vectors_geojson?.features?.length > 0 && (
          <span><WindArrowLegendIcon color="#7fd4ff" /> Wind</span>
        )}
        <span className="ct-coords-inline">
          {cursorLatLon ? `${cursorLatLon[0]}, ${cursorLatLon[1]}` : ""}
          {scenario?.grid ? ` · ${scenario.grid.crs} · 64×64 @ 100 m` : ""}
        </span>
      </div>
    </div>
  );
}
