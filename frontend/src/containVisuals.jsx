import React from "react";

/**
 * Phase 10.8.4 presentation-layer semantic colors, vector resource iconography,
 * wind summary helper, and mask-exact RGBA overlay recoloring.
 *
 * Strictly visual — never modifies simulation masks, areas, or scientific outputs.
 */

export const CONTAIN_COLORS = {
  activeFire: "#FF482D",
  burned: "#717780",
  burnedEdge: "#A1A1AA",
  avoided: "#28D9A0",
  fireline: "#31C9EA",
  water: "#3995FF",
  retardant: "#C084FC",
  worse: "#DB2777",
  bothAffected: "#717780",
  initialSlate: "#94A3B8",
};

export const RESOURCE_META = {
  hand_crew: { label: "Hand crew", accent: "#34D399" },
  dozer: { label: "Dozer", accent: "#FBBF24" },
  engine: { label: "Fire engine", accent: "#60A5FA" },
  helicopter: { label: "Helicopter", accent: "#A78BFA" },
  air_tanker: { label: "Air tanker", accent: "#F472B6" },
};

export const LEGEND_TOOLTIPS = {
  activeFire: "Cells currently burning in the simulation.",
  burned: "Cells that have already burned and are no longer actively burning.",
  fireline: "Modelled fuel barriers constructed by firefighting resources (cell-based mask).",
  water: "Cells receiving simulated water suppression (cumulative footprint; effect decays).",
  retardant: "Cells receiving simulated fire-retardant treatment (cumulative footprint; effect decays).",
  avoided: "Cells affected in the uncontrolled simulation but not the controlled simulation.",
  worse: "Cells affected in the controlled simulation but not the uncontrolled simulation.",
  bothAffected: "Cells affected in both uncontrolled and controlled simulations.",
};

// Crisp recognizable silhouettes on a 24×24 viewBox (white foreground on dark backing badge)
const ICON_PATHS = {
  // Hand crew: wildfire firefighter / helmet + Pulaski-style figure silhouette
  hand_crew: (c) =>
    `<circle cx="12" cy="7.2" r="2.6" fill="#f8fafc"/>` +
    `<path d="M7.6 18.2v-3.2c0-1.9 1.6-3.4 3.5-3.4h1.8c1.9 0 3.5 1.5 3.5 3.4v3.2" fill="none" stroke="#f8fafc" stroke-width="1.9" stroke-linecap="round"/>` +
    `<path d="M16.8 6.4l1.6 12.2M15 7.4l3.5-1.1" fill="none" stroke="${c}" stroke-width="1.6" stroke-linecap="round"/>`,
  // Dozer: tracked crawler chassis + front blade
  dozer: (c) =>
    `<rect x="5" y="13.2" width="11.2" height="4.2" rx="2.1" fill="#f8fafc"/>` +
    `<path d="M7 13.2V9.8c0-.7.6-1.2 1.2-1.2h4.2l1.6 4.6" fill="${c}"/>` +
    `<path d="M17.2 10.6c1.6.9 2.2 3 1.4 5.5l-.8 1.5" fill="none" stroke="#f8fafc" stroke-width="2" stroke-linecap="round"/>` +
    `<line x1="15.8" y1="15" x2="17.8" y2="14.2" stroke="${c}" stroke-width="1.4"/>`,
  // Fire engine: tanker/pumper truck cab + pump body + wheels
  engine: (c) =>
    `<path d="M4.2 9.4h9.4v5.8H4.2z" fill="${c}" rx="1"/>` +
    `<path d="M13.6 10.8h3.7l2.1 2.4v2h-5.8z" fill="#f8fafc"/>` +
    `<circle cx="7.4" cy="16.4" r="1.7" fill="#0b1320" stroke="#f8fafc" stroke-width="1.3"/>` +
    `<circle cx="16.2" cy="16.4" r="1.7" fill="#0b1320" stroke="#f8fafc" stroke-width="1.3"/>` +
    `<rect x="14.7" y="9.1" width="1.8" height="1.3" rx=".5" fill="#FF482D"/>`,
  // Helicopter: rotorcraft fuselage + main rotor + tail boom
  helicopter: (c) =>
    `<line x1="5" y1="6.8" x2="18.2" y2="6.8" stroke="#f8fafc" stroke-width="1.8" stroke-linecap="round"/>` +
    `<line x1="11.6" y1="6.8" x2="11.6" y2="9.4" stroke="#f8fafc" stroke-width="1.5"/>` +
    `<ellipse cx="12.2" cy="12" rx="4.4" ry="2.8" fill="${c}"/>` +
    `<path d="M16.2 11.7l4-.8v2.2l-1.4-.4" fill="none" stroke="#f8fafc" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>` +
    `<path d="M8.4 16.8h7.6M10.2 14.5v2.3M14.2 14.5v2.3" fill="none" stroke="#f8fafc" stroke-width="1.4" stroke-linecap="round"/>`,
  // Air tanker: fixed-wing airtanker top-down silhouette (rotated by heading when moving)
  air_tanker: (c) =>
    `<path d="M12 4.2c.9 0 1.4 1.3 1.4 2.8v3l6.2 3.1v1.7l-6.2-1.5v3.2l2.1 1.7v1.2L12 18.4l-3.5 1v-1.2l2.1-1.7v-3.2L4.4 14.8v-1.7L10.6 10V7c0-1.5.5-2.8 1.4-2.8z" fill="${c}" stroke="#f8fafc" stroke-width="0.9" stroke-linejoin="round"/>`,
};

export function renderAgentBadgeSvg(kind, opts = {}) {
  const meta = RESOURCE_META[kind] || RESOURCE_META.engine;
  const accent = opts.invalid ? "#FF482D" : meta.accent;
  const selected = !!opts.selected;
  const invalid = !!opts.invalid;
  const state = opts.state || "idle";
  const headingDeg = Number.isFinite(opts.headingDeg) ? opts.headingDeg : 0;
  const isRotatable = kind === "air_tanker";
  const size = selected ? 32 : 26;
  const opacity = state === "out_of_service" ? 0.48 : state === "exhausted" ? 0.72 : 1;
  const filter = state === "out_of_service" ? "grayscale(0.85)" : "none";
  const body = (ICON_PATHS[kind] || ICON_PATHS.engine)(accent);
  const rotatedBody = isRotatable && headingDeg
    ? `<g transform="rotate(${headingDeg.toFixed(1)} 12 12)">${body}</g>`
    : body;
  const outerRing = invalid
    ? `<circle cx="12" cy="12" r="11.2" fill="none" stroke="#FF482D" stroke-width="1.9" stroke-dasharray="3 2"/>`
    : selected
      ? `<circle cx="12" cy="12" r="11.2" fill="none" stroke="#ffffff" stroke-width="2"/>`
      : "";
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" style="display:block;overflow:visible;opacity:${opacity};filter:${filter};">
    <circle cx="12" cy="12" r="10.2" fill="#09111cee" stroke="${accent}" stroke-width="${selected ? 2 : 1.5}"/>
    ${outerRing}
    <g transform="translate(2.4 2.4) scale(0.8)">${rotatedBody}</g>
  </svg>`;
}

export function ResourceIcon({ kind, size = 20, title }) {
  const meta = RESOURCE_META[kind] || RESOURCE_META.engine;
  const svg = renderAgentBadgeSvg(kind, { selected: false });
  return (
    <span
      className="ct-res-ico"
      style={{ width: size, height: size, display: "inline-flex", flexShrink: 0 }}
      title={title || meta.label}
      dangerouslySetInnerHTML={{
        __html: svg
          .replace(/width="26"/, `width="${size}"`)
          .replace(/height="26"/, `height="${size}"`),
      }}
    />
  );
}

/** Heading in degrees clockwise from north (0 = N, 90 = E) between two WGS84 points. */
export function bearingDeg(lat0, lon0, lat1, lon1) {
  if (![lat0, lon0, lat1, lon1].every(Number.isFinite)) return null;
  const dLat = lat1 - lat0;
  const dLon = (lon1 - lon0) * Math.cos(((lat0 + lat1) * Math.PI) / 360);
  if (Math.hypot(dLat, dLon) < 1e-6) return null;
  return (Math.atan2(dLon, dLat) * 180) / Math.PI;
}

const CARDINALS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
export function degToCardinal(deg) {
  if (!Number.isFinite(deg)) return "—";
  const idx = Math.round((((deg % 360) + 360) % 360) / 45) % 8;
  return CARDINALS[idx];
}

export function summarizeWindField(features) {
  if (!Array.isArray(features) || !features.length) return null;
  const speeds = [];
  let sumSin = 0;
  let sumCos = 0;
  const toDirs = [];
  for (const f of features) {
    const p = f?.properties || {};
    const ws = Number(p.wind_speed_ms);
    if (!Number.isFinite(ws)) continue;
    speeds.push(ws);
    const wdTo = Number.isFinite(Number(p.wind_to_deg))
      ? Number(p.wind_to_deg)
      : (Number(p.wind_dir_from_deg) + 180) % 360;
    toDirs.push(((wdTo % 360) + 360) % 360);
    const rad = (wdTo * Math.PI) / 180;
    sumSin += Math.sin(rad);
    sumCos += Math.cos(rad);
  }
  if (!speeds.length) return null;
  const speedMin = Math.min(...speeds);
  const speedMax = Math.max(...speeds);
  const speedMean = speeds.reduce((a, b) => a + b, 0) / speeds.length;
  const meanToDeg = (((Math.atan2(sumSin, sumCos) * 180) / Math.PI) + 360) % 360;
  let maxDirSpread = 0;
  for (const d of toDirs) {
    const diff = Math.abs((((d - meanToDeg) + 540) % 360) - 180);
    if (diff > maxDirSpread) maxDirSpread = diff;
  }
  const uniform = speedMax - speedMin < 0.25 && maxDirSpread < 5;
  return {
    uniform,
    speedMin,
    speedMax,
    speedMean,
    toDeg: meanToDeg,
    cardinalTo: degToCardinal(meanToDeg),
  };
}

// Exact backend RGBA keys from `fireline/contain_interactive/geospatial.py`
const EXACT_REMAP = [
  // [srcR, srcG, srcB, dstR, dstG, dstB, dstA, tag]
  // tag: 1=activeFire, 2=burned, 3=avoided, 4=worse, 5=fireline, 6=water, 7=retardant, 8=both, 9=init
  [255, 62, 36, 255, 72, 45, 226, 1],     // active burning -> #FF482D
  [158, 72, 42, 113, 119, 128, 178, 2],   // previously burned -> neutral ash-grey #717780
  [46, 230, 182, 40, 217, 160, 214, 3],   // avoided -> #28D9A0
  [255, 86, 102, 219, 39, 119, 228, 4],   // controlled-only worse -> #DB2777
  [56, 232, 198, 49, 201, 234, 242, 5],   // fireline -> #31C9EA
  [72, 186, 255, 57, 149, 255, 178, 6],   // water -> #3995FF
  [232, 92, 184, 192, 132, 252, 185, 7],  // retardant -> #C084FC
  [180, 96, 56, 113, 119, 128, 168, 8],   // both affected -> ash-grey #717780
  [139, 156, 181, 148, 163, 184, 140, 9], // initial diff -> slate #94A3B8
  [255, 52, 48, 255, 72, 45, 222, 1],     // initial fire preview -> #FF482D
];

function classifyPixel(r, g, b, a) {
  if (a < 20) return null;
  for (let i = 0; i < EXACT_REMAP.length; i += 1) {
    const e = EXACT_REMAP[i];
    if (Math.abs(r - e[0]) <= 3 && Math.abs(g - e[1]) <= 3 && Math.abs(b - e[2]) <= 3) {
      return e;
    }
  }
  return null;
}

const overlayCache = new Map();
const MAX_CACHE = 220;

function cacheSet(key, val) {
  if (overlayCache.size >= MAX_CACHE) {
    const first = overlayCache.keys().next().value;
    overlayCache.delete(first);
  }
  overlayCache.set(key, val);
}

/**
 * Loads a backend RGBA overlay PNG, remaps its exact mask palette to Phase 10.8.4
 * semantic colors, and draws crisp 1-pixel mask-derived outlines (zero dilation/smoothing).
 */
export async function getSemanticOverlayUrl(srcUrl, kind) {
  if (!srcUrl) return null;
  const key = `${kind}|${srcUrl}`;
  if (overlayCache.has(key)) return overlayCache.get(key);

  const img = await new Promise((resolve, reject) => {
    const im = new Image();
    im.crossOrigin = "same-origin";
    im.onload = () => resolve(im);
    im.onerror = reject;
    im.src = srcUrl;
  });

  const w = img.naturalWidth || img.width;
  const h = img.naturalHeight || img.height;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, 0, 0);
  const id = ctx.getImageData(0, 0, w, h);
  const d = id.data;
  const tags = new Uint8Array(w * h);

  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const idx = y * w + x;
      const p = idx * 4;
      const cls = classifyPixel(d[p], d[p + 1], d[p + 2], d[p + 3]);
      if (!cls) continue;
      const tag = cls[7];
      tags[idx] = tag;
      d[p] = cls[3];
      d[p + 1] = cls[4];
      d[p + 2] = cls[5];
      d[p + 3] = cls[6];

      // Subtle diagonal emerald hatch in Avoided-area view to distinguish from forest green
      if (kind === "avoided" && tag === 3) {
        if ((x + y) % 6 < 2) {
          d[p] = 110;
          d[p + 1] = 247;
          d[p + 2] = 204;
          d[p + 3] = 238;
        } else {
          d[p + 3] = 170;
        }
      }
      // Subtle translucent hatch on controlled-only worse cells
      if ((kind === "diff" || kind === "avoided") && tag === 4 && (x - y + 4096) % 5 === 0) {
        d[p] = 249;
        d[p + 1] = 168;
        d[p + 2] = 212;
        d[p + 3] = 240;
      }
    }
  }

  // Crisp mask-derived 1-px outer boundary outlines (zero smoothing or expansion!)
  const out = new Uint8ClampedArray(d);
  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const idx = y * w + x;
      const tag = tags[idx];
      if (tag === 0) continue;
      const isEdge =
        x === 0 || x === w - 1 || y === 0 || y === h - 1 ||
        tags[idx - 1] !== tag || tags[idx + 1] !== tag ||
        tags[idx - w] !== tag || tags[idx + w] !== tag;
      if (!isEdge) continue;
      const p = idx * 4;
      if (tag === 1) {
        // Active fire crisp high-contrast bright rim
        out[p] = 255; out[p + 1] = 170; out[p + 2] = 140; out[p + 3] = 255;
      } else if (tag === 2 && kind !== "diff") {
        // Crisp ash-grey boundary (#A1A1AA) around previously burned cells
        out[p] = 161; out[p + 1] = 161; out[p + 2] = 170; out[p + 3] = 235;
      } else if (tag === 5) {
        // Crisp bright cyan edge on constructed fireline cells
        out[p] = 125; out[p + 1] = 232; out[p + 2] = 250; out[p + 3] = 255;
      } else if (tag === 3) {
        // Crisp emerald rim around avoided cells
        out[p] = 167; out[p + 1] = 255; out[p + 2] = 225; out[p + 3] = 255;
      } else if (tag === 4) {
        // Crisp magenta-rose rim around worse controlled-only cells
        out[p] = 255; out[p + 1] = 140; out[p + 2] = 195; out[p + 3] = 255;
      } else if (tag === 8) {
        // Subtle ash-grey outline on both-affected cells in Difference mode
        out[p] = 161; out[p + 1] = 161; out[p + 2] = 170; out[p + 3] = 215;
      }
    }
  }
  id.data.set(out);
  ctx.putImageData(id, 0, 0);
  const url = canvas.toDataURL("image/png");
  cacheSet(key, url);
  return url;
}

/**
 * Extracts a crisp exact-mask boundary PNG from an uncontrolled/controlled overlay URL
 * for toggling comparison outlines inside Avoided-area mode.
 */
export async function getMaskBoundaryUrl(srcUrl, rgb = [255, 72, 45], dashed = false) {
  if (!srcUrl) return null;
  const key = `bnd|${rgb.join(",")}|${dashed ? 1 : 0}|${srcUrl}`;
  if (overlayCache.has(key)) return overlayCache.get(key);

  const img = await new Promise((resolve, reject) => {
    const im = new Image();
    im.crossOrigin = "same-origin";
    im.onload = () => resolve(im);
    im.onerror = reject;
    im.src = srcUrl;
  });
  const w = img.naturalWidth || img.width;
  const h = img.naturalHeight || img.height;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, 0, 0);
  const d = ctx.getImageData(0, 0, w, h).data;
  const aff = new Uint8Array(w * h);

  for (let i = 0; i < w * h; i += 1) {
    const p = i * 4;
    const cls = classifyPixel(d[p], d[p + 1], d[p + 2], d[p + 3]);
    // Fire-affected tags: 1 (active), 2 (burned), 8 (both)
    if (cls && (cls[7] === 1 || cls[7] === 2 || cls[7] === 8)) aff[i] = 1;
  }

  const out = ctx.createImageData(w, h);
  const od = out.data;
  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const i = y * w + x;
      if (!aff[i]) continue;
      const edge =
        x === 0 || x === w - 1 || y === 0 || y === h - 1 ||
        !aff[i - 1] || !aff[i + 1] || !aff[i - w] || !aff[i + w];
      if (!edge) continue;
      if (dashed && ((x + y) % 8 >= 5)) continue;
      const p = i * 4;
      od[p] = rgb[0];
      od[p + 1] = rgb[1];
      od[p + 2] = rgb[2];
      od[p + 3] = 248;
    }
  }
  ctx.putImageData(out, 0, 0);
  const url = canvas.toDataURL("image/png");
  cacheSet(key, url);
  return url;
}
