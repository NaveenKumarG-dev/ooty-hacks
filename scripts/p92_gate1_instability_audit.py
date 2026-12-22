"""Gate 1: Forensic Bayesian likelihood instability trace & observation-evidence audit.

Strictly read-only against frozen Phase 9.1 `run_multi_regime_filter` — zero code changes,
zero parameter tuning on CAL01 or any hidden mission scenario.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from fireline.blackout.config import CAL_SCENARIO, RAW_DIR
from fireline.observability.blackout_adapter import (
    build_blackout_packet_store,
    load_blackout_terrain_adapter,
)
from fireline.observability.corruption import CorruptionConfig, SyntheticSourceSpec, corrupt_trajectory
from fireline.observability.packet_store import (
    GenericCausalPacketStore,
    normalize_thermal_packets,
    normalize_weather_packets,
)
from fireline.observability.reconstruction import GenericSensorModel, _shift_burn, build_generic_terrain
from fireline.observability.regime_adaptive import DEFAULT_PHYSICAL_REGIMES, PhysicalRegime, run_multi_regime_filter
from fireline.observability.weather_recon import reconstruct_vector_weather

OUT_DIR = Path("reports/phase_9_2")
FROZEN_P91 = Path("artifacts/phase_9_1/frozen_regime_config.json")


def _trace_p91_filter(
    label: str,
    snap: Any,
    terrain: Any,
    init_mask: np.ndarray,
    smodel: GenericSensorModel,
    cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Mirror Phase 9.1 `run_multi_regime_filter` exactly while logging every term."""
    H, W = terrain.shape
    regimes = DEFAULT_PHYSICAL_REGIMES
    M_reg = len(regimes)
    D = regimes[0].burn_duration_steps
    dt_min = float(cfg["dt_min"])
    wt = float(cfg["weight_temp"])
    mf = float(cfg["mix_floor"])
    ow = float(cfg["obs_weight"])
    max_llr = float(cfg["max_step_llr"])

    wx = reconstruct_vector_weather(snap.weather, snap.cutoff_step, grid_h=H, grid_w=W, forecast_horizon=6, robust=True)
    init_ok = init_mask.astype(bool) & terrain.burnable
    beliefs = []
    for _ in range(M_reg):
        B = np.zeros((D + 2, H, W), dtype=np.float64)
        B[0] = 1.0
        B[0, init_ok] = 0.0
        B[1, init_ok] = 1.0
        beliefs.append(B)
    weights = np.full(M_reg, 1.0 / M_reg, dtype=np.float64)

    tp = snap.thermal
    tv = tp[tp["is_valid"]].copy() if not tp.empty else tp.copy()
    has_rc = "row" in tv.columns and "col" in tv.columns
    if not tv.empty and not has_rc:
        rc = tv["cell_id"].astype(str).str[1:].astype(int)
        tv["row"] = rc // W
        tv["col"] = rc % W

    # Audit duplicates, semantic duplicates, multi-source overlap, delay distribution!
    n_raw_rows = int(len(tp))
    n_valid = int(len(tv))
    n_dup_pkt_id = int(tp["packet_id"].duplicated().sum()) if not tp.empty else 0
    n_sem_dup = int(tv.duplicated(["source_id", "cell_id", "event_step"]).sum()) if not tv.empty else 0
    n_multi_src_cell_step = int(tv.duplicated(["cell_id", "event_step"]).sum() - n_sem_dup) if not tv.empty else 0
    n_delayed = int((tv["delay_steps"] > 0).sum()) if not tv.empty else 0
    n_conflict = int(tv["conflict_flag"].sum()) if not tv.empty else 0
    src_counts = tv["source_id"].value_counts().to_dict() if not tv.empty else {}
    n_unique_cell_step = int(len(tv.drop_duplicates(["cell_id", "event_step"]))) if not tv.empty else 0
    # Compute correlation inflation factor (packets / unique cell-steps).
    inflation = float(n_valid / max(1, n_unique_cell_step)) if n_valid else 1.0

    obs_by_step: dict[int, list[tuple[str, int, int, float, float, bool, str]]] = {}
    assimilated_ids: list[str] = []
    if not tv.empty:
        for row in tv.itertuples(index=False):
            r, c = int(row.row), int(row.col)
            if terrain.burnable[r, c]:
                obs_by_step.setdefault(int(row.event_step), []).append(
                    (str(row.source_id), r, c, float(row.thermal_norm), float(row.quality_hint_clean), bool(row.conflict_flag), str(row.packet_id))
                )

    rows: list[dict[str, Any]] = []
    switches = 0
    prev_dom = int(np.argmax(weights))

    def _assimilate(step: int) -> None:
        nonlocal weights, switches, prev_dom
        ol = obs_by_step.get(step)
        if not ol:
            return
        cell_ll: dict[tuple[int, int], np.ndarray] = {}
        cell_pkts: dict[tuple[int, int], int] = {}
        for src, r, c, y, q, cfl, pid in ol:
            assimilated_ids.append(pid)
            ll = smodel.log_likelihood_single(src, y, q, use_reliability=True, conflict_flag=cfl, obs_weight=ow)
            key = (r, c)
            cell_ll[key] = cell_ll[key] + ll if key in cell_ll else ll.copy()
            cell_pkts[key] = cell_pkts.get(key, 0) + 1

        marg_ll = np.zeros(M_reg, dtype=np.float64)
        n_clip_cells = 0
        n_multi_pkt_cells = sum(1 for v in cell_pkts.values() if v > 1)
        for m in range(M_reg):
            B = beliefs[m]
            m_sum = 0.0
            for (r, c), raw_ll in cell_ll.items():
                diff = raw_ll - float(raw_ll.max())
                if m == 0 and (diff < -max_llr).any():
                    n_clip_cells += 1
                ll_c = np.clip(diff, -max_llr, 0.0)
                like3 = np.exp(ll_c)
                prior3 = np.array([B[0, r, c], B[1 : D + 1, r, c].sum(), B[D + 1, r, c]], dtype=np.float64)
                p_marg = max(1e-12, float(np.dot(prior3, like3)))
                m_sum += math.log(p_marg)

                lp = np.log(np.maximum(B[:, r, c], 1e-15))
                lp[0] += ll_c[0]
                lp[1 : D + 1] += ll_c[1]
                lp[D + 1] += ll_c[2]
                lp -= float(lp.max())
                po = np.exp(lp)
                B[:, r, c] = po / float(po.sum())
            marg_ll[m] = m_sum

        w_prior = (1.0 - mf) * weights + mf / M_reg
        prior_log_span = float(np.log(w_prior.max()) - np.log(w_prior.min()))
        ll_span = float(marg_ll.max() - marg_ll.min())
        scaled_ll_span = wt * ll_span
        log_w = np.log(np.maximum(w_prior, 1e-15)) + wt * (marg_ll - float(marg_ll.max()))
        log_w -= float(log_w.max())
        w_new = np.exp(log_w)
        weights = w_new / float(w_new.sum())
        dom = int(np.argmax(weights))
        if dom != prev_dom:
            switches += 1
            prev_dom = dom
        ent = float(-np.sum(weights * np.log(np.maximum(weights, 1e-15))))
        rows.append({
            "stream": label,
            "step": step,
            "n_pkts": len(ol),
            "n_unique_cells": len(cell_ll),
            "n_multi_pkt_cells": n_multi_pkt_cells,
            "n_clip_cells": n_clip_cells,
            "marg_ll_R1": float(marg_ll[0]),
            "marg_ll_R2": float(marg_ll[1]),
            "marg_ll_R3": float(marg_ll[2]),
            "marg_ll_R4": float(marg_ll[3]),
            "marg_ll_R5": float(marg_ll[4]),
            "ll_span_raw_nats": ll_span,
            "ll_span_tempered_nats": scaled_ll_span,
            "prior_log_span_nats": prior_log_span,
            "likelihood_overpowers_prior": bool(scaled_ll_span > prior_log_span),
            "mean_ll_per_cell": float(ll_span / max(1, len(cell_ll))),
            "w_R1": float(weights[0]),
            "w_R2": float(weights[1]),
            "w_R3": float(weights[2]),
            "w_R4": float(weights[3]),
            "w_R5": float(weights[4]),
            "dominant_regime": regimes[dom].regime_id,
            "weight_entropy": ent,
            "sum_p_aff_R3": float((1.0 - beliefs[2][0])[terrain.burnable].sum()),
            "sum_p_aff_mix": float(sum(weights[m] * (1.0 - beliefs[m][0])[terrain.burnable].sum() for m in range(M_reg))),
            "weights_finite_ok": bool(np.isfinite(weights).all() and np.isclose(weights.sum(), 1.0, atol=1e-12)),
        })

    _assimilate(0)
    for tau in range(1, snap.cutoff_step + 1):
        w = wx.history[tau]
        for m, reg in enumerate(regimes):
            ep = reg.edge_probs(terrain, w.u_grid, w.v_grid, dt_min=dt_min)
            B = beliefs[m]
            pb_prev = B[1 : D + 1].sum(axis=0)
            log_not = np.zeros((H, W), dtype=np.float64)
            for k in range(8):
                nb = _shift_burn(pb_prev, k)
                log_not += np.log(np.clip(1.0 - ep[k] * nb, 1e-12, 1.0))
            p_ign = np.where(terrain.burnable, np.clip(1.0 - np.exp(log_not), 0.0, 1.0), 0.0)
            Bn = np.zeros_like(B)
            Bn[0] = B[0] * (1.0 - p_ign)
            Bn[1] = B[0] * p_ign
            if D > 1:
                Bn[2 : D + 1] = B[1:D]
            Bn[D + 1] = B[D + 1] + B[D]
            Bn[0, ~terrain.burnable] = 1.0
            Bn[1:, ~terrain.burnable] = 0.0
            beliefs[m] = Bn
        _assimilate(tau)

    # Check exact double-counting of packet_id inside a single filter run!
    n_assimilated = len(assimilated_ids)
    n_unique_assimilated = len(set(assimilated_ids))
    # Also check determinism across replay from scratch at cutoff=54 vs cutoff=66!
    evidence = {
        "stream": label,
        "cutoff_step": snap.cutoff_step,
        "n_raw_rows": n_raw_rows,
        "n_valid_rows": n_valid,
        "n_dup_packet_id": n_dup_pkt_id,
        "n_semantic_dup_same_src_cell_step": n_sem_dup,
        "n_multi_source_same_cell_step": n_multi_src_cell_step,
        "n_unique_cell_steps": n_unique_cell_step,
        "packet_per_cell_step_inflation": inflation,
        "n_delayed_gt_0": n_delayed,
        "n_conflict_flagged": n_conflict,
        "source_counts": src_counts,
        "n_assimilated_calls": n_assimilated,
        "n_unique_assimilated_ids": n_unique_assimilated,
        "double_counted_packet_ids_in_run": n_assimilated - n_unique_assimilated,
        "regime_switches": switches,
        "n_steps_ll_overpowers_prior": int(sum(1 for r in rows if r["likelihood_overpowers_prior"])),
        "max_ll_span_raw_nats": float(max((r["ll_span_raw_nats"] for r in rows), default=0.0)),
        "max_ll_span_tempered_nats": float(max((r["ll_span_tempered_nats"] for r in rows), default=0.0)),
        "max_step_pkts": int(max((r["n_pkts"] for r in rows), default=0)),
        "dominant_final": rows[-1]["dominant_regime"] if rows else None,
        "final_weights": {k: rows[-1][f"w_{k}"] for k in ("R1", "R2", "R3", "R4", "R5")} if rows else {},
    }
    return rows, evidence


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(FROZEN_P91.read_text(encoding="utf-8"))
    sm_d = cfg["sensor_model"]
    smodel = GenericSensorModel(
        mu_unaff=sm_d["mu_unaff"], sig_unaff=sm_d["sig_unaff"],
        mu_burn=sm_d["mu_burn"], sig_burn=sm_d["sig_burn"],
        mu_cool=sm_d["mu_cool"], sig_cool=sm_d["sig_cool"],
        known_reliability=sm_d["known_reliability"],
        r_unknown=sm_d["r_unknown"], conflict_penalty=sm_d["conflict_penalty"],
    )

    all_rows: list[dict[str, Any]] = []
    ev_audits: list[dict[str, Any]] = []

    # 1. Read-only forensic trace on CAL01 ck=66 (zero tuning!).
    ter_bo = load_blackout_terrain_adapter(RAW_DIR / "core_reference/terrain.csv")
    store_bo = build_blackout_packet_store(RAW_DIR / "thermal_packets.csv", RAW_DIR / "weather_packets.csv")
    init_bo = np.zeros((64, 64), dtype=bool)
    init_bo[2015 // 64, 2015 % 64] = True
    snap_cal66 = store_bo.get_available(CAL_SCENARIO, 66)
    r_cal, e_cal = _trace_p91_filter("CAL01_readonly_ck66", snap_cal66, ter_bo, init_bo, smodel, cfg)
    all_rows.extend(r_cal)
    ev_audits.append(e_cal)

    # Check exact consistency of frozen Phase 9.1 output vs reconstructed replay.
    rf_ref = run_multi_regime_filter(
        snap_cal66, ter_bo, init_bo, smodel,
        weight_temp=float(cfg["weight_temp"]), mix_floor=float(cfg["mix_floor"]),
        obs_weight=float(cfg["obs_weight"]), max_step_llr=float(cfg["max_step_llr"]),
        dt_min=float(cfg["dt_min"]),
    )
    bo_p91_eval = json.loads(Path("reports/phase_9_1/blackout_p91_eval.json").read_text(encoding="utf-8"))
    ref_dom = rf_ref.diagnostics["dominant_regime"]
    orig_dom = bo_p91_eval["regime_logs"]["CAL01_ck66"]["dominant"]

    # 2. Independent synthetic dense stream (NOT derived from BLACKOUT!) with exact true R3_moderate + 5x pseudo-replicated packets!
    rng = np.random.default_rng(7701)
    H, W = 64, 64
    burn = np.ones((H, W), dtype=bool)
    burn[12:18, 40:52] = False
    ter_s = build_generic_terrain(np.full((H, W), 400.0), np.where(burn, 0.70, 0.0), np.full((H, W), 0.14), burn)
    reg_true = DEFAULT_PHYSICAL_REGIMES[2]  # R3_moderate (5.0 m/min)
    D = 6
    states = np.zeros((31, H, W), dtype=np.uint8)
    ages = np.zeros((H, W), dtype=np.int16)
    ages[32, 32] = 1
    from fireline.observability.reconstruction import _step_ens
    ws = np.full(31, 5.5)
    wd = np.full(31, 90.0)
    enc = lambda a: np.where(~burn, 3, np.where((a >= 1) & (a <= D), 1, np.where(a > D, 2, 0))).astype(np.uint8)
    states[0] = enc(ages)
    for t in range(1, 31):
        u = np.full((H, W), -ws[t] * np.sin(np.deg2rad(wd[t])))
        v = np.full((H, W), -ws[t] * np.cos(np.deg2rad(wd[t])))
        ages = _step_ens(ages[None], reg_true.edge_probs(ter_s, u, v, dt_min=10.0), D, burn, rng)[0]
        states[t] = enc(ages)

    # Dense observation stream (~2,000+ valid packets/step via full-grid sweep + 5x semantic pseudo-replication).
    dense_srcs = (
        SyntheticSourceSpec("SRC_ALPHA", 0.85, 0.25, 0.11, 0.00, 0.04, 0.06, 0.03, 0.03, 4, 0.85, 1),
        SyntheticSourceSpec("SRC_BETA", 0.80, 0.20, 0.18, 0.04, 0.10, 0.12, 0.04, 0.04, 6, 0.68, 1),
    )
    tp_base, wp_base, _ = corrupt_trajectory("SYNTH_DENSE", states, ws, wd, config=CorruptionConfig(sources=dense_srcs, seed=7701))
    # Add 4 semantic clones with DISTINCT packet_ids (simulating correlated/re-broadcast feeds!).
    clones = []
    for k in range(4):
        c = tp_base.copy()
        c["packet_id"] = c["packet_id"].astype(str) + f"_CLONE{k}"
        c["source_id"] = f"SRC_REP{k}"
        clones.append(c)
    tp_rep = pd.concat([tp_base] + clones, ignore_index=True)
    st_clean = GenericCausalPacketStore(normalize_thermal_packets(tp_base), normalize_weather_packets(wp_base))
    st_rep = GenericCausalPacketStore(normalize_thermal_packets(tp_rep), normalize_weather_packets(wp_base))

    r_s1, e_s1 = _trace_p91_filter("SYNTH_DENSE_1x", st_clean.get_available("SYNTH_DENSE", 30), ter_s, states[0] == 1, smodel, cfg)
    r_s2, e_s2 = _trace_p91_filter("SYNTH_PSEUDOREP_5x", st_rep.get_available("SYNTH_DENSE", 30), ter_s, states[0] == 1, smodel, cfg)
    all_rows.extend(r_s1 + r_s2)
    ev_audits.extend([e_s1, e_s2])

    pd.DataFrame(all_rows).to_csv(OUT_DIR / "LIKELIHOOD_TRACE.csv", index=False)
    # Check duplicate packet_id invariance in Phase 9.1 packet store.
    tp_dup_id = pd.concat([tp_base, tp_base.iloc[:200]], ignore_index=True)
    st_dup = GenericCausalPacketStore(normalize_thermal_packets(tp_dup_id), normalize_weather_packets(wp_base))
    rf_a = run_multi_regime_filter(st_clean.get_available("SYNTH_DENSE", 24), ter_s, states[0] == 1, smodel, weight_temp=float(cfg["weight_temp"]), mix_floor=float(cfg["mix_floor"]))
    rf_b = run_multi_regime_filter(st_dup.get_available("SYNTH_DENSE", 24), ter_s, states[0] == 1, smodel, weight_temp=float(cfg["weight_temp"]), mix_floor=float(cfg["mix_floor"]))

    payload = {
        "frozen_p91_sha256": hashlib.sha256(FROZEN_P91.read_bytes()).hexdigest().upper(),
        "reproduction_check_cal01_ck66": {
            "frozen_eval_dominant": orig_dom,
            "reproduced_dominant": ref_dom,
            "exact_match": orig_dom == ref_dom,
            "reproduced_weights": rf_ref.regime_weights,
        },
        "exact_packet_id_dup_invariant_p91": bool(rf_a.regime_weights == rf_b.regime_weights and np.array_equal(rf_a.p_affected, rf_b.p_affected)),
        "semantic_pseudorep_changes_weights_p91": bool(e_s1["final_weights"] != e_s2["final_weights"]),
        "evidence_audits": ev_audits,
    }
    (OUT_DIR / "BASELINE_REPRODUCTION.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=== GATE 1: REPRODUCTION & EVIDENCE AUDIT ===")
    print(f"CAL01 ck66 reproduced: {orig_dom} == {ref_dom} (match={orig_dom == ref_dom})")
    print(f"Exact packet_id dup invariant (P9.1): {payload['exact_packet_id_dup_invariant_p91']}")
    print(f"Semantic pseudo-rep alters weights (P9.1): {payload['semantic_pseudorep_changes_weights_p91']}")
    for e in ev_audits:
        print(
            f"  {e['stream']:22s}: valid={e['n_valid_rows']:5d} uniq_cs={e['n_unique_cell_steps']:5d} "
            f"sem_dup={e['n_semantic_dup_same_src_cell_step']:4d} multi_src={e['n_multi_source_same_cell_step']:5d} "
            f"dbl_cnt={e['double_counted_packet_ids_in_run']} switches={e['regime_switches']:2d} "
            f"overpower={e['n_steps_ll_overpowers_prior']:2d} max_temp_ll={e['max_ll_span_tempered_nats']:7.2f} dom={e['dominant_final']}"
        )


if __name__ == "__main__":
    main()