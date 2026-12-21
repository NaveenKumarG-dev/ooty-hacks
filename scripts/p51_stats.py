"""Incident-level summaries and matched support bootstrap, without imputation."""

from pathlib import Path
import pandas as pd, numpy as np

OUT = Path("reports/phase_5_1")
METRICS = "iou growth false_growth recall hit mae direction pixel_ap brier ece".split()
CONTROL = "contained observed_min avoided burned_km2 asset_km2 line_m water_l retardant_l travel_km violations escape planner_s".split()


def interval(x):
    if not len(x):
        return (np.nan,) * 3
    x = x.to_numpy(float)
    ci = np.quantile(np.random.default_rng(2026).choice(x, (5000, len(x))).mean(1), [0.025, 0.975])
    return x.mean(), *ci


def compare(d, control=False):
    names = CONTROL if control else METRICS
    parts = [("dispatch", d)] if control else []
    means = []
    pairs = []
    if not control:
        parts = [(k, pd.read_csv(OUT / f"{k}.csv")) for k in ("initial", "later", "weather")]
    for tag, frame in parts:
        assert not frame.duplicated(["event_id", "tile", "h", "model"]).any()
        slices = list(frame.groupby("h"))
        if not control and tag != "weather":
            slices.insert(0, (0, frame))
        for h, a in slices:
            table = a.groupby(["model", "event_id"])[names].mean()
            for model, g in table.groupby(level=0):
                means.append(
                    dict(
                        study=tag,
                        h=h,
                        model=model,
                        n=len(g),
                        **g.mean().to_dict(),
                        **{"n_" + k: v for k, v in g.count().items()},
                    )
                )
            for ref in (
                ["both", "rolling"]
                if control
                else {"initial": ["v1", "v2"], "later": ["single"], "weather": ["persistence"]}[tag]
            ):
                pivot = a.set_index(["event_id", "tile", "h", "model"])[names].unstack("model")
                base = pivot.xs(ref, axis=1, level=1)
                for name in sorted(set(a.model) - {ref}):
                    delta = pivot.xs(name, axis=1, level=1) - base
                    agg = delta.groupby(level=0).mean()
                    for k in names:
                        values = agg[k].dropna()
                        m, lo, hi = interval(values)
                        pairs.append(
                            dict(
                                study=tag,
                                h=h,
                                model=name,
                                ref=ref,
                                metric=k,
                                n=len(values),
                                delta=m,
                                lo=lo,
                                hi=hi,
                            )
                        )
    prefix = "control" if control else "forecast"
    pd.DataFrame(means).to_csv(OUT / f"{prefix}_scores.csv", index=False)
    pd.DataFrame(pairs).to_csv(OUT / f"{prefix}_pairs.csv", index=False)


if __name__ == "__main__":
    d = pd.read_csv(OUT / "dispatch.csv")
    assert d.loc[d.contained == 0, "contain_min"].isna().all()
    assert (d.query("source=='held'").groupby(["h", "arm"]).size() == 31).all()
    d.groupby(["source", "h", "arm"])[
        CONTROL
        + [
            "active",
            "pending",
            "spent",
            "open_front",
            "applied",
            "first",
            "linked_cells",
            "refills",
            "unreachable",
            "intercepted",
            "budget_used",
            "exhausted",
        ]
    ].mean().to_csv(OUT / "dispatch_summary.csv")
    compare(
        d.query("source=='held'").rename(columns={"case": "event_id", "arm": "model"}).assign(tile=0), True
    )
    compare(None)
    df = pd.read_csv(OUT / "initial.csv")
    df = df[df.positive > 0]
    df.assign(
        zero=df.growth == 0,
        ranked=(df.pixel_ap >= 0.5) & (df.growth == 0),
        silent=(df.proposed == 0) & (df.pixel_ap >= 0.5),
    ).groupby(["model", "h"])[["zero", "ranked", "silent"]].sum().to_csv(OUT / "failures.csv")
