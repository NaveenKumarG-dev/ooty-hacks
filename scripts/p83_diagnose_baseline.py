"""Gate 1 diagnostic: analyze Phase 8.2 action distributions, traces, and failure modes."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def main() -> None:
    pilot_dir = Path("reports/phase_8_2/pilot")
    with (pilot_dir / "matched_scenarios.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    actions_name = {0: "physics_only", 1: "greedy", 2: "rolling", 3: "nearest"}
    print("=== PHASE 8.2 ACTION DISTRIBUTIONS & MATCHED OUTCOMES ===")
    for cond in ("no_react", "with_react"):
        print(f"\nCondition: {cond}")
        for pol in ("no_intervention", "physics_only", "greedy", "rolling_milp", "nearest", "random_feasible", "rl_assisted"):
            sub = [r for r in rows if r["condition"] == cond and r["policy"] == pol]
            act_c: Counter[str] = Counter()
            for r in sub:
                if r.get("actions"):
                    for a in json.loads(r["actions"]):
                        act_c[actions_name[int(a)]] += 1
            mean_b = np.mean([float(r["burned_km2"]) for r in sub])
            mean_a = np.mean([float(r["avoided_km2"]) for r in sub])
            esc = sum(int(float(r["escape"])) for r in sub)
            viol = sum(int(float(r["violations"])) for r in sub)
            cont = sum(int(float(r["contained"])) for r in sub)
            print(
                f"  {pol:16s} burned={mean_b:.4f} avoided={mean_a:.4f} "
                f"cont={cont}/{len(sub)} esc={esc}/{len(sub)} viol={viol} actions={dict(act_c)}"
            )

    idx = {(r["condition"], r["scenario"], r["policy"]): r for r in rows}
    scenarios = ["inaccessible", "breach", "boundary", "outage", "infeasible", "pocket", "corridor"]
    print("\n=== PER-SCENARIO COMPARISON & RL ACTION SEQUENCES ===")
    for cond in ("no_react", "with_react"):
        print(f"\nCondition: {cond}")
        for sc in scenarios:
            no = idx[(cond, sc, "no_intervention")]
            ph = idx[(cond, sc, "physics_only")]
            gr = idx[(cond, sc, "greedy")]
            ro = idx[(cond, sc, "rolling_milp")]
            ne = idx[(cond, sc, "nearest")]
            rl = idx[(cond, sc, "rl_assisted")]
            rl_acts = [actions_name[a] for a in json.loads(rl["actions"])]
            same_as_rolling = all(a == "rolling" for a in rl_acts)
            print(
                f"  {sc:13s} none={float(no['burned_km2']):.2f} phys={float(ph['burned_km2']):.2f} "
                f"grd={float(gr['burned_km2']):.2f} rol={float(ro['burned_km2']):.2f} "
                f"nr={float(ne['burned_km2']):.2f} rl={float(rl['burned_km2']):.2f} | "
                f"rol_viol={ro['violations']} rl_viol={rl['violations']} "
                f"rol_unreach={ro['unreachable']} rol_aborts={ro['aborts']} "
                f"rol_comp={float(ro['completion']):.2f} rol_util={float(ro['utilisation']):.3f} "
                f"rol_refill={ro['refills']}/{ro['refill_demand']} "
                f"rol_budg={ro['budget_used']} | all_rolling={same_as_rolling} "
                f"rl_counts={dict(Counter(rl_acts))}"
            )
            if not same_as_rolling:
                print(f"    rl_seq={rl_acts}")

    print("\n=== TRACE EVENT ANALYSIS (rolling_milp, both conditions) ===")
    ev_by_sc: dict[str, Counter[str]] = defaultdict(Counter)
    abort_reasons: Counter[tuple[str, str, str]] = Counter()
    unreach_cycles: Counter[str] = Counter()
    total_events = 0
    zero_sel_cycles: Counter[str] = Counter()
    by_kind_dispatched: Counter[tuple[str, str]] = Counter()
    by_kind_completed: Counter[tuple[str, str]] = Counter()
    by_kind_aborted: Counter[tuple[str, str]] = Counter()
    by_kind_contacts: Counter[str] = Counter()
    total_travel_events: Counter[str] = Counter()
    planning_budget_exhausted: Counter[str] = Counter()
    fallback_cycles: Counter[str] = Counter()

    with (pilot_dir / "event_traces.jsonl").open(encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            total_events += 1
            if e["policy"] != "rolling_milp":
                continue
            key = f"{e['condition']}/{e['scenario']}"
            et = e["event_type"]
            ev_by_sc[key][et] += 1
            if et == "task_aborted":
                abort_reasons[(e["condition"], e["scenario"], e.get("reason") or "none")] += 1
                by_kind_aborted[(e.get("resource_kind") or "none", e.get("reason") or "none")] += 1
            if et == "task_dispatched":
                by_kind_dispatched[(e.get("resource_kind") or "none", e.get("action_type") or "none")] += 1
            if et == "task_completed":
                by_kind_completed[(e.get("resource_kind") or "none", e.get("action_type") or "none")] += 1
            if et == "fire_contact":
                by_kind_contacts[e.get("resource_kind") or "none"] += 1
            if et == "unit_moved":
                total_travel_events[e.get("resource_kind") or "none"] += 1
            if et == "planning_cycle":
                if e.get("feasible_option_count", 0) == 0:
                    unreach_cycles[key] += 1
                if e.get("selected_count", 0) == 0:
                    zero_sel_cycles[key] += 1
                if e.get("reason") == "dispatch_budget_exhausted":
                    planning_budget_exhausted[key] += 1
                if e.get("optimizer_fallback"):
                    fallback_cycles[key] += 1

    print(f"Total trace events across all 98 episodes: {total_events}")
    for key in sorted(ev_by_sc):
        c = ev_by_sc[key]
        print(
            f"  {key:25s} plan={c['planning_cycle']} disp={c['task_dispatched']} "
            f"move={c['unit_moved']} srv={c['service_started']} done={c['task_completed']} "
            f"abort={c['task_aborted']} reroute={c['route_replanned']} "
            f"contact={c['fire_contact']} out={c['unit_unavailable']} "
            f"zero_feas={unreach_cycles[key]} zero_sel={zero_sel_cycles[key]} "
            f"budg_exh={planning_budget_exhausted[key]} fb={fallback_cycles[key]}"
        )
    print("\nAbort reasons (rolling_milp):", dict(abort_reasons))
    print("Dispatched by (kind, action):", dict(sorted(by_kind_dispatched.items())))
    print("Completed by (kind, action):", dict(sorted(by_kind_completed.items())))
    print("Aborted by (kind, reason):", dict(sorted(by_kind_aborted.items())))
    print("Fire contacts by kind:", dict(by_kind_contacts))
    print("Move ticks by kind:", dict(by_kind_contacts if not total_travel_events else total_travel_events))

    # Also inspect Phase 4 runs.csv for broader baseline failure statistics (2019 + synth)
    p4_path = Path("reports/phase_4/runs.csv")
    if p4_path.exists():
        print("\n=== PHASE 4 ROLLING ANISO FAILURE ATTRIBUTION (ALL 18 CASES) ===")
        with p4_path.open(newline="", encoding="utf-8") as f:
            p4 = [r for r in csv.DictReader(f) if r["engine"] == "aniso"]
        by_case: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
        for r in p4:
            by_case[r["case"]][r["policy"]] = r
        for case_name in sorted(by_case):
            no = by_case[case_name]["none"]
            ro = by_case[case_name]["rolling"]
            gr = by_case[case_name]["greedy"]
            ph = by_case[case_name]["physics_only"]
            print(
                f"  {case_name:23s} base={float(no['burned_km2']):.2f} rol={float(ro['burned_km2']):.2f} "
                f"avoid={float(ro['avoided_km2']):.2f} ({float(ro['reduction_pct']):5.1f}%) "
                f"ph_av={float(ph['avoided_km2']):.2f} gr_av={float(gr['avoided_km2']):.2f} "
                f"viol={ro['violations']} esc={ro['escape']} unreach={ro['unreachable']} "
                f"abort={ro['aborts']} refill={ro['refills']} util={float(ro['utilisation']):.3f} "
                f"budg={ro['budget_used']} wd_used={ro['withdrawal_used']}"
            )

    # Check Phase 8.1 summary (read-only citation check; D20 is NOT used for tuning)
    summary_p82 = json.loads((pilot_dir / "results.json").read_text(encoding="utf-8"))
    print("\n=== PHASE 8.2 TRAINING METADATA ===")
    for t in summary_p82["training"]:
        print(
            f"  {t['condition']:12s} steps={t['timesteps_observed']} "
            f"wall_s={t['wall_seconds']:.2f} steps_s={t['steps_per_second']:.2f} "
            f"sha256={t['model_sha256'][:12]}..."
        )


if __name__ == "__main__":
    main()
