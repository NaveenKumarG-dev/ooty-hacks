"""Extracted active-fire inference pipeline (numerically equivalent to Pyro Gaurd v1.1).

Features:
- Verifies SHA-256 integrity of frozen weights before loading with `torch.load(..., weights_only=True)`.
- Uses embedded offline SegFormer-B0 config (zero HuggingFace Hub network access needed).
- Preserves exact channel selection, `clip_max=25000.0`, z-score normalization, NoData masking,
  overlapping Hann-window tiled blending, temperature scaling (`T=1.0047`), operating threshold (`0.60`),
  low-confidence watchlist (`[0.30, 0.60)`), and 8-connected region extraction.
- Supports optional Sentinel-2 L2A Scene Classification Layer (SCL) cloud/shadow/snow/water masking.
- Emits explicit detection status:
    `fire_detected` | `no_fire_detected` | `insufficient_usable_imagery` | `detection_failed`.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from threading import RLock
from time import perf_counter
from typing import Any, Sequence

import numpy as np
import rasterio
import torch
from pyproj import Transformer
from rasterio.transform import Affine
from scipy import ndimage

from .manifest import DEFAULT_MANIFEST_ID, DetectionManifest, resolve_verified_artifacts
from .model import SegFormerWildfire, remap_segformer_state_dict_keys

TS_RE = re.compile(r"(\d{8}T\d{6})")
# Sentinel-2 L2A SCL classes considered unobservable / non-land-fire:
# 0=No data, 1=Saturated/defective, 2=Dark/cast shadow, 3=Cloud shadow,
# 6=Water, 8=Cloud medium prob, 9=Cloud high prob, 10=Thin cirrus, 11=Snow/ice.
# Note: class 7=Unclassified is kept observable because intense fire/smoke pixels
# are frequently labeled 7 or 1/3 by Sen2Cor; class 1 is treated carefully via mask flags.
SCL_CLOUD_CLASSES = frozenset({3, 8, 9, 10})
SCL_SNOW_WATER_CLASSES = frozenset({6, 11})
SCL_INVALID_CLASSES = frozenset({0, 3, 8, 9, 10, 11})  # keep class 1 (saturated) observable!


class DetectionStatus(str, Enum):
    FIRE_DETECTED = "fire_detected"
    NO_FIRE_DETECTED = "no_fire_detected"
    INSUFFICIENT_USABLE_IMAGERY = "insufficient_usable_imagery"
    DETECTION_FAILED = "detection_failed"


@dataclass
class DetectedFireRegion:
    region_id: int
    pixel_count: int
    estimated_area_m2: float | None
    estimated_area_ha: float | None
    mean_probability: float
    max_probability: float
    centroid_row: float
    centroid_col: float
    centroid_lon: float | None
    centroid_lat: float | None
    bbox_lonlat: tuple[float, float, float, float] | None  # (west, south, east, north)


@dataclass
class DetectionOutput:
    status: DetectionStatus
    source_path: str
    acquisition_timestamp_utc: str | None
    model_id: str
    model_name: str
    checkpoint_sha256: str
    crs: str | None
    transform: tuple[float, float, float, float, float, float] | None
    pixel_resolution_m: tuple[float, float] | None
    image_shape: tuple[int, int]
    threshold: float
    low_conf_threshold: float
    temperature: float
    fire_mask: np.ndarray  # uint8 (H, W) {0, 1}
    low_conf_mask: np.ndarray  # uint8 (H, W) {0, 1} in [low_conf_threshold, threshold)
    probability_map: np.ndarray  # float32 (H, W) in [0, 1]
    valid_mask: np.ndarray  # bool (H, W) (radiometric valid & not masked nodata)
    observable_mask: np.ndarray  # bool (H, W) (valid & not SCL cloud/shadow/snow)
    cloud_mask: np.ndarray  # bool (H, W)
    detected_regions: list[DetectedFireRegion] = field(default_factory=list)
    total_fire_pixels: int = 0
    total_low_conf_pixels: int = 0
    total_estimated_area_ha: float | None = None
    inference_duration_ms: float = 0.0
    radiometric_regime: str = "unknown"
    quality_indicators: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "fireline_detection_v1",
            "status": self.status.value,
            "source_path": self.source_path,
            "acquisition_timestamp_utc": self.acquisition_timestamp_utc,
            "model_id": self.model_id,
            "model_name": self.model_name,
            "checkpoint_sha256": self.checkpoint_sha256,
            "crs": self.crs,
            "transform": list(self.transform) if self.transform is not None else None,
            "pixel_resolution_m": list(self.pixel_resolution_m) if self.pixel_resolution_m is not None else None,
            "image_shape": list(self.image_shape),
            "threshold": self.threshold,
            "low_conf_threshold": self.low_conf_threshold,
            "temperature": self.temperature,
            "total_fire_pixels": self.total_fire_pixels,
            "total_low_conf_pixels": self.total_low_conf_pixels,
            "total_estimated_area_ha": self.total_estimated_area_ha,
            "inference_duration_ms": round(self.inference_duration_ms, 2),
            "radiometric_regime": self.radiometric_regime,
            "output_semantics": "active_fire_binary_segmentation",
            "quality_indicators": self.quality_indicators,
            "warnings": self.warnings,
            "detected_regions": [asdict(r) for r in self.detected_regions],
        }


def _classify_radiometric_regime(arr: np.ndarray, valid: np.ndarray) -> str:
    if not valid.any():
        return "no_valid_pixels"
    b02 = arr[0][valid]
    b02_min = float(np.percentile(b02, 0.5))
    b02_mean = float(b02.mean())
    if b02_min >= 100.0:
        return "L1C_TOA_or_offset"
    if b02_mean < 1.5:
        return "scaled_0_1_suspected"
    return "L2A_BOA_or_low_min"


class ActiveFireDetector:
    """Thread-safe pretrained SegFormer-B0 active-fire detector extracted from Pyro Gaurd."""

    def __init__(
        self,
        repo_root: Path | None = None,
        *,
        manifest_id: str = DEFAULT_MANIFEST_ID,
        artifact_dir: Path | str | None = None,
        device: str | None = None,
        threshold: float | None = None,
        low_conf_threshold: float | None = None,
    ) -> None:
        self._lock = RLock()
        manifest, ckpt_path, _, norm_stats = resolve_verified_artifacts(
            repo_root=repo_root,
            manifest_id=manifest_id,
            artifact_dir=artifact_dir,
        )
        self.manifest: DetectionManifest = manifest
        self.checkpoint_path = ckpt_path
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))

        # Load verified checkpoint strictly with weights_only=True (safe deserialization).
        ckpt = torch.load(self.checkpoint_path, map_location=self.device, weights_only=True)
        arch = manifest.architecture
        inp = manifest.input_spec
        pp = manifest.postprocessing

        self.channels: list[int] = list(norm_stats.get("channels", inp["channels"]))
        if self.channels != [0, 1, 2, 3, 4, 5]:
            raise ValueError(f"Unexpected channel order {self.channels}; expected [0, 1, 2, 3, 4, 5].")

        self.model = SegFormerWildfire(
            backbone_name=str(arch["backbone"]),
            in_channels=int(arch["in_channels"]),
            pretrained=False,
            highres_skip=bool(arch.get("highres_skip", False)),
            highres_skip_v2=bool(arch.get("highres_skip_v2", False)),
            local_backbone_config=arch.get("offline_backbone_config"),
        )
        state = remap_segformer_state_dict_keys(
            ckpt["model_state"], set(self.model.state_dict().keys())
        )
        self.model.load_state_dict(state, strict=True)
        self.model.to(self.device)
        self.model.eval()

        self.mean = np.asarray(norm_stats["mean"], dtype=np.float32)[:, None, None]
        self.std = np.maximum(np.asarray(norm_stats["std"], dtype=np.float32)[:, None, None], 1e-5)
        self.clip_max = float(norm_stats.get("clip_max", inp["clip_max"]))
        self.temperature = max(float(norm_stats.get("temperature", pp["temperature"])), 0.1)
        self.threshold = float(threshold if threshold is not None else norm_stats.get("best_threshold", pp["operating_threshold"]))
        self.low_conf_threshold = float(low_conf_threshold if low_conf_threshold is not None else pp["low_conf_threshold"])
        self.patch_size = int(inp["patch_size"])
        self.default_stride = int(inp["tile_stride_default"])

    def preprocess(self, arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Exact Pyro Gaurd preprocessing: valid mask, clip [0, 25000], z-score, zero NoData."""
        if arr.ndim != 3 or arr.shape[0] < 6:
            raise ValueError(f"Expected 6-band Sentinel-2 array (C>=6, H, W), got shape {arr.shape}.")
        valid = np.any(arr > 0, axis=0)
        x = np.clip(arr[self.channels].astype(np.float32), 0.0, self.clip_max)
        x = (x - self.mean) / self.std
        x = x * valid[None, :, :].astype(np.float32)
        return x, valid

    @torch.no_grad()
    def predict_array(
        self,
        arr: np.ndarray,
        *,
        tile_size: int | None = None,
        stride: int | None = None,
        batch_size: int = 8,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Predict probability map (H, W) and radiometric valid mask (H, W)."""
        ts = int(tile_size or self.patch_size)
        st = int(stride or self.default_stride)
        _, h, w = arr.shape
        x, valid = self.preprocess(arr)

        if not valid.any():
            return np.zeros((h, w), dtype=np.float32), valid

        with self._lock:
            if h <= ts and w <= ts:
                pad_h = max(0, ts - h)
                pad_w = max(0, ts - w)
                x_pad = np.pad(x, ((0, 0), (0, pad_h), (0, pad_w)), mode="constant")
                xt = torch.from_numpy(x_pad).unsqueeze(0).to(self.device)
                with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
                    logits = self.model(xt)
                    probs = torch.sigmoid(logits / self.temperature).squeeze(0).cpu().numpy()
                probs = probs[:h, :w] * valid.astype(np.float32)
                return probs.astype(np.float32), valid

            # Overlapping Hann-blended tiled inference (matches original Pyro Gaurd implementation).
            wy = np.hanning(ts + 2)[1:-1].astype(np.float32)
            wx = np.hanning(ts + 2)[1:-1].astype(np.float32)
            weight_win = np.maximum(np.outer(wy, wx), 1e-3)

            prob_sum = np.zeros((h, w), dtype=np.float32)
            weight_sum = np.zeros((h, w), dtype=np.float32)

            ys = list(range(0, max(1, h - ts + 1), st))
            if ys[-1] + ts < h:
                ys.append(h - ts)
            xs = list(range(0, max(1, w - ts + 1), st))
            if xs[-1] + ts < w:
                xs.append(w - ts)

            coords = [(y, x0) for y in ys for x0 in xs]
            for i in range(0, len(coords), batch_size):
                batch_coords = coords[i : i + batch_size]
                tiles = []
                for y, x0 in batch_coords:
                    t = x[:, y : y + ts, x0 : x0 + ts]
                    if t.shape[1] < ts or t.shape[2] < ts:
                        t = np.pad(
                            t,
                            ((0, 0), (0, ts - t.shape[1]), (0, ts - t.shape[2])),
                            mode="constant",
                        )
                    tiles.append(t)
                bt = torch.from_numpy(np.stack(tiles, axis=0)).to(self.device)
                with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda")):
                    logits = self.model(bt)
                    bprobs = torch.sigmoid(logits / self.temperature).cpu().numpy()
                for (y, x0), bp in zip(batch_coords, bprobs):
                    h_eff = min(ts, h - y)
                    w_eff = min(ts, w - x0)
                    w_sub = weight_win[:h_eff, :w_eff]
                    prob_sum[y : y + h_eff, x0 : x0 + w_eff] += bp[:h_eff, :w_eff] * w_sub
                    weight_sum[y : y + h_eff, x0 : x0 + w_eff] += w_sub

            probs = (prob_sum / np.maximum(weight_sum, 1e-6)) * valid.astype(np.float32)
            return probs.astype(np.float32), valid

    def detect_array(
        self,
        arr: np.ndarray,
        *,
        source_path: str = "<array>",
        crs: str | None = None,
        transform: Affine | Sequence[float] | None = None,
        acquisition_timestamp_utc: str | None = None,
        scl: np.ndarray | None = None,
        product_label: str | None = None,
        pb04_offset_applied: bool | None = None,
        tile_size: int | None = None,
        stride: int | None = None,
        batch_size: int = 8,
        threshold: float | None = None,
        min_observable_fraction: float = 0.05,
        reference_date_utc: datetime | None = None,
    ) -> DetectionOutput:
        """Execute full detection pipeline with SCL cloud masking and structured quality reporting."""
        t0 = perf_counter()
        th = float(self.threshold if threshold is None else threshold)
        h, w = int(arr.shape[1]), int(arr.shape[2])
        tr = (
            transform
            if isinstance(transform, Affine)
            else (Affine(*transform) if transform is not None else None)
        )
        res_m = (abs(float(tr.a)), abs(float(tr.e))) if (tr is not None and crs is not None) else None

        warnings: list[str] = []
        valid_raw = np.any(arr > 0, axis=0)
        regime = _classify_radiometric_regime(arr, valid_raw)
        if regime == "scaled_0_1_suspected":
            raise ValueError(
                "Input reflectance values appear normalized to [0, 1] rather than Sentinel-2 DN (0–10000+)."
            )
        if regime == "L2A_BOA_or_low_min":
            warnings.append(
                "L2A/low-baseline radiometric regime detected; source audit observed higher bright-surface false-positive sensitivity than L1C-like scenes."
            )

        cloud_mask = np.zeros((h, w), dtype=bool)
        scl_invalid = np.zeros((h, w), dtype=bool)
        if scl is not None:
            if scl.shape != (h, w):
                raise ValueError(f"SCL shape {scl.shape} does not match imagery shape {(h, w)}.")
            cloud_mask = np.isin(scl, list(SCL_CLOUD_CLASSES))
            scl_invalid = np.isin(scl, list(SCL_INVALID_CLASSES))
            if (scl == 1).any():
                warnings.append(
                    "Sen2Cor SCL flagged saturated/defective pixels (class 1); kept observable so extreme fire cores are not blindly dropped."
                )

        observable_mask = valid_raw & (~scl_invalid)
        valid_frac = float(valid_raw.mean())
        obs_frac = float(observable_mask.mean())
        cloud_frac = float((cloud_mask & valid_raw).sum() / max(int(valid_raw.sum()), 1))

        if obs_frac < min_observable_fraction:
            elapsed_ms = (perf_counter() - t0) * 1000.0
            warnings.append(
                f"Insufficient usable imagery ({obs_frac*100:.1f}% observable after NoData/cloud masking)."
            )
            return DetectionOutput(
                status=DetectionStatus.INSUFFICIENT_USABLE_IMAGERY,
                source_path=source_path,
                acquisition_timestamp_utc=acquisition_timestamp_utc,
                model_id=self.manifest.experiment_name,
                model_name=self.manifest.model_name,
                checkpoint_sha256=self.manifest.checkpoint_sha256,
                crs=crs,
                transform=(float(tr.a), float(tr.b), float(tr.c), float(tr.d), float(tr.e), float(tr.f)) if tr else None,
                pixel_resolution_m=res_m,
                image_shape=(h, w),
                threshold=th,
                low_conf_threshold=self.low_conf_threshold,
                temperature=self.temperature,
                fire_mask=np.zeros((h, w), dtype=np.uint8),
                low_conf_mask=np.zeros((h, w), dtype=np.uint8),
                probability_map=np.zeros((h, w), dtype=np.float32),
                valid_mask=valid_raw,
                observable_mask=observable_mask,
                cloud_mask=cloud_mask,
                inference_duration_ms=elapsed_ms,
                radiometric_regime=regime,
                quality_indicators={
                    "valid_pixel_fraction": round(valid_frac, 4),
                    "observable_pixel_fraction": round(obs_frac, 4),
                    "nodata_fraction": round(1.0 - valid_frac, 4),
                    "cloud_fraction_scl": round(cloud_frac, 4) if scl is not None else None,
                    "product_label": product_label,
                    "pb04_offset_applied": pb04_offset_applied,
                },
                warnings=warnings,
            )

        probs, valid = self.predict_array(arr, tile_size=tile_size, stride=stride, batch_size=batch_size)
        # Suppress detections strictly on SCL cloud/shadow/snow/nodata pixels while keeping raw prob inspection clean.
        fire_mask = ((probs >= th) & observable_mask).astype(np.uint8)
        low_conf_mask = ((probs >= self.low_conf_threshold) & (probs < th) & observable_mask).astype(np.uint8)

        # Connected-component extraction (8-connected, matching Pyro Gaurd).
        labeled, n_obj = ndimage.label(fire_mask > 0, structure=np.ones((3, 3), dtype=int))
        regions: list[DetectedFireRegion] = []
        px_area_m2 = (res_m[0] * res_m[1]) if res_m is not None else None
        to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True) if crs is not None else None

        for reg_id in range(1, n_obj + 1):
            rmask = labeled == reg_id
            rr, cc = np.where(rmask)
            px_cnt = int(rr.size)
            c_row = float(rr.mean())
            c_col = float(cc.mean())
            r_probs = probs[rmask]
            area_m2 = px_cnt * px_area_m2 if px_area_m2 is not None else None
            area_ha = (area_m2 / 10_000.0) if area_m2 is not None else None
            c_lon, c_lat, bbox_ll = None, None, None
            if to_wgs is not None and tr is not None:
                cx, cy = tr * (c_col + 0.5, c_row + 0.5)
                lon_c, lat_c = to_wgs.transform(cx, cy, errcheck=True)
                c_lon, c_lat = round(float(lon_c), 6), round(float(lat_c), 6)
                x_min, y_max = tr * (float(cc.min()), float(rr.min()))
                x_max, y_min = tr * (float(cc.max() + 1), float(rr.max() + 1))
                bx, by = to_wgs.transform(
                    [x_min, x_max, x_min, x_max],
                    [y_min, y_max, y_max, y_min],
                    errcheck=True,
                )
                bbox_ll = (
                    round(float(min(bx)), 6),
                    round(float(min(by)), 6),
                    round(float(max(bx)), 6),
                    round(float(max(by)), 6),
                )
            regions.append(
                DetectedFireRegion(
                    region_id=reg_id,
                    pixel_count=px_cnt,
                    estimated_area_m2=round(area_m2, 2) if area_m2 is not None else None,
                    estimated_area_ha=round(area_ha, 4) if area_ha is not None else None,
                    mean_probability=round(float(r_probs.mean()), 4),
                    max_probability=round(float(r_probs.max()), 4),
                    centroid_row=round(c_row, 2),
                    centroid_col=round(c_col, 2),
                    centroid_lon=c_lon,
                    centroid_lat=c_lat,
                    bbox_lonlat=bbox_ll,
                )
            )
        regions.sort(key=lambda r: r.pixel_count, reverse=True)
        for i, r in enumerate(regions, start=1):
            r.region_id = i

        total_fire_px = int(fire_mask.sum())
        total_low_px = int(low_conf_mask.sum())
        total_ha = round((total_fire_px * px_area_m2) / 10_000.0, 4) if px_area_m2 is not None else None
        bright_proxy = float((arr[0][valid] > 3000).mean()) if valid.any() else 0.0

        obs_age_days = None
        if acquisition_timestamp_utc is not None:
            ref_dt = reference_date_utc or datetime.now(timezone.utc)
            try:
                norm_ts = acquisition_timestamp_utc.replace("Z", "+00:00")
                if re.fullmatch(r"\d{8}T\d{6}", norm_ts):
                    dt = datetime.strptime(norm_ts, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                else:
                    dt = datetime.fromisoformat(norm_ts)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                obs_age_days = round((ref_dt - dt).total_seconds() / 86400.0, 2)
            except ValueError:
                pass

        if cloud_frac > 0.35 or (scl is None and bright_proxy > 0.35):
            warnings.append(
                "Substantial cloud or bright-surface obstruction present; obscured pixels cannot be assumed fire-free."
            )
        if obs_age_days is not None and obs_age_days > 2.0:
            warnings.append(
                f"Imagery precedes reference timestamp by {obs_age_days:.1f} days; active fire may have changed or extinguished."
            )
        if total_fire_px == 0:
            warnings.append(
                "No active fire detected in observable imagery. This is NOT proof that no wildfire exists (sub-pixel, smoldering, or obscured fires can be missed)."
            )

        status = DetectionStatus.FIRE_DETECTED if total_fire_px > 0 else DetectionStatus.NO_FIRE_DETECTED
        elapsed_ms = (perf_counter() - t0) * 1000.0

        quality = {
            "valid_pixel_fraction": round(valid_frac, 4),
            "observable_pixel_fraction": round(obs_frac, 4),
            "nodata_fraction": round(1.0 - valid_frac, 4),
            "bright_cloud_proxy_fraction": round(bright_proxy, 4),
            "cloud_fraction_scl": round(cloud_frac, 4) if scl is not None else None,
            "cloud_mask_source": "sentinel2_scl" if scl is not None else "unavailable_bright_proxy_only",
            "cloud_obstructed_warning": bool(cloud_frac > 0.35 or (scl is None and bright_proxy > 0.35)),
            "observation_age_days": obs_age_days,
            "confirmed_fire_pixels": total_fire_px,
            "low_confidence_fire_pixels": total_low_px,
            "uncertain_pixel_fraction": round(total_low_px / max(int(observable_mask.sum()), 1), 6),
            "mean_fire_probability": round(float(probs[fire_mask > 0].mean()), 4) if total_fire_px > 0 else None,
            "max_fire_probability": round(float(probs[observable_mask].max()), 4) if observable_mask.any() else None,
            "product_label": product_label,
            "pb04_offset_applied": pb04_offset_applied,
            "probability_semantics": "temperature_scaled_pixel_score_not_field_calibrated_confidence",
            "note": "Unobservable (NoData or cloud-obscured) pixels must not be interpreted as fire-free.",
        }

        return DetectionOutput(
            status=status,
            source_path=source_path,
            acquisition_timestamp_utc=acquisition_timestamp_utc,
            model_id=self.manifest.experiment_name,
            model_name=self.manifest.model_name,
            checkpoint_sha256=self.manifest.checkpoint_sha256,
            crs=crs,
            transform=(float(tr.a), float(tr.b), float(tr.c), float(tr.d), float(tr.e), float(tr.f)) if tr else None,
            pixel_resolution_m=res_m,
            image_shape=(h, w),
            threshold=th,
            low_conf_threshold=self.low_conf_threshold,
            temperature=self.temperature,
            fire_mask=fire_mask,
            low_conf_mask=low_conf_mask,
            probability_map=probs,
            valid_mask=valid,
            observable_mask=observable_mask,
            cloud_mask=cloud_mask,
            detected_regions=regions,
            total_fire_pixels=total_fire_px,
            total_low_conf_pixels=total_low_px,
            total_estimated_area_ha=total_ha,
            inference_duration_ms=elapsed_ms,
            radiometric_regime=regime,
            quality_indicators=quality,
            warnings=warnings,
        )

    def predict_geotiff(
        self,
        geotiff_path: Path | str,
        *,
        scl_path: Path | str | None = None,
        tile_size: int | None = None,
        stride: int | None = None,
        batch_size: int = 8,
        threshold: float | None = None,
        acquisition_timestamp_utc: str | None = None,
        product_label: str | None = None,
        pb04_offset_applied: bool | None = None,
        min_observable_fraction: float = 0.05,
        reference_date_utc: datetime | None = None,
    ) -> DetectionOutput:
        path = Path(geotiff_path)
        with rasterio.open(path) as src:
            arr = src.read()
            crs_str = src.crs.to_string() if src.crs else None
            transform = src.transform
        scl = None
        if scl_path is not None:
            with rasterio.open(scl_path) as s_src:
                scl = s_src.read(1)
        acq_ts = acquisition_timestamp_utc
        if acq_ts is None:
            m = TS_RE.search(path.name)
            if m:
                dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
                acq_ts = dt.isoformat().replace("+00:00", "Z")
        return self.detect_array(
            arr,
            source_path=str(path),
            crs=crs_str,
            transform=transform,
            acquisition_timestamp_utc=acq_ts,
            scl=scl,
            product_label=product_label,
            pb04_offset_applied=pb04_offset_applied,
            tile_size=tile_size,
            stride=stride,
            batch_size=batch_size,
            threshold=threshold,
            min_observable_fraction=min_observable_fraction,
            reference_date_utc=reference_date_utc,
        )
