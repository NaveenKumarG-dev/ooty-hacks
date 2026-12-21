"""Matched native-grid scoring and paired incident bootstrap for Phase 3A."""

import json, time, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    precision_recall_curve,
    roc_auc_score,
    precision_score,
    recall_score,
    brier_score_loss,
)
import torch
from fireline.predictive.forecast import Predictor, history_safe
from fireline.predictive.inputs import project, DIRECT
from fireline.evaluation.metrics import binary_classification_metrics, spread_direction_error_deg

OUT = Path("reports/phase_3")
DATA = Path("artifacts/processed/phase3_v1")
CACHE = Path("artifacts/benchmarks/phase3_v1")
STORE = Path("artifacts/models/phase3_v1")
EVENT = ["logistic", "lightgbm", "xgboost"]
SPATIAL = ["direct_tree", "guided_tree", "direct_net", "guided_net"]


def evaluate():
    for filename, digest in json.loads((OUT / "react_freeze.json").read_text()).items():
        if hashlib.sha256((STORE / filename).read_bytes()).hexdigest() != digest:
            raise ValueError("Checkpoint changed")
    CACHE.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(2)
    engine = Predictor(STORE, True)
    params = engine.config["parameters"]
    df = pd.read_csv(OUT / "samples.csv")
    rows = []
    classification = []
    t0 = time.perf_counter()
    for j, (tile, g) in enumerate(df[df.split == "val"].groupby("tile")):
        if not (g.year == 2023).all() or tile.split("_")[0][-8:-4] != "2023":
            raise ValueError("Invalid validation year")
        with np.load(DATA / (tile + ".npz")) as data:
            x = data["x"]
            truth, valid, wy, wx = (data[k] for k in ("truth", "valid", "wy", "wx"))
            t = time.perf_counter()
            probs = engine.probabilities(x)
            inference_ms = 1000 * (time.perf_counter() - t)
            init = x[0, 0].astype(bool)
            pred = {"persistence": np.broadcast_to(init, (len(g), 64, 64))}
            for i, name in enumerate(("iso", "aniso", "roth")):
                pred[name] = x[:, len(DIRECT) + i] > 0
                if i:
                    pred["replay_" + name] = data["replay"][i] <= g.h.to_numpy()[:, None, None] * 60
            for name in SPATIAL:
                pred[name] = history_safe(
                    init, probs[name], params[name]["threshold"], np.ones(len(g), bool)
                )[1]
            pred["gated"] = engine.result(x, probs).cumulative_mask
            gate = probs[engine.event] >= params[engine.event]["threshold"]
            pred["gated_ca"] = history_safe(init, pred["aniso"], 0.5, gate)[1]
            # Native scoring uses the original raster footprint. Only fully covered cells are scored.
            native = {k: (project(v, wy, wx) >= 0.5) | truth[0] for k, v in pred.items()}
            for m in native.values():
                if (m[:-1] & ~m[1:]).any():
                    raise ValueError("Lost cumulative area")
            np.savez_compressed(
                CACHE / (tile + ".npz"), **native, **{"p_" + k: v for k, v in probs.items()}
            )
        for i, row in enumerate(g.itertuples()):
            meta = dict(event_id=row.event_id, tile=tile, cohort=row.cohort, region=row.region, h=row.h)
            target = truth[i + 1]
            vm = valid[0] & valid[i + 1]
            free = vm & ~truth[0]
            new = target & free
            if int(new.sum()) != row.growth:
                raise ValueError("Label mismatch")
            classification.append(
                dict(
                    **meta,
                    label=int(new.any()),
                    ms=inference_ms / len(g),
                    **{k: probs[k][i] for k in EVENT},
                )
            )
            for name, m in native.items():
                a = m[i]
                f = binary_classification_metrics(a, target, vm)
                v = binary_classification_metrics(a, target, free)
                err = float(((a & vm).sum() - (target & vm).sum()) * 0.09)
                pixprob = (
                    project(probs[engine.spatial if name == "gated" else name][i], wy, wx)[free]
                    if name in SPATIAL + ["gated"]
                    else a[free].astype(float)
                )
                actual = new[free].astype(int)
                rows.append(
                    dict(
                        **meta,
                        model=name,
                        iou=f["iou"],
                        dice=f["dice"],
                        precision=f["precision"],
                        recall=f["recall"],
                        growth=v["iou"] if new.any() else np.nan,
                        growth_f1=v["dice"] if new.any() else np.nan,
                        false_growth=float((a & free).any()) if not new.any() else np.nan,
                        mae=abs(err),
                        bias=err,
                        direction=spread_direction_error_deg(
                            truth[0] & vm, a & vm, target & vm, min_shift_cells=1 / 6
                        ),
                        pixel_ap=average_precision_score(actual, pixprob) if new.any() else np.nan,
                        brier=np.mean((actual - pixprob) ** 2) if len(actual) else np.nan,
                    )
                )
        if j % 50 == 0:
            print(j, round(time.perf_counter() - t0, 2), flush=True)
    pd.DataFrame(rows).to_csv(OUT / "progression.csv", index=False)
    pd.DataFrame(classification).to_csv(OUT / "growth.csv", index=False)
    print("evaluation seconds", time.perf_counter() - t0)


def event_metrics(d, model, th):
    w = 1 / d.groupby("event_id").h.transform("size").to_numpy()
    y = d.label.to_numpy()
    p = d[model].to_numpy()
    pred = p >= th
    bins = np.minimum((10 * p).astype(int), 9)
    ece = sum(abs(np.sum(w[bins == k] * (y - p)[bins == k])) for k in range(10)) / w.sum()
    return dict(
        n=d.event_id.nunique(),
        prevalence=np.average(y, weights=w),
        ap=average_precision_score(y, p, sample_weight=w),
        auc=roc_auc_score(y, p, sample_weight=w),
        brier=brier_score_loss(y, p, sample_weight=w),
        ece=ece,
        precision=precision_score(y, pred, sample_weight=w, zero_division=0),
        recall=recall_score(y, pred, sample_weight=w, zero_division=0),
        false_growth=np.average(pred[y == 0], weights=w[y == 0]),
    )


def aggregate():
    event = pd.read_csv(OUT / "growth.csv")
    pars = json.loads((STORE / "config.json").read_text())["parameters"]
    table = []
    for cohort, sub in event.groupby("cohort"):
        for h in [0, 12, 24, 36, 48]:
            d = sub[sub.h == h] if h else sub
            for model in EVENT:
                table.append(
                    dict(
                        cohort=cohort, h=h, model=model, **event_metrics(d, model, pars[model]["threshold"])
                    )
                )
    tab = pd.DataFrame(table)
    tab.to_csv(OUT / "growth_scores.csv", index=False)
    print(tab[tab.h == 0].round(3).to_string(index=False))
    df = pd.read_csv(OUT / "progression.csv")
    keys = list(df.columns)[6:]
    for col in ([], ["h"], ["region"]):
        group = ["cohort", "model"] + col
        incident = df.groupby(group + ["event_id"])[keys].mean().reset_index()
        agg = incident.groupby(group)
        report = agg[keys].mean()
        for k in ["iou", "growth", "false_growth", "direction"]:
            report["n_" + k] = agg[k].count()
        report.to_csv(OUT / ("scores" + ("_" + col[0] if col else "") + ".csv"))
        if not col:
            incident.to_csv(OUT / "incidents.csv", index=False)
            print(report.loc["wildfire_only"].round(3).to_string())
    pairs = []
    for cohort, d in df.groupby("cohort"):
        for a, b in [
            ("gated", "aniso"),
            ("gated", "guided_net"),
            ("gated", "gated_ca"),
            ("gated", "persistence"),
            ("guided_net", "aniso"),
            ("guided_net", "direct_net"),
            ("guided_tree", "direct_tree"),
            ("aniso", "replay_aniso"),
            ("roth", "replay_roth"),
            ("direct_tree", "aniso"),
            ("guided_net", "roth"),
            ("gated_ca", "aniso"),
        ]:
            for k in keys:
                panel = (
                    d[d.model.isin([a, b])]
                    .pivot(index=["event_id", "tile", "h"], columns="model", values=k)
                    .dropna()
                )
                if not len(panel):
                    continue
                common = panel.groupby("event_id").mean()
                diff = (common[a] - common[b]).to_numpy()
                boot = np.random.default_rng(2026).choice(diff, size=(5000, len(diff))).mean(1)
                lo, hi = np.quantile(boot, [0.025, 0.975])
                pairs.append(
                    dict(
                        cohort=cohort,
                        model=a,
                        control=b,
                        metric=k,
                        n=len(diff),
                        first=common[a].mean(),
                        second=common[b].mean(),
                        delta=diff.mean(),
                        lo=lo,
                        hi=hi,
                    )
                )
    pd.DataFrame(pairs).to_csv(OUT / "pairs.csv", index=False)


if __name__ == "__main__":
    evaluate()
    aggregate()
