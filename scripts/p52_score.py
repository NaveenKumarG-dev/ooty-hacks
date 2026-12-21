"""Frozen REACT comparison. No tuning and no fitting here."""

import json, hashlib, time
import torch, numpy as np, pandas as pd
from scripts.p52_data import load, OUT, ROOT, separation
from scripts.p51_score import score, METRICS
from fireline.research.spread import Spread, NAMES, decode, logits
from scripts.p51_stats import interval


def paired(frame, keys, refs):
    assert not frame.duplicated(["event_id", "tile", "model", "h"]).any()
    pivot = frame.set_index(["event_id", "tile", "h", "model"])[keys].unstack("model")
    rows = []
    for ref in refs:
        base = pivot.xs(ref, axis=1, level=1)
        for model in sorted(set(frame.model) - {ref}):
            diff = pivot.xs(model, axis=1, level=1) - base
            inc = diff.groupby(level=0).mean()
            for k in keys:
                valid = inc[k].dropna()
                v, lo, hi = interval(valid)
                rows.append(dict(model=model, ref=ref, metric=k, n=len(valid), delta=v, lo=lo, hi=hi))
    return pd.DataFrame(rows)


def means(frame, keys):
    g = frame.groupby(["model", "event_id"])[keys].mean().groupby("model")
    return g.mean().join(g.count().add_prefix("n_")).reset_index()


def evaluate():
    start = time.perf_counter()
    spec = json.loads((OUT / "training.json").read_text())
    for k, val in spec["freeze"].items():
        assert hashlib.sha256((ROOT / k).read_bytes()).hexdigest() == val
    torch.set_num_threads(2)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    data = load(False)
    panel = separation()
    panel.to_csv(OUT / "geography.csv", index=False)
    rows = []
    bins = []
    examples = {}
    sel = spec["selected"]
    selected = sel["name"] + "_" + sel["rule"]
    print("frozen", selected, panel.event_id.nunique())
    complete = np.isfinite(data.x[:, 23, 0, 0])
    print("context fallback", data.df.tile[~complete].unique().tolist())
    for name in NAMES:
        model = Spread(name=name)
        model.net.to(device)
        usable = complete if name == "context" else np.ones(len(complete), bool)
        z = np.zeros_like(data.y, dtype=np.float32)
        z[usable] = (
            torch.cat(
                [
                    logits(model.net, t)
                    for t in torch.from_numpy(data.x[usable, : model.net.channels]).to(device).split(16)
                ]
            )
            .cpu()
            .numpy()
        )
        if name == "native":
            fallback = z.copy()
        elif name == "context":
            z[~usable] = fallback[~usable]
        for rule in ("fixed", "open", "rank"):
            mode = name + "_" + rule
            seq = [
                decode(
                    data.x[sl], z[sl], model.cfg if usable[sl.start] else spec["models"]["native"], rule
                )[0]
                for sl, *_ in data.native
            ]
            p = np.concatenate([r.new_burn_probability for r in seq])
            mask = np.concatenate([r.new_burn_mask for r in seq])
            s, b = score(mode, data, p, mask, examples)
            rows.extend(s)
            bins.extend(b)
    candidate = pd.DataFrame(rows)
    candidate.to_csv(OUT / "progression.csv", index=False)
    pd.DataFrame(bins).groupby(["model", "h", "bin"])[["n", "obs", "prob"]].sum().to_csv(
        OUT / "reliability.csv"
    )
    with np.load("reports/phase_5_1/react_case.npz") as prior:
        assert np.array_equal(prior["truth"], examples["truth"])
        for key in ("v1", "v2", "adaptive"):
            examples[key] = prior[key]
    np.savez_compressed(OUT / "example.npz", **examples)
    old = pd.read_csv("reports/phase_5_1/initial.csv")
    a = pd.concat([old, candidate], ignore_index=True).merge(
        panel, on=["event_id", "tile"], validate="many_to_one"
    )
    assert a.groupby("model").size().eq(634).all()
    stats = []
    pairs = []
    for tag, d in [("all", a), ("buffer", a[a.nearest_m >= 10000]), ("free", a[a.pixels > 0])]:
        for h, f in [(0, d), *d.groupby("h")]:
            stats.append(means(f, METRICS).assign(panel=tag, h=h))
            pairs.append(paired(f, METRICS, ["v1", selected]).assign(panel=tag, h=h))
    pd.concat(stats).to_csv(OUT / "scores.csv", index=False)
    pd.concat(pairs).to_csv(OUT / "paired.csv", index=False)
    regional = a.groupby(["region", "model", "event_id"])[METRICS].mean().groupby(["region", "model"])
    regional.mean().join(regional.size().rename("n")).to_csv(OUT / "regions.csv")
    pivot = a.groupby(["event_id", "model"]).growth.mean().unstack()[[selected, "v1"]].dropna()
    pivot["delta"] = pivot[selected] - pivot.v1
    pivot.sort_values("delta").to_csv(OUT / "failures.csv")
    print(stats[0][["model", *METRICS]].round(4).to_string(index=False))
    print(time.perf_counter() - start, torch.cuda.max_memory_allocated())


if __name__ == "__main__":
    evaluate()
