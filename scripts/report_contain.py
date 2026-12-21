"""Scenario-paired descriptive estimates and replay-checked maps."""

from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import ListedColormap
from fireline.contain.scenarios import POLICIES, HIST, SYNTH, ROOT, build, Predictor

OUT = Path("reports/phase_4")


def summarize(df):
    assert len(df) == 288 and not df.duplicated(["engine", "case", "policy"]).any()
    assert set(df.case) == set(SYNTH + HIST) and (df.steps == 72).all()
    assert df.groupby(["engine", "case"]).policy.nunique().eq(len(POLICIES)).all()
    assert (df.budget_used <= 220).all() and (df.new_km2 >= 0).all()
    assert not ((df.escape == 1) & (df.contained == 1)).any()
    assert np.allclose(
        df.burned_km2 + df.avoided_km2, df.groupby(["case", "engine"]).burned_km2.transform("first")
    )
    summary = df.groupby(["engine", "policy"]).mean(numeric_only=True).reset_index()
    pooled = df.groupby("policy").mean(numeric_only=True).reset_index().assign(engine="both")
    pd.concat([summary, pooled]).to_csv(OUT / "summary.csv", index=False)
    wide = df.pivot(index=["case", "engine"], columns="policy", values="avoided_km2")
    wide.to_csv(OUT / "distribution.csv")
    cols = ["avoided_km2", "asset_km2", "contained", "violations", "travel_km", "water_l", "planner_s"]
    rows = []
    for engine, group in [("both", df), *df.groupby("engine")]:
        for metric in cols:
            values = group.groupby(["case", "policy"])[metric].mean().unstack()
            indices = np.random.default_rng(2026).integers(len(values), size=(5000, len(values)))
            for policy in POLICIES[1:]:
                for ref in ("none", "static", "greedy", "physics_only", "nearest", "milp"):
                    if policy == ref:
                        continue
                    d = (values[policy] - values[ref]).to_numpy()
                    lo, hi = np.quantile(d[indices].mean(1), [0.025, 0.975])
                    rows.append(
                        dict(
                            engine=engine,
                            policy=policy,
                            reference=ref,
                            metric=metric,
                            n=len(d),
                            delta=d.mean(),
                            lo=lo,
                            hi=hi,
                            greater=int((d > 1e-8).sum()),
                            less=int((d < -1e-8).sum()),
                        )
                    )
    pairs = pd.DataFrame(rows)
    pairs.to_csv(OUT / "paired.csv", index=False)
    df.assign(source=np.where(df.case.isin(HIST), "2019", "synthetic")).groupby(
        ["source", "policy"]
    ).mean(numeric_only=True).to_csv(OUT / "cohorts.csv")
    return pairs


def figures(df, pairs):
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 9})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    for ax, ref in zip(axes, ["none", "greedy"]):
        sel = pairs.query("engine=='both' and reference==@ref and metric=='avoided_km2'").sort_values(
            "delta"
        )
        ax.axvline(0, color="#929597", ls="--")
        for i, r in enumerate(sel.itertuples()):
            ax.plot([r.lo, r.hi], [i, i], color="#185975", lw=2)
            ax.scatter(r.delta, i, color="#c25022", s=35, zorder=5)
        ax.set(
            yticks=list(range(len(sel))),
            yticklabels=sel.policy.tolist(),
            xlabel="Mean additional area avoided (km²)",
            title="Compared with " + ref,
        )
    fig.suptitle(
        "Simulated effects over 12 hours   /   18 paired scenarios, both engines, 95% bootstrap intervals"
    )
    fig.savefig(OUT / "effects.png", dpi=150)
    plt.close(fig)
    import torch

    torch.set_num_threads(2)
    predictor = Predictor(ROOT)
    fig, axes = plt.subplots(3, 4, figsize=(10, 7.4), layout="constrained")
    for band, name in zip(axes, ["veer", "breach", "boundary"]):
        case = build(name, predictor)
        for ax, policy in zip(band, ["none", "static", "greedy", "rolling"]):
            sim = case.start("aniso", policy)
            for i in range(72):
                sim.step(case.weather[int(i >= 36)])
            m = sim.metrics()
            expected = df.query("case==@name and policy==@policy and engine=='aniso'").iloc[0]
            for k in ("burned_km2", "line_m", "travel_km", "violations", "water_l", "retardant_l"):
                assert np.isclose(m[k], expected[k]), (name, policy, k)
            a = sim.env
            cells = np.where(a.burned_or_burning_mask, 1, 0)
            cells[a.interventions.firebreak_mask] = 2
            cells[a.scenario.initial_fire_mask] = 3
            ax.imshow(
                cells,
                cmap=ListedColormap(["#f2eee6", "#d75e31", "#16756d", "#13283c"]),
                vmin=0,
                vmax=3,
                interpolation="nearest",
            )
            left = 39 if name == "boundary" else 21
            ax.set(
                xlim=(left - 0.5, left + 24.5),
                ylim=(43.5, 18.5),
                xticks=[],
                yticks=[],
                xlabel=f"{m['burned_km2']:.2f} km²   ·   {m['violations']} contact(s)",
            )
            if ax == band[0]:
                ax.set_ylabel(name)
            if name == "veer":
                ax.set_title(policy)
    fig.suptitle(
        "Anisotropic CA at 720 min   /   navy seed, orange new burn, green completed line\n25 × 25 cell crops with whole-domain totals"
    )
    fig.savefig(OUT / "footprints.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    df = pd.read_csv(OUT / "runs.csv")
    pairs = summarize(df)
    figures(df, pairs)
