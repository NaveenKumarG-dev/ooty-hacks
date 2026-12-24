import React from "react";
import L from "leaflet";

/**
 * Shared directional wind-vector renderer for Leaflet Web Mercator maps.
 *
 * Conventions:
 * - Backend GeoJSON LineString coordinates run from tail `[lon0, lat0]` toward tip `[lon1, lat1]`,
 *   already converted from meteorological FROM true north to TO true north along WGS84 geodesics.
 * - Because Web Mercator (EPSG:3857) is conformal, screen-space angle computed with
 *   `map.project(..., 16)` is invariant across zoom levels and keeps arrowheads aligned cleanly
 *   with each arrow shaft with zero circular endpoint markers.
 */

export function computeWindScreenAngleDeg(map, lat0, lon0, lat1, lon1) {
  const refZoom = 16;
  const p0 = map.project([lat0, lon0], refZoom);
  const p1 = map.project([lat1, lon1], refZoom);
  const dx = p1.x - p0.x;
  const dy = p1.y - p0.y;
  if (Math.hypot(dx, dy) < 1e-6) return 0;
  return (Math.atan2(dy, dx) * 180) / Math.PI;
}

function arrowheadScaleForZoom(map, lat0, lon0, lat1, lon1) {
  const z = map.getZoom();
  const p0 = map.project([lat0, lon0], z);
  const p1 = map.project([lat1, lon1], z);
  const lenPx = Math.hypot(p1.x - p0.x, p1.y - p0.y);
  // Crisp readable arrowhead: scales smoothly so tips remain unmistakably triangular across zoom levels.
  if (lenPx <= 10) return 0.78;
  if (lenPx <= 22) return 0.78 + ((lenPx - 10) / 12) * 0.28;
  return Math.min(1.32, 1.06 + (Math.min(lenPx, 80) - 22) / 220);
}

function buildArrowheadSvg(angleDeg, scale, color, strokeColor) {
  // Tip sits exactly at SVG origin (0, 0), mapped to iconAnchor [12, 8] in a 16x16 box.
  return `<svg class="fl-wind-arrow-svg" width="16" height="16" viewBox="-12 -8 16 16" aria-hidden="true">
    <path d="M-10,-5 L0,0 L-10,5 L-7.1,0 Z"
      fill="${color}"
      stroke="${strokeColor}"
      stroke-width="0.95"
      stroke-linejoin="round"
      transform="rotate(${angleDeg.toFixed(2)}) scale(${scale.toFixed(3)})" />
  </svg>`;
}

export function renderWindVectors(map, layerGroup, features, options = {}) {
  if (!map || !layerGroup) return () => {};
  layerGroup.clearLayers();
  if (!Array.isArray(features) || !features.length) return () => {};

  const color = options.color || "#7fd4ff";
  const strokeColor = options.strokeColor || "#09111c";
  const weight = options.weight ?? 2.1;
  const opacity = options.opacity ?? 0.9;
  const pane = options.pane;
  const maxLengthPx = Number.isFinite(options.maxLengthPx) ? options.maxLengthPx : null;
  const minLengthPx = Number.isFinite(options.minLengthPx) ? options.minLengthPx : 0;
  const stride = Math.max(1, Number(options.stride) || 1);

  const heads = [];
  const items = [];

  for (let i = 0; i < features.length; i += stride) {
    const feat = features[i];
    const coords = feat?.geometry?.coordinates;
    if (!Array.isArray(coords) || coords.length < 2) continue;
    const [lon0, lat0] = coords[0];
    const [lon1, lat1] = coords[1];
    if (![lon0, lat0, lon1, lat1].every(Number.isFinite)) continue;

    const props = feat.properties || {};
    const ws = props.wind_speed_ms;
    const wdFrom = props.wind_dir_from_deg;
    const wdTo = props.wind_to_deg ?? ((Number(wdFrom) + 180) % 360);
    const tipText = `Wind ${ws} m/s · FROM ${wdFrom}° → TO ${typeof wdTo === "number" ? wdTo.toFixed(1).replace(/\.0$/, "") : wdTo}°`;
    const angleDeg = computeWindScreenAngleDeg(map, lat0, lon0, lat1, lon1);
    items.push({ lat0, lon0, lat1, lon1, tipText, angleDeg });
  }

  const clampEndpoint = (it) => {
    if (!maxLengthPx && !minLengthPx) return [it.lat1, it.lon1];
    const z = map.getZoom();
    const p0 = map.project([it.lat0, it.lon0], z);
    const p1 = map.project([it.lat1, it.lon1], z);
    const dx = p1.x - p0.x;
    const dy = p1.y - p0.y;
    const len = Math.hypot(dx, dy);
    if (len < 1e-6) return [it.lat1, it.lon1];
    let targetLen = len;
    if (maxLengthPx && targetLen > maxLengthPx) targetLen = maxLengthPx;
    if (minLengthPx && targetLen < minLengthPx) targetLen = minLengthPx;
    if (Math.abs(targetLen - len) < 0.5) return [it.lat1, it.lon1];
    const k = targetLen / len;
    const ll = map.unproject([p0.x + dx * k, p0.y + dy * k], z);
    return [ll.lat, ll.lng];
  };

  for (const it of items) {
    const [tipLat, tipLon] = clampEndpoint(it);
    const shaftOpts = { color, weight, opacity, lineCap: "round" };
    if (pane) shaftOpts.pane = pane;

    const line = L.polyline(
      [
        [it.lat0, it.lon0],
        [tipLat, tipLon],
      ],
      shaftOpts,
    )
      .bindTooltip(it.tipText)
      .addTo(layerGroup);

    const scale = arrowheadScaleForZoom(map, it.lat0, it.lon0, tipLat, tipLon);

    const markerOpts = {
      icon: L.divIcon({
        className: "fl-wind-arrowhead",
        html: buildArrowheadSvg(it.angleDeg, scale, color, strokeColor),
        iconSize: [16, 16],
        iconAnchor: [12, 8],
      }),
      interactive: true,
      keyboard: false,
      title: "",
    };
    if (pane) markerOpts.pane = pane;

    const marker = L.marker([tipLat, tipLon], markerOpts)
      .bindTooltip(it.tipText)
      .addTo(layerGroup);

    heads.push({ marker, line, ...it });
  }

  const updateScales = () => {
    for (const h of heads) {
      const [tipLat, tipLon] = clampEndpoint(h);
      if (maxLengthPx || minLengthPx) {
        h.line.setLatLngs([[h.lat0, h.lon0], [tipLat, tipLon]]);
        h.marker.setLatLng([tipLat, tipLon]);
      }
      const el = h.marker.getElement();
      const path = el?.querySelector("path");
      if (!path) continue;
      const scale = arrowheadScaleForZoom(map, h.lat0, h.lon0, tipLat, tipLon);
      path.setAttribute(
        "transform",
        `rotate(${h.angleDeg.toFixed(2)}) scale(${scale.toFixed(3)})`,
      );
    }
  };

  map.on("zoomend", updateScales);
  return () => {
    map.off("zoomend", updateScales);
  };
}

export function WindArrowLegendIcon({ color = "#7fd4ff" }) {
  return (
    <svg
      className="fl-wind-legend-icon"
      viewBox="0 0 22 10"
      width="20"
      height="10"
      aria-hidden="true"
    >
      <line
        x1="1"
        y1="5"
        x2="15"
        y2="5"
        stroke={color}
        strokeWidth="2"
        strokeLinecap="round"
      />
      <path d="M12,1.2 L20.5,5 L12,8.8 L14.4,5 Z" fill={color} />
    </svg>
  );
}
