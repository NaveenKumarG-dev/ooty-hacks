import React, { useState, useMemo, useEffect, useRef } from "react";
import { contours } from "d3-contour";
import {
  Layers,
  Plus,
  Minus,
  Maximize2,
  Minimize2,
  LocateFixed,
  Flame,
  Navigation,
} from "lucide-react";
const clamp = (x, min, max) => Math.min(max, Math.max(min, x));
const mix = (x, y, v) => x + (y - x) * v;
const size = 1024;
// Bilinear sampling in cell-centred grid coordinates.
function sample(grid, x, y) {
  x = clamp(x, 0, 62.99999);
  y = clamp(y, 0, 62.99999);
  const i = x | 0,
    j = y | 0;
  return mix(
    mix(grid[j][i], grid[j][i + 1], x - i),
    mix(grid[j + 1][i], grid[j + 1][i + 1], x - i),
    y - j,
  );
}
function relief(env) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d"),
    image = ctx.createImageData(size, size);
  const z = env.elevation_m;
  let seed = 88;
  const rand = () =>
    (seed = (Math.imul(1664525, seed) + 1013904223) >>> 0) / 4294967296 - 0.5;
  const noise = Array.from({ length: 64 }, () =>
    Array.from({ length: 64 }, rand),
  );
  const n = (x, y, f) => sample(noise, (x * f) % 63, (y * f) % 63);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const u = x / 16 - 0.5,
        v = y / 16 - 0.5,
        h = sample(z, u, v);
      const dx = (sample(z, u + 0.6, v) - sample(z, u - 0.6, v)) / 85,
        dy = (sample(z, u, v + 0.6) - sample(z, u, v - 0.6)) / 85;
      const light = (dx + dy + 0.85) / Math.sqrt(1 + dx * dx + dy * dy);
      const trees = sample(env.canopy_cover_pct, u, v) / 100;
      const detail =
        n(x, y, 0.11) * 25 +
        n(x, y, 0.31) * 34 +
        n(x, y, 0.6) * 25 +
        rand() * 29;
      const value = clamp(105 * light + detail + 10 - trees * 58, -45, 135);
      const contour = Math.abs(((h / 20 + 0.5) % 1) - 0.5) < 0.024 ? 30 : 0;
      const i = (y * size + x) * 4;
      image.data[i] = 15 + value * 0.37 + contour;
      image.data[i + 1] = 39 + value * 0.67 + contour;
      image.data[i + 2] = 48 + value * 0.55 + contour;
      image.data[i + 3] = 255;
    }
  ctx.putImageData(image, 0, 0);
  return canvas.toDataURL();
}
const colors = ["#2cb99b", "#c1d561", "#ffca45", "#fa7926", "#e43822"];
function Outline({ mask, color, dash }) {
  const path = useMemo(() => {
    const polygons = contours().size([64, 64]).thresholds([0.5])(
      mask.flat().map(Number),
    )[0].coordinates;
    return polygons
      .flat()
      .map((ring) => "M" + ring.map((p) => p.join(",")).join("L") + "Z")
      .join("");
  }, [mask]);
  return (
    <path
      d={path}
      fillRule="evenodd"
      fill={color}
      fillOpacity={dash ? 0.41 : 0.78}
      stroke={dash ? "#ffda70" : "#ffb693"}
      strokeWidth=".14"
      strokeDasharray={dash ? ".42 .29" : undefined}
    />
  );
}
export default function Terrain({ env, risk, horizon, state, fleet = [] }) {
  const [zoom, setZoom] = useState(1),
    [pan, setPan] = useState([0, 0]),
    [expanded, setExpanded] = useState(false),
    [menu, setMenu] = useState(false),
    [grid, setGrid] = useState(false),
    [visible, setVisible] = useState(true),
    [cell, setCell] = useState(null);
  const ref = useRef(),
    drag = useRef();
  const texture = useMemo(() => relief(env), [env]);
  const fire = env.initial_fire_mask;
  const indices = fire.flat().flatMap((v, i) => (v ? [i] : []));
  const center = (fn) =>
    indices.length
      ? indices.reduce((t, i) => t + fn(i) + 0.5, 0) / indices.length
      : 32;
  const cx = center((i) => i % 64),
    cy = center((i) => i >> 6);
  const [side, setSide] = useState(640);
  useEffect(() => {
    const o = new ResizeObserver(([e]) =>
      setSide(Math.max(e.contentRect.width, e.contentRect.height)),
    );
    o.observe(ref.current);
    const escape = (e) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", escape);
    return () => {
      o.disconnect();
      window.removeEventListener("keydown", escape);
    };
  }, []);
  const dim = side * zoom;
  function move(x, y) {
    const el = ref.current,
      limit = (w) => (dim - w) / 2;
    setPan([
      clamp(x, -limit(el.clientWidth), limit(el.clientWidth)),
      clamp(y, -limit(el.clientHeight), limit(el.clientHeight)),
    ]);
  }
  useEffect(() => {
    move(...pan);
  }, [dim, expanded]);
  const button = (Icon, label, click, disabled) => (
    <button
      aria-label={label}
      title={label}
      onClick={click}
      disabled={disabled}
    >
      <Icon size={18} />
    </button>
  );
  const legend = risk
    ? ["Low", "Moderate", "High", "Very high", "Extreme"]
    : state
      ? ["Burning", "Burned"]
      : ["Initial fire", ...(horizon ? ["Predicted spread"] : [])];
  return (
    <div className={"map " + (expanded ? "expanded" : "")} ref={ref}>
      <div
        className={zoom === 1 ? "land unzoomed" : "land"}
        style={{
          width: dim,
          height: dim,
          backgroundImage: "url(" + texture + ")",
          transform:
            "translate(calc(-50% + " +
            pan[0] +
            "px),calc(-50% + " +
            pan[1] +
            "px))",
        }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          drag.current = [e.clientX, e.clientY, ...pan];
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (d) move(d[2] + e.clientX - d[0], d[3] + e.clientY - d[1]);
        }}
        onPointerCancel={() => (drag.current = null)}
        onPointerUp={(e) => {
          const d = drag.current;
          drag.current = null;
          if (!d || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 4) return;
          const rect = e.currentTarget.getBoundingClientRect(),
            col = Math.floor(((e.clientX - rect.left) * 64) / dim),
            row = Math.floor(((e.clientY - rect.top) * 64) / dim);
          if (row >= 0 && row < 64 && col >= 0 && col < 64) setCell([row, col]);
        }}
      >
        <svg viewBox="0 0 64 64" width="100%">
          {visible &&
            (risk ? (
              risk.risk_class
                .flat()
                .map(
                  (v, i) =>
                    v > 0 && (
                      <rect
                        key={i}
                        x={i % 64}
                        y={i >> 6}
                        width="1.01"
                        height="1.01"
                        opacity=".64"
                        fill={colors[v - 1]}
                      />
                    ),
                )
            ) : state ? (
              state.state_grid
                .flat()
                .map(
                  (v, i) =>
                    (v === 1 || v === 2) && (
                      <rect
                        key={i}
                        x={i % 64}
                        y={i >> 6}
                        width="1"
                        height="1"
                        fill={v === 1 ? "#ff5425" : "#382528"}
                      />
                    ),
                )
            ) : (
              <>
                {horizon && (
                  <Outline
                    mask={horizon.cumulative_mask}
                    color="#ff9818"
                    dash
                  />
                )}
                <Outline mask={fire} color="#ff3919" />
              </>
            ))}
          {grid && (
            <>
              <defs>
                <pattern
                  width="1"
                  height="1"
                  id="grid"
                  patternUnits="userSpaceOnUse"
                >
                  <path
                    d="M0 1V0H1"
                    stroke="white"
                    fill="none"
                    opacity=".6"
                    strokeWidth=".06"
                  />
                </pattern>
              </defs>
              <rect width="64" height="64" fill="url(#grid)" />
            </>
          )}
          {cell && (
            <rect
              x={cell[1]}
              y={cell[0]}
              width="1"
              height="1"
              fill="none"
              stroke="white"
              strokeWidth=".14"
            />
          )}
        </svg>
        {visible &&
          fleet.map((a, i) => (
            <span
              className="unit"
              key={a.agent_id}
              title={a.agent_id}
              style={{
                left: ((a.col + 0.5) / 64) * 100 + "%",
                top: ((a.row + 0.5) / 64) * 100 + "%",
              }}
            >
              {i + 1}
            </span>
          ))}
        {visible && !risk && !state && indices.length > 0 && (
          <span
            className="marker"
            style={{ left: (cx / 64) * 100 + "%", top: (cy / 64) * 100 + "%" }}
          >
            <Flame fill="white" size={19} />
          </span>
        )}
      </div>
      <div className="layer">
        <button onClick={() => setMenu(!menu)}>
          <Layers size={16} />
          Layers
        </button>
        {menu && (
          <aside>
            {[
              ["Data overlay", visible, setVisible],
              ["Cell grid", grid, setGrid],
            ].map(([name, on, set]) => (
              <label key={name}>
                <input type="checkbox" checked={on} onChange={() => set(!on)} />
                {name}
              </label>
            ))}
          </aside>
        )}
      </div>
      <div className="controls">
        {button(expanded ? Minimize2 : Maximize2, "Toggle full map", () =>
          setExpanded(!expanded),
        )}
        <div>
          {button(Plus, "Zoom in", () => setZoom(zoom + 0.25), zoom >= 3)}
          {button(Minus, "Zoom out", () => setZoom(zoom - 0.25), zoom <= 1)}
        </div>
        {button(LocateFixed, "Center map", () => {
          setZoom(1);
          setPan([0, 0]);
          setCell(null);
        })}
      </div>
      {cell && (
        <button className="cell" onClick={() => setCell(null)}>
          R{cell[0]} C{cell[1]} ·{" "}
          {Math.round(env.elevation_m[cell[0]][cell[1]])} m{" "}
          {risk
            ? " · " +
              (risk.relative_percentile[cell[0]][cell[1]]?.toFixed(1) ?? "—") +
              " percentile"
            : ""}{" "}
          ×
        </button>
      )}
      {visible && (
        <div className="legend">
          {legend.map((l, i) => (
            <span key={l}>
              <i
                style={{
                  background: (risk
                    ? colors
                    : ["#ff5031", state ? "#382528" : "#ffb02c"])[i],
                }}
              />
              {l}
            </span>
          ))}
        </div>
      )}
      <div className="scale">
        <Navigation
          size={16}
          fill="white"
          style={{
            transform:
              "rotate(" + (-45 - env.spatial.grid_north_offset_deg) + "deg)",
          }}
        />{" "}
        N <span style={{ width: dim / 12.8 }}>500 m</span>
      </div>
    </div>
  );
}
