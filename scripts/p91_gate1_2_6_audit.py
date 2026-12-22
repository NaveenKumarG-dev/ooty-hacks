"""Gates 1, 2 & 6: Exact Phase 9 probability trace, physical unit verification, and PyroStack metric decomposition.

Strictly read-only diagnostic (zero model changes, zero training, zero tuning on BLACKOUT).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from fireline.blackout.config import CAL_SCENARIO, GRID_H, GRID_W, RAW_DIR
from fireline.observability.blackout_adapter import (
    build_blackout_packet_store,
    load_blackout_terrain_adapter,
)
from fireline.observability.corruption import CorruptionConfig, corrupt_trajectory
from fireline.observability.packet_store import GenericCausalPacketStore, normalize_thermal_packets, normalize_weather_packets
from fireline.observability.reconstruction import (
    GenericSensorModel,
    GenericTransitionModel,
    NEIGHBORS_8,
    _shift_burn,
    forecast_paired_generalized,
    reconstruct_state_generalized,
)
from fireline.observability.weather_recon import reconstruct_vector_weather
from scripts.p9_independent_observability import (
    EVAL_CHECKPOINTS,
    SEED,
    _select_disjoint_incidents,
    _simulate_pyrostack_episode,
)

OUT_DIR = Path("reports/phase_9_1")
FROZEN_P9 = Path("artifacts/phase_9/generalized_frozen_config.json")


def _bin_m(yt: np.ndarray, yp: np.ndarray, thr: float = 0.5) -> dict[str, Any]:
    yt = np.asarray(yt, dtype=int)
    yp = np.clip(np.asarray(yp, dtype=np.float64), 0.0, 1.0)
    pred = (yp >= thr).astype(int)
    tp = int(((pred == 1) & (yt == 1)).sum())
    fp = int(((pred == 1) & (yt == 0)).sum())
    fn = int(((pred == 0) & (yt == 1)).sum())
    both = len(np.unique(yt)) == 2
    return {
        "n": int(len(yt)),
        "pos": int(yt.sum()),
        "prev": float(yt.mean()) if len(yt) else 0.0,
        "brier": float(brier_score_loss(yt, yp)) if len(yt) else 0.0,
        "log_loss": float(log_loss(yt, np.clip(yp, 1e-12, 1 - 1e-12), labels=[0, 1])) if len(yt) else 0.0,
        "roc_auc": float(roc_auc_score(yt, yp)) if both else None,
        "ap": float(average_precision_score(yt, yp)) if both else None,
        "iou": float(tp / max(1, tp + fp + fn)),
        "f1": float(2 * tp / max(1, 2 * tp + fp + fn)),
    }


def _trace_tick_by_tick(
    terrain: Any,
    store: GenericCausalPacketStore,
    tmodel: GenericTransitionModel,
    smodel: GenericSensorModel,
    cfg: dict[str, Any],
    scenario_id: str,
    cutoff: int = 30,
    ignition_cell: str = "C2015",
) -> list[dict[str, Any]]:
    """Instrument every single tick 0..cutoff of Phase 9's Bayesian recursion."""
    H, W = terrain.shape
    D = int(cfg["burn_duration"])
    rs = float(cfg["rate_scale"])
    ow = float(cfg["obs_weight"])
    max_llr = float(cfg["max_step_llr"])
    snap = store.get_available(scenario_id, cutoff)
    wx = reconstruct_vector_weather(snap.weather, cutoff, grid_h=H, grid_w=W, forecast_horizon=6, robust=True)

    B = np.zeros((D + 2, H, W), dtype=np.float64)
    B[0] = 1.0
    idx = int(ignition_cell[1:])
    ir, ic = idx // W, idx % W
    B[0, ir, ic] = 0.0
    B[1, ir, ic] = 1.0

    tp_v = snap.thermal[snap.thermal["is_valid"]] if not snap.thermal.empty else snap.thermal
    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool]]] = {}
    if not tp_v.empty:
        for row in tp_v.itertuples(index=False):
            r, c = divmod(int(str(row.cell_id)[1:]), W)
            if terrain.burnable[r, c]:
                obs_by_step.setdefault(int(row.event_step), []).append(
                    (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag))
                )

    trace_rows: list[dict[str, Any]] = []
    bm = terrain.burnable
    nb_valid = int(bm.sum())
    nb_invalid = int((~bm).sum())

    def _record(tau: int, mean_haz: float, max_p_ign: float, n_obs: int, n_llr_clipped: int) -> None:
        pb = B[1 : D + 1].sum(axis=0)[bm]
        pa = (1.0 - B[0])[bm]
        pc = B[D + 1][bm]
        pu = B[0][bm]
        p_clip = np.clip(pa, 1e-12, 1.0 - 1e-12)
        ent = float(-(p_clip * np.log(p_clip) + (1.0 - p_clip) * np.log(1.0 - p_clip)).mean())
        trace_rows.append({
            "tick": tau,
            "mean_p_burn": float(pb.mean()),
            "sum_p_burn_cells": float(pb.sum()),
            "mean_p_aff": float(pa.mean()),
            "sum_p_aff_cells": float(pa.sum()),
            "expected_new_cells": float(pa.sum() - (trace_rows[-1]["sum_p_aff_cells"] if trace_rows else 1.0)),
            "mass_unaffected": float(pu.sum()),
            "mass_burning": float(pb.sum()),
            "mass_cooled": float(pc.sum()),
            "mass_total_burnable": float((pu + pb + pc).sum()),
            "frac_aff_near_0_lt_1e3": float((pa < 1e-3).mean()),
            "frac_aff_near_1_gt_999e3": float((pa > 0.999).mean()),
            "mean_entropy_aff": ent,
            "valid_cells": nb_valid,
            "nonburnable_cells": nb_invalid,
            "mean_effective_p_ign": mean_haz,
            "max_p_ign": max_p_ign,
            "n_obs_assimilated": n_obs,
            "n_cells_llr_clipped": n_llr_clipped,
        })

    _record(0, 0.0, 0.0, len(obs_by_step.get(0, [])), 0)
    for tau in range(1, cutoff + 1):
        w = wx.history[tau]
        ep = tmodel.predict_edge_matrix(terrain, w.u_grid, w.v_grid)
        pb_prev = B[1 : D + 1].sum(axis=0)
        log_not = np.zeros((H, W), dtype=np.float64)
        for k in range(8):
            nb = _shift_burn(pb_prev, k)
            pe = np.clip(ep[k] * rs, 0.0, 0.999999)
            log_not += np.log(np.clip(1.0 - pe * nb, 1e-12, 1.0))
        p_ign = np.where(bm, np.clip(1.0 - np.exp(log_not), 0.0, 1.0), 0.0)
        Bn = np.zeros_like(B)
        Bn[0] = B[0] * (1.0 - p_ign)
        Bn[1] = B[0] * p_ign
        if D > 1:
            Bn[2 : D + 1] = B[1:D]
        Bn[D + 1] = B[D + 1] + B[D]
        Bn[0, ~bm] = 1.0
        Bn[1:, ~bm] = 0.0
        B = Bn

        ol = obs_by_step.get(tau, [])
        n_clip = 0
        if ol:
            acc: dict[tuple[int, int], np.ndarray] = {}
            for src, r, c, y, q, cfl in ol:
                ll = smodel.log_likelihood_single(src, y, q, use_reliability=True, conflict_flag=cfl, obs_weight=ow)
                key = (r, c)
                acc[key] = acc[key] + ll if key in acc else ll.copy()
            for (r, c), ll in acc.items():
                raw_diff = ll - float(ll.max())
                if (raw_diff < -max_llr).any():
                    n_clip += 1
                ll = np.clip(raw_diff, -max_llr, 0.0)
                lp = np.log(np.maximum(B[:, r, c], 1e-15))
                lp[0] += ll[0]
                lp[1 : D + 1] += ll[1]
                lp[D + 1] += ll[2]
                lp -= float(lp.max())
                po = np.exp(lp)
                B[:, r, c] = po / float(po.sum())
        _record(tau, float(p_ign[bm].mean()), float(p_ign[bm].max()), len(ol), n_clip)
    return trace_rows


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(FROZEN_P9.read_text(encoding="utf-8"))
    tmodel = GenericTransitionModel.load(Path(cfg["transition_model_path"]))
    sm_d = cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability={}, r_unknown=sm_d["r_unknown"], conflict_penalty=sm_d["conflict_penalty"],
    )

    # 1. Tick-by-tick trace on CAL01 (read-only diagnosis — zero tuning!).
    terrain_bo = load_blackout_terrain_adapter(RAW_DIR / "core_reference/terrain.csv")
    store_bo = build_blackout_packet_store(RAW_DIR / "thermal_packets.csv", RAW_DIR / "weather_packets.csv")
    trace = _trace_tick_by_tick(terrain_bo, store_bo, tmodel, smodel, cfg, CAL_SCENARIO, cutoff=30)
    pd.DataFrame(trace).to_csv(OUT_DIR / "STATE_TRANSITION_TRACE.csv", index=False)
    print("=== GATE 1: TICK-BY-TICK TRACE ON CAL01 (Phase 9 Frozen) ===")
    for r in trace[:12] + [trace[18], trace[30]]:
        print(
            f"  t={r['tick']:2d}: sum_burn={r['sum_p_burn_cells']:6.3f} sum_aff={r['sum_p_aff_cells']:6.3f} "
            f"mean_aff={r['mean_p_aff']:.6f} max_p_ign={r['max_p_ign']:.5f} obs={r['n_obs_assimilated']:3d} clip={r['n_cells_llr_clipped']:2d}"
        )

    # 2. Check exact physical edge probabilities & unit audit (PyroStack model vs continuous-time hazard!).
    u_test = np.full((64, 64), 8.0)
    v_test = np.zeros((64, 64))
    ep_p9 = tmodel.predict_edge_matrix(terrain_bo, u_test, v_test)
    # Test representative physical edge at fuel=0.65, moisture=0.15, slope=0, tailwind=8 m/s, d=100 m
    z_val = float(tmodel.intercept + np.dot(tmodel.coefs, [0.65, 0.15, 0.0, 0.0, 8.0, 100.0]))
    p_edge_raw_8ms = float(1.0 / (1.0 + np.exp(-z_val)))
    p_edge_scaled_8ms = p_edge_raw_8ms * float(cfg["rate_scale"])

    # Also inspect raw positive frequency definitions ONLY (no fitting!) between PyroStack 2019 & BLACKOUT summary!
    p9_obs = json.loads(Path("reports/phase_9/observability_eval_raw.json").read_text(encoding="utf-8"))
    bo_ht = pd.read_csv(RAW_DIR / "core_reference/historical_transitions.csv")
    domain_audit = {
        "phase9_eval_meaning_correction": (
            "In Phase 9 report, `E[aff] = 1.0` denoted 1.0 EXPECTED AFFECTED CELL (specifically the ignition seed C2015, "
            "i.e., mean cell probability 1/3890 = 0.000257), NOT probability 1.0 per cell! There was NO upward saturation to 100% burned — "
            "there was EXTINCTION / COLLAPSE TO ZERO SPREAD (1 cell affected out of 3,890 burnable cells)."
        ),
        "p9_tmodel_coefs": {"intercept": tmodel.intercept, "coefs": tmodel.coefs.tolist(), "feature_names": ["fuel_density", "moisture", "moisture_missing", "slope_deg", "wind_toward_target_ms", "distance_m"]},
        "p9_edge_prob_at_8ms_tailwind_100m": p_edge_raw_8ms,
        "p9_edge_prob_after_rate_scale_0_45": p_edge_scaled_8ms,
        "implied_spread_velocity_m_per_min_if_hazard": float(-np.log(max(1e-12, 1.0 - p_edge_scaled_8ms)) * 100.0 / 10.0),
        "pyrostack_2019_sample_stats": {
            "n_rows": p9_obs["transition_oof_2019"]["logistic_linear"]["n"],
            "positives": p9_obs["transition_oof_2019"]["logistic_linear"]["pos"],
            "positive_rate": p9_obs["transition_oof_2019"]["logistic_linear"]["pos"] / p9_obs["transition_oof_2019"]["logistic_linear"]["n"],
            "wind_definition": "PyroStack issue-time mean wind (many calm/moderate hours), constant fuel=0.65, AnisotropicCAModel(base_ros_ms=0.005)",
        },
        "blackout_historical_transitions_audit_readonly": {
            "n_rows": int(len(bo_ht)),
            "positives": int(bo_ht["ignited_next_step"].sum()),
            "positive_rate": float(bo_ht["ignited_next_step"].mean()),
            "fuel_range": [float(bo_ht["fuel_density"].min()), float(bo_ht["fuel_density"].max())],
            "moisture_range": [float(bo_ht["moisture"].min()), float(bo_ht["moisture"].max())],
            "wind_toward_range_ms": [float(bo_ht["wind_toward_target_ms"].min()), float(bo_ht["wind_toward_target_ms"].max())],
            "distance_values_m": sorted(bo_ht["distance_m"].unique().tolist()),
            "sampling_note": "Both sample 8-neighbor directed edges (100m/141.42m, 10-min step) conditioned on burning source; however raw prevalence ratio (22.5x) also reflects covariate distribution (wind/fuel/moisture/speed) and CANNOT be used directly as a physical velocity multiplier!",
        },
        "phase9_p_ign_tick1_cal01": trace[1]["max_p_ign"],
        "phase9_p_burn_tick6_cal01": trace[6]["sum_p_burn_cells"],
        "phase9_p_aff_tick30_cal01": trace[30]["sum_p_aff_cells"],
    }

    # 3. Gate 6: Verify PyroStack 2023 IoU=0.9508 & Brier=0.0019 against persistence & front-boundary slices!
    print("\n=== GATE 6: PYROSTACK 2023 METRIC DECOMPOSITION (VERIFYING IoU=0.9508 / Brier=0.0019!) ===")
    params = {"aniso": {"rate": 0.005, "wind": 0.08}, "iso": {"rate": 0.004}, "grouped": {"rate": 0.2, "waf": 0.7, "grass": 0.25, "woody": 2.0}}
    _, sel23, _ = _select_disjoint_incidents(n_train=10, n_val=10)
    va_eps = [e for r in sel23 if (e := _simulate_pyrostack_episode(r, params)) is not None]
    nom_cfg = CorruptionConfig(profile_name="nominal_partial_obs", seed=SEED)
    # Collect exact slices: ALL burnable, UNAFFECTED-at-t0, FRONT-BOUNDARY (within 2 cells of t0 fire), NEW_3, NEW_6, BURNING_NOW, AFFECTED_NOW.
    from scipy.ndimage import binary_dilation
    slices: dict[str, dict[str, tuple[list[np.ndarray], list[np.ndarray]]]] = {}
    for meth in ("t0_persistence", "cum_obs_union", "latest_obs", "physics_only", "generalized_hybrid"):
        slices[meth] = {s: ([], []) for s in ("aff_all", "aff_new_since_t0_unaff", "aff_front_band_2", "burning_now", "new_3", "new_6")}

    for i, ep in enumerate(va_eps):
        ecfg = CorruptionConfig(**{**nom_cfg.__dict__, "seed": nom_cfg.seed + i * 31})
        tp, wp, _ = corrupt_trajectory(ep["event_id"], ep["states"], ep["wind_speed_ms"], ep["wind_from_deg"], config=ecfg)
        st = GenericCausalPacketStore(normalize_thermal_packets(tp), normalize_weather_packets(wp))
        init_m = ep["states"][0] == 1
        bm = ep["terrain"].burnable
        unaff0 = ~init_m & bm
        front_band = binary_dilation(init_m, iterations=2) & (~init_m) & bm
        for ck in EVAL_CHECKPOINTS:
            snap = st.get_available(ep["event_id"], ck)
            aff_t = ((ep["states"][ck] == 1) | (ep["states"][ck] == 2))
            brn_t = (ep["states"][ck] == 1)
            n3_t = (~aff_t) & ((ep["states"][ck + 3] == 1) | (ep["states"][ck + 3] == 2))
            n6_t = (~aff_t) & ((ep["states"][ck + 6] == 1) | (ep["states"][ck + 6] == 2))
            # Cumulative observation union (>= 0.5 seen by ck)
            cum_obs = init_m.astype(np.float64).copy()
            if not snap.thermal.empty:
                tv = snap.thermal[snap.thermal["is_valid"] & (snap.thermal["thermal_norm"] >= 0.5)]
                for row in tv.itertuples(index=False):
                    r, c = (int(row.row), int(row.col))
                    if bm[r, c]:
                        cum_obs[r, c] = 1.0

            rec_phys = reconstruct_state_generalized(snap, ep["terrain"], init_m, tmodel, smodel, burn_duration=6, rate_scale=float(cfg["rate_scale"]), use_observations=False)
            fc_phys = forecast_paired_generalized(rec_phys, ep["terrain"], tmodel, h1_steps=3, h2_steps=6, n_ensemble=32, rate_scale=float(cfg["rate_scale"]), seed=SEED)
            rec_hyb = reconstruct_state_generalized(snap, ep["terrain"], init_m, tmodel, smodel, burn_duration=6, rate_scale=float(cfg["rate_scale"]), obs_weight=1.0)
            fc_hyb = forecast_paired_generalized(rec_hyb, ep["terrain"], tmodel, h1_steps=3, h2_steps=6, n_ensemble=32, rate_scale=float(cfg["rate_scale"]), seed=SEED)
            rec_lat = reconstruct_state_generalized(snap, ep["terrain"], init_m, tmodel, smodel, burn_duration=6, mode="latest_obs")

            preds_map = {
                "t0_persistence": (init_m.astype(float), np.zeros((64, 64)), np.zeros((64, 64)), np.zeros((64, 64))),
                "cum_obs_union": (cum_obs, np.zeros((64, 64)), np.zeros((64, 64)), np.zeros((64, 64))),
                "latest_obs": (rec_lat.p_affected, rec_lat.p_burning, np.zeros((64, 64)), np.zeros((64, 64))),
                "physics_only": (fc_phys.affected_now, fc_phys.burning_now, fc_phys.new_affected_h1, fc_phys.new_affected_h2),
                "generalized_hybrid": (fc_hyb.affected_now, fc_hyb.burning_now, fc_hyb.new_affected_h1, fc_hyb.new_affected_h2),
            }
            for meth, (pa, pb, p3, p6) in preds_map.items():
                slices[meth]["aff_all"][0].append(aff_t[bm]); slices[meth]["aff_all"][1].append(pa[bm])
                slices[meth]["aff_new_since_t0_unaff"][0].append(aff_t[unaff0]); slices[meth]["aff_new_since_t0_unaff"][1].append(pa[unaff0])
                slices[meth]["aff_front_band_2"][0].append(aff_t[front_band]); slices[meth]["aff_front_band_2"][1].append(pa[front_band])
                slices[meth]["burning_now"][0].append(brn_t[bm]); slices[meth]["burning_now"][1].append(pb[bm])
                slices[meth]["new_3"][0].append(n3_t[bm]); slices[meth]["new_3"][1].append(p3[bm])
                slices[meth]["new_6"][0].append(n6_t[bm]); slices[meth]["new_6"][1].append(p6[bm])

    pyro_decomp: dict[str, Any] = {}
    for meth, sd in slices.items():
        pyro_decomp[meth] = {sk: _bin_m(np.concatenate(yt), np.concatenate(yp)) for sk, (yt, yp) in sd.items()}
        d = pyro_decomp[meth]
        print(
            f"  {meth:20s}: aff_all IoU={d['aff_all']['iou']:.4f} (br={d['aff_all']['brier']:.4f}) | "
            f"NEW_ONLY IoU={d['aff_new_since_t0_unaff']['iou']:.4f} (AP={d['aff_new_since_t0_unaff']['ap'] or 0:.4f}) | "
            f"FRONT_2 IoU={d['aff_front_band_2']['iou']:.4f} | "
            f"new6 AP={d['new_6']['ap'] or 0:.4f}"
        )

    payload = {
        "phase9_trace_summary": {"n_ticks": len(trace), "first_tick_zero_burn": next((r["tick"] for r in trace if r["sum_p_burn_cells"] < 0.01), None)},
        "domain_shift_audit": domain_audit,
        "pyrostack_metric_decomposition": pyro_decomp,
        "frozen_p9_sha256": hashlib.sha256(FROZEN_P9.read_bytes()).hexdigest().upper(),
    }
    (OUT_DIR / "BASELINE_REPRODUCTION.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT_DIR / 'BASELINE_REPRODUCTION.json'} and STATE_TRANSITION_TRACE.csv")


if __name__ == "__main__":
    main()
