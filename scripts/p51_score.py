"""Score frozen heads once on the designated development cohorts."""

import json, time, hashlib
import pandas as pd, numpy as np, torch
from scipy.special import expit
from sklearn.metrics import average_precision_score
from fireline.predictive.inputs import project, summaries
from fireline.evaluation.metrics import spread_direction_error_deg
from fireline.selection.forecast import decide, MODES, LATER, ROOT
from fireline.refinement.spatial import Refined
from scripts.p51_heads import later, first, probabilities, infer, OUT, BASE, v2

METRICS = "iou growth false_growth recall hit mae direction pixel_ap brier ece".split()


def score(mode, data, p, masks, examples=None):
    d, x, _, _, native, *_ = data
    rows = []
    bins = []
    for sl, b, m, wy, wx in native:
        assert not (np.diff(p[sl], axis=0) < -1e-8).any()
        masks0 = masks[sl] | (x[sl, 0] > 0)
        assert not (masks0[:-1] & ~masks0[1:]).any()
        preds = (project(masks0, wy, wx) >= 0.5) | b[0]
        prob = project(p[sl], wy, wx)
        for j, a in enumerate(preds):
            i = sl.start + j
            t = b[j + 1]
            ok = m[0] & m[j + 1]
            free = ok & ~b[0]
            target = t[free]
            q = prob[j][free]
            yes = target.any()
            pred = (a & free).any()
            meta = dict(model=mode, event_id=d.event_id.iat[i], tile=d.tile.iat[i], h=int(d.h.iat[i]))

            def iou(v):
                return (v & t & a).sum() / max(1, (v & (a | t)).sum())

            ece = 0
            for k in range(10):
                sel = np.minimum(9, (q * 10).astype(int)) == k
                if sel.any():
                    bins.append(dict(**meta, bin=k, n=sel.sum(), obs=target[sel].sum(), prob=q[sel].sum()))
                    ece += abs(q[sel].sum() - target[sel].sum()) / len(q)
            rows.append(
                dict(
                    **meta,
                    iou=iou(ok),
                    growth=iou(free) if yes else np.nan,
                    false_growth=float(pred) if not yes else np.nan,
                    recall=float(pred) if yes else np.nan,
                    hit=float((a & free & t).any()) if yes else np.nan,
                    mae=0.09 * abs(int((a & ok).sum()) - int((t & ok).sum())),
                    direction=spread_direction_error_deg(b[0] & ok, a & ok, t & ok, min_shift_cells=1 / 6),
                    pixel_ap=average_precision_score(target, q) if yes else np.nan,
                    brier=((target - q) ** 2).mean() if len(q) else np.nan,
                    ece=ece if len(q) else np.nan,
                    pixels=len(q),
                    positive=target.sum(),
                    proposed=(a & free).sum(),
                    peak=q.max(initial=0),
                )
            )
            if examples is not None and d.event_id.iat[i] == "NJ3999007442620230411" and yes:
                examples.update(seed=b[0], truth=t, lead=d.h.iat[i], **{mode: a, mode + "_p": prob[j]})
    return rows, bins


def pool(a, n):
    return np.concatenate([np.maximum.accumulate(a[sl], axis=0) for sl, *_ in n])


def study(loader, heads):
    data = loader(False)
    d, x, y, v, n, z, g, u = data
    rows = []
    bins = []
    examples = {} if loader == first else None

    def add(mode, p, mask):
        r, b = score(mode, data, p, mask, examples)
        rows.extend(r)
        bins.extend(b)

    if loader == first:
        cfg = json.loads((BASE / "config.json").read_text())["parameters"]

        from fireline.predictive.forecast import Predictor

        torch.set_num_threads(2)
        base = Predictor(BASE)
        base.models["direct_net"] = base.load("direct_net")
        outputs = [base.probabilities(x[sl]) for sl, *_ in n]
        event = np.concatenate([r["logistic"] for r in outputs]) >= cfg["logistic"]["threshold"]
        for name in ("guided_net", "direct_net"):
            p = np.concatenate([r[name] for r in outputs])
            mask = p >= cfg[name]["threshold"]
            add(name, p, mask)
            if name == "guided_net":
                add("v1", p, mask & event[:, None, None])
        model = Refined()
        raw = infer(model.net, x)
        frame = pd.DataFrame([summaries(a) for a in x])
        for mode, power in [("v2", 1.5), ("v2_linear", 1.0), ("v2_open", 0.0)]:
            p, _ = v2.probabilities(x, raw, frame, n, dict(model.cfg, power=power))
            add(mode, p, p >= model.cfg["threshold"])
    for mode in (MODES if loader == first else LATER):
        p, gate = probabilities(data, heads[mode], mode)
        add(mode, p, np.concatenate([decide(p[sl], gate[sl], heads[mode]) for sl, *_ in n]))
    if examples:
        np.savez_compressed(OUT / "react_case.npz", **examples)
    return pd.DataFrame(rows), pd.DataFrame(bins)


if __name__ == "__main__":
    start = time.perf_counter()
    raw = (ROOT / "heads.json").read_bytes()
    print(hashlib.sha256(raw).hexdigest(), flush=True)
    for loader, tag in [(first, "initial"), (later, "later")]:
        rows, bins = study(loader, json.loads(raw))
        rows.to_csv(OUT / f"{tag}.csv", index=False)
        bins.groupby(["model", "h", "bin"])[["n", "obs", "prob"]].sum().to_csv(
            OUT / f"{tag}_reliability.csv"
        )
        scores = rows.groupby(["model", "event_id"])[METRICS].mean().groupby("model").mean()
        print(scores.round(5).to_string(), flush=True)
        if loader == first:
            prev = pd.read_csv("reports/phase_3/incidents.csv").query(
                "cohort=='wildfire_only' and model=='gated'"
            )
            for k in ["iou", "growth", "false_growth", "pixel_ap", "brier", "mae"]:
                np.testing.assert_allclose(scores.loc["v1", k], prev[k].mean(), atol=0.0001)
    print(time.perf_counter() - start, torch.cuda.max_memory_allocated())
