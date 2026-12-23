import React, { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  AlertTriangle,
  Download,
  Eye,
  EyeOff,
  Flame,
  ImageOff,
  Layers,
  Loader2,
  Maximize2,
  Minimize2,
  Minus,
  Plus,
  RotateCcw,
  Satellite,
} from "lucide-react";

const fmt = (v, d = 2) =>
  v === null || v === undefined || !Number.isFinite(Number(v)) ? "—" : Number(v).toFixed(d);
const pct = (v) =>
  v === null || v === undefined || !Number.isFinite(Number(v)) ? "—" : (100 * Number(v)).toFixed(1) + "%";
const shortUtc = (iso) => (iso ? String(iso).replace("T", " ").slice(0, 19) + " UTC" : "—");

function authHeaders() {
  const token = sessionStorage.getItem("token");
  return token ? { Authorization: "Bearer " + token } : {};
}

async function fetchBlobUrl(url, signal) {
  const res = await fetch(url, { headers: authHeaders(), signal });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Image request failed (${res.status})`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

async function triggerDownload(url, fallbackName, onError) {
  try {
    const res = await fetch(url, { headers: authHeaders() });
    if (!res.ok) {
      const body = await res.json().catch(() => null);
      throw new Error(body?.detail || `Download failed (${res.status})`);
    }
    const cd = res.headers.get("content-disposition") || "";
    const match = cd.match(/filename="?([^"]+)"?/i);
    const filename = match ? match[1] : fallbackName;
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = objUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(objUrl), 2500);
  } catch (e) {
    onError?.(e.message);
  }
}

export default function SatelliteComparison({ comparison, detJob, detError }) {
  const [rgbUrl, setRgbUrl] = useState(null);
  const [overlayUrl, setOverlayUrl] = useState(null);
  const [imgLoading, setImgLoading] = useState(false);
  const [imgError, setImgError] = useState("");
  const [dlError, setDlError] = useState("");

  const [showMask, setShowMask] = useState(true);
  const [opacity, setOpacity] = useState(0.72);
  const [fullscreen, setFullscreen] = useState(false);
  const [view, setView] = useState({ scale: 1, tx: 0, ty: 0 });
  const dragRef = useRef(null);
  const rgbUrlRef = useRef(null);
  const ovUrlRef = useRef(null);

  const detId = comparison?.detection_id || null;
  const compStatus = comparison?.status || null;
  const imgW = comparison?.image_shape?.[1] || 1;
  const imgH = comparison?.image_shape?.[0] || 1;
  const aspectRatio = `${imgW} / ${imgH}`;
  const isDetectRunning = Boolean(detJob && !["completed", "failed"].includes(detJob.status));
  const isDetectFailed = Boolean(detJob?.status === "failed");

  const revokeUrls = useCallback(() => {
    if (rgbUrlRef.current) {
      URL.revokeObjectURL(rgbUrlRef.current);
      rgbUrlRef.current = null;
    }
    if (ovUrlRef.current) {
      URL.revokeObjectURL(ovUrlRef.current);
      ovUrlRef.current = null;
    }
    setRgbUrl(null);
    setOverlayUrl(null);
  }, []);

  // Load binary PNGs strictly tied to the current detection_id; revoke old URLs immediately.
  useEffect(() => {
    revokeUrls();
    setImgError("");
    setDlError("");
    setView({ scale: 1, tx: 0, ty: 0 });

    if (!detId || !comparison?.urls?.original_rgb || !comparison?.urls?.fire_overlay) {
      setImgLoading(false);
      return;
    }
    if (["missing_rgb_bands", "failed"].includes(compStatus)) {
      setImgLoading(false);
      setImgError(comparison.error || "Comparison visualization failed to render.");
      return;
    }

    const ac = new AbortController();
    let cancelled = false;
    setImgLoading(true);
    setOpacity(
      Number.isFinite(comparison.image_config?.default_overlay_opacity)
        ? comparison.image_config.default_overlay_opacity
        : 0.72,
    );

    Promise.all([
      fetchBlobUrl(comparison.urls.original_rgb, ac.signal),
      fetchBlobUrl(comparison.urls.fire_overlay, ac.signal),
    ])
      .then(([uRgb, uOv]) => {
        if (cancelled) {
          URL.revokeObjectURL(uRgb);
          URL.revokeObjectURL(uOv);
          return;
        }
        rgbUrlRef.current = uRgb;
        ovUrlRef.current = uOv;
        setRgbUrl(uRgb);
        setOverlayUrl(uOv);
        setImgLoading(false);
      })
      .catch((err) => {
        if (cancelled || err?.name === "AbortError") return;
        setImgError(err.message || "Unable to load Sentinel-2 comparison images.");
        setImgLoading(false);
      });

    return () => {
      cancelled = true;
      ac.abort();
    };
  }, [detId, compStatus, comparison?.urls?.original_rgb, comparison?.urls?.fire_overlay, comparison?.error, comparison?.image_config?.default_overlay_opacity, revokeUrls]);

  // Revoke object URLs on unmount
  useEffect(() => revokeUrls, [revokeUrls]);

  // Escape closes fullscreen modal
  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e) => {
      if (e.key === "Escape") setFullscreen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fullscreen]);

  const clampPan = useCallback((scale, tx, ty) => {
    const maxShift = Math.max(0, (scale - 1) * 50);
    return {
      scale,
      tx: Math.max(-maxShift, Math.min(maxShift, tx)),
      ty: Math.max(-maxShift, Math.min(maxShift, ty)),
    };
  }, []);

  const zoomBy = useCallback(
    (factor) => {
      setView((v) => {
        const nextScale = Math.max(1, Math.min(10, Number((v.scale * factor).toFixed(2))));
        if (nextScale === 1) return { scale: 1, tx: 0, ty: 0 };
        return clampPan(nextScale, v.tx * (nextScale / v.scale), v.ty * (nextScale / v.scale));
      });
    },
    [clampPan],
  );

  const resetView = useCallback(() => setView({ scale: 1, tx: 0, ty: 0 }), []);

  const onWheel = useCallback(
    (e) => {
      if (!rgbUrl) return;
      e.preventDefault();
      zoomBy(e.deltaY < 0 ? 1.25 : 0.8);
    },
    [rgbUrl, zoomBy],
  );

  const onPointerDown = useCallback(
    (e) => {
      if (!rgbUrl || view.scale <= 1) return;
      e.currentTarget.setPointerCapture?.(e.pointerId);
      const rect = e.currentTarget.getBoundingClientRect();
      dragRef.current = {
        x: e.clientX,
        y: e.clientY,
        tx: view.tx,
        ty: view.ty,
        w: Math.max(1, rect.width),
        h: Math.max(1, rect.height),
      };
    },
    [rgbUrl, view],
  );

  const onPointerMove = useCallback(
    (e) => {
      const d = dragRef.current;
      if (!d) return;
      const dxPct = ((e.clientX - d.x) / d.w) * 100;
      const dyPct = ((e.clientY - d.y) / d.h) * 100;
      setView((v) => clampPan(v.scale, d.tx + dxPct, d.ty + dyPct));
    },
    [clampPan],
  );

  const onPointerUp = useCallback(() => {
    dragRef.current = null;
  }, []);

  const imgTransform = `translate(${view.tx.toFixed(2)}%, ${view.ty.toFixed(2)}%) scale(${view.scale})`;
  const crispClass = view.scale >= 2 ? "sc-img pixelated" : "sc-img";

  const statusBadge = () => {
    if (!comparison) return null;
    if (compStatus === "ready") {
      return (
        <span className="sc-badge fire">
          <Flame size={11} />
          {comparison.total_fire_pixels} px · {fmt(comparison.total_estimated_area_ha, 2)} ha
        </span>
      );
    }
    if (compStatus === "no_fire_detected") {
      return <span className="sc-badge none">No active fire detected</span>;
    }
    if (compStatus === "insufficient_usable_imagery") {
      return <span className="sc-badge warn">Cloud / NoData obscured</span>;
    }
    if (compStatus === "missing_rgb_bands") {
      return <span className="sc-badge warn">Missing RGB bands</span>;
    }
    return <span className="sc-badge warn">Render failed</span>;
  };

  const renderNotice = () => {
    if (isDetectRunning) {
      return (
        <div className="sc-notice info" role="status">
          <Loader2 size={14} className="rf-spin" />
          <span>{detJob.stage_label || "Acquiring Sentinel-2 imagery and running active-fire detection…"}</span>
        </div>
      );
    }
    if (isDetectFailed) {
      return (
        <div className="sc-notice bad" role="alert">
          <AlertTriangle size={14} />
          <span>Detection failed: {detJob.error?.message || detError || "Unable to complete active-fire inference."}</span>
        </div>
      );
    }
    if (!comparison) return null;
    if (compStatus === "missing_rgb_bands" || compStatus === "failed" || imgError) {
      return (
        <div className="sc-notice warn" role="alert">
          <ImageOff size={14} />
          <span>
            {imgError || comparison.error || "RGB comparison rendering failed."} Underlying scientific detection result
            ({comparison.detection_status?.replaceAll("_", " ")}) remains valid.
          </span>
        </div>
      );
    }
    if (compStatus === "insufficient_usable_imagery") {
      return (
        <div className="sc-notice warn">
          <AlertTriangle size={14} />
          <span>
            Insufficient usable imagery ({pct(comparison.observable_pixel_fraction)} observable;{" "}
            {comparison.local_scl_cloud_fraction !== null
              ? pct(comparison.local_scl_cloud_fraction) + " local SCL cloud"
              : "cloud mask unavailable"}
            ). Obscured pixels must not be interpreted as fire-free.
          </span>
        </div>
      );
    }
    if (compStatus === "no_fire_detected") {
      return (
        <div className="sc-notice info">
          <AlertTriangle size={14} />
          <span>
            No active fire detected in observable imagery — NOT proof that no wildfire exists (sub-pixel, smoldering,
            or smoke-obscured ignitions can be missed).
          </span>
        </div>
      );
    }
    if (comparison.partial_coverage) {
      return (
        <div className="sc-notice warn">
          <AlertTriangle size={14} />
          <span>
            Partial coverage ({pct(comparison.bbox_coverage_fraction)} BBOX overlap,{" "}
            {pct(comparison.valid_pixel_fraction)} valid pixels). Uncovered borders are rendered transparent.
          </span>
        </div>
      );
    }
    return null;
  };

  const renderStage = (panelKind) => {
    const isAnnotated = panelKind === "annotated";
    return (
      <div className="sc-panel">
        <div className="sc-panel-head">
          <div>
            <b>{isAnnotated ? "Detected active-fire regions" : "Original Sentinel-2 imagery"}</b>
            <small>
              {isAnnotated
                ? "Identical RGB + native 20 m SegFormerWildfire mask"
                : `Natural-colour B04/B03/B02 · ${comparison?.display_rgb_resolution_m?.[0] || 20} m display`}
            </small>
          </div>
          {isAnnotated ? statusBadge() : comparison && <span className="sc-badge neutral">Unannotated</span>}
        </div>
        <div
          className={"sc-viewport" + (view.scale > 1 ? " pannable" : "")}
          style={{ aspectRatio }}
          onWheel={onWheel}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
          data-testid={isAnnotated ? "sc-panel-annotated" : "sc-panel-original"}
        >
          {imgLoading ? (
            <div className="sc-empty">
              <Loader2 size={18} className="rf-spin" />
              <span>Preparing native-CRS composite…</span>
            </div>
          ) : rgbUrl ? (
            <div className="sc-stage-layer" style={{ transform: imgTransform }}>
              <img
                src={rgbUrl}
                alt={
                  isAnnotated
                    ? `Sentinel-2 RGB ${comparison?.scene_id || ""} with detected active-fire overlay`
                    : `Original Sentinel-2 natural-colour RGB ${comparison?.scene_id || ""}`
                }
                className={crispClass}
                draggable={false}
              />
              {isAnnotated && overlayUrl && showMask && (
                <img
                  src={overlayUrl}
                  alt=""
                  aria-hidden="true"
                  className={crispClass + " sc-overlay-img"}
                  style={{ opacity }}
                  draggable={false}
                />
              )}
            </div>
          ) : (
            <div className="sc-empty">
              <ImageOff size={18} />
              <span>
                {isDetectRunning
                  ? "Waiting for imagery & inference…"
                  : isDetectFailed
                    ? "Detection failed"
                    : comparison
                      ? "RGB preview unavailable"
                      : "Run active-fire detection to display imagery"}
              </span>
            </div>
          )}
        </div>
      </div>
    );
  };

  const renderControls = () => {
    const canDownload = Boolean(comparison?.urls && rgbUrl && !imgLoading && !imgError);
    const sceneSafe = comparison?.scene_id || "sentinel2";
    return (
      <div className="sc-controls">
        <button
          className={"sc-ctrl-btn" + (showMask ? " active" : "")}
          disabled={!overlayUrl}
          onClick={() => setShowMask((v) => !v)}
          aria-pressed={showMask}
          title={showMask ? "Hide detected fire overlay" : "Show detected fire overlay"}
        >
          {showMask ? <Eye size={13} /> : <EyeOff size={13} />}
          <span>{showMask ? "Mask on" : "Mask off"}</span>
        </button>
        <label className="sc-opacity" title="Adjust active-fire overlay opacity (client-side only)">
          <Layers size={12} />
          <span>Opacity</span>
          <input
            aria-label="Fire overlay opacity"
            type="range"
            min="0.1"
            max="1"
            step="0.05"
            disabled={!overlayUrl || !showMask}
            value={opacity}
            onChange={(e) => setOpacity(Number(e.target.value))}
          />
          <small>{Math.round(opacity * 100)}%</small>
        </label>
        <div className="sc-zoom-grp">
          <button
            className="sc-ctrl-btn icon"
            disabled={!rgbUrl || view.scale <= 1}
            onClick={() => zoomBy(0.8)}
            aria-label="Zoom out comparison"
            title="Zoom out"
          >
            <Minus size={13} />
          </button>
          <span className="sc-zoom-val" title="Synchronized zoom level">
            {Math.round(view.scale * 100)}%
          </span>
          <button
            className="sc-ctrl-btn icon"
            disabled={!rgbUrl || view.scale >= 10}
            onClick={() => zoomBy(1.25)}
            aria-label="Zoom in comparison"
            title="Zoom in"
          >
            <Plus size={13} />
          </button>
          <button
            className="sc-ctrl-btn icon"
            disabled={!rgbUrl || (view.scale === 1 && view.tx === 0 && view.ty === 0)}
            onClick={resetView}
            aria-label="Reset comparison view"
            title="Reset zoom & pan"
          >
            <RotateCcw size={13} />
          </button>
        </div>
        <button
          className="sc-ctrl-btn"
          disabled={!rgbUrl}
          onClick={() => setFullscreen((v) => !v)}
          aria-label={fullscreen ? "Exit fullscreen comparison" : "Expand comparison fullscreen"}
          title={fullscreen ? "Exit fullscreen (Esc)" : "Expand side-by-side comparison"}
        >
          {fullscreen ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
          <span>{fullscreen ? "Close" : "Expand"}</span>
        </button>
        <button
          className="sc-ctrl-btn"
          disabled={!canDownload}
          onClick={() =>
            triggerDownload(
              comparison.urls.original_rgb + "?download=1",
              `${sceneSafe}_original_rgb.png`,
              setDlError,
            )
          }
          title="Download unannotated original Sentinel-2 RGB PNG"
        >
          <Download size={13} />
          <span>RGB</span>
        </button>
        <button
          className="sc-ctrl-btn"
          disabled={!canDownload}
          onClick={() =>
            triggerDownload(
              `${comparison.urls.annotated_rgb}?opacity=${opacity.toFixed(2)}&download=1`,
              `${sceneSafe}_fire_detected_rgb.png`,
              setDlError,
            )
          }
          title="Download Sentinel-2 RGB PNG with active-fire segmentation overlay"
        >
          <Download size={13} />
          <span>Annotated</span>
        </button>
      </div>
    );
  };

  const renderMetadata = () => {
    if (!comparison) return null;
    const natRes = comparison.native_rgb_resolution_m?.[0] ?? 10;
    const dispRes = comparison.display_rgb_resolution_m?.[0] ?? 20;
    const detRes = comparison.detection_resolution_m?.[0] ?? 20;
    const cacheText = comparison.source_imagery_from_cache
      ? "Cached raw source · Live inference"
      : "Fresh COG download · Live inference";
    const items = [
      ["Product ID", comparison.scene_id || "—", "mono"],
      ["Acquired (UTC)", shortUtc(comparison.acquisition_timestamp_utc), ""],
      ["Platform", comparison.platform || "—", ""],
      ["Product type", comparison.product_type || "—", ""],
      ["RGB bands", (comparison.rgb_bands || ["B04", "B03", "B02"]).join("/"), "mono"],
      ["Native RGB res", `${natRes} m (${dispRes} m stack)`, ""],
      ["Detection res", `${detRes} m native`, ""],
      ["Observable", pct(comparison.observable_pixel_fraction), ""],
      [
        "Local cloud (SCL)",
        comparison.local_scl_cloud_fraction !== null && comparison.local_scl_cloud_fraction !== undefined
          ? pct(comparison.local_scl_cloud_fraction)
          : "Unavailable",
        "",
      ],
      ["Fire pixels", String(comparison.total_fire_pixels ?? "—"), ""],
      [
        "Native footprint",
        comparison.total_estimated_area_ha !== null && comparison.total_estimated_area_ha !== undefined
          ? `${fmt(comparison.total_estimated_area_ha, 2)} ha`
          : "—",
        "",
      ],
      [
        "Model",
        `${comparison.model_name || "SegFormerWildfire"} (${comparison.checkpoint_sha256 ? comparison.checkpoint_sha256.slice(0, 8) : "—"})`,
        "mono",
      ],
      ["Source cache", cacheText, comparison.source_imagery_from_cache ? "warn" : "ok"],
    ];

    return (
      <dl className="sc-meta-grid" aria-label="Satellite acquisition metadata">
        {items.map(([k, v, cls]) => (
          <div
            key={k}
            className={
              "sc-meta-item" +
              (cls ? " " + cls : "") +
              (k === "Product ID" || k === "Source cache" || k === "Model" ? " wide" : "")
            }
          >
            <dt>{k}</dt>
            <dd title={v}>{v}</dd>
          </div>
        ))}
      </dl>
    );
  };

  const body = (
    <>
      <div className="sc-head">
        <div className="sc-title">
          <Satellite size={16} />
          <h3>Satellite imagery &amp; fire detection</h3>
          {comparison?.image_shape && (
            <small className="rf-mono">
              {comparison.image_shape[1]}×{comparison.image_shape[0]} px · {comparison.crs}
            </small>
          )}
        </div>
        {renderControls()}
      </div>

      {dlError && (
        <div className="sc-notice bad" role="alert">
          <AlertTriangle size={13} />
          <span>{dlError}</span>
        </div>
      )}
      {renderNotice()}

      <div className="sc-grid">
        {renderStage("original")}
        {renderStage("annotated")}
      </div>

      {renderMetadata()}

      {comparison && (
        <p className="sc-caption">
          Both panels originate from the exact same Sentinel-2 acquisition ({comparison.scene_id}). Display-only
          natural-colour stretch ({comparison.image_config?.display_dn_lo ?? 0}–
          {comparison.image_config?.display_dn_hi ?? 2500} DN, γ=1/2.2); model input tensors are unchanged. Active-fire
          pixels (20 m native mask, 1-px inner boundary, zero dilation) are NOT predicted future spread and NOT the
          100 m REACT seed mask.
        </p>
      )}
    </>
  );

  if (fullscreen) {
    return (
      <>
        <section className="sc-section" aria-label="Satellite imagery and fire detection">
          <div className="sc-empty" style={{ minHeight: 120 }}>
            <span>Comparison expanded in fullscreen view. Press Esc or Close to return.</span>
          </div>
        </section>
        {createPortal(
          <div className="sc-modal-backdrop" role="dialog" aria-modal="true" aria-label="Satellite imagery and fire detection">
            <div className="sc-modal">{body}</div>
          </div>,
          document.body,
        )}
      </>
    );
  }

  return (
    <section className="sc-section" aria-label="Satellite imagery and fire detection">
      {body}
    </section>
  );
}
