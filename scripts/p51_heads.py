"""Fit once with 2019 only. Never evaluate development data in the fit path."""

import time, json, hashlib
from pathlib import Path
from dataclasses import replace
import torch, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from fireline.selection.forecast import (
    ROOT,
    MODES,
    LATER,
    design,
    head,
    raw_gate,
    later_gate,
    motion,
    Predictor,
    HOURS,
)
from fireline.predictive.inputs import features, project, WX_KEYS
from fireline.react.benchmark import _load_incident_for_sim, weather_index
from fireline.react.environment import WeatherState
from scripts import train_phase3 as v1, p5_train as v2
from scripts.p5_physics import V1

OUT = Path("reports/phase_5_1")
BASE = Path("artifacts/models/phase3_v1")
CACHE = Path("artifacts/benchmarks/phase3_v1")
device = v2.device


def observed(tile, i):
    eid = tile.split("_")[0]
    if eid[-8:-4] not in ("2019", "2023") or not eid.isalnum() or tile not in (eid + "_0", eid + "_1"):
        raise ValueError(tile)
    name = f"pyrostack_{eid}_g64x64_100m.npz"
    p = V1 / "windows" / tile / name
    if not p.exists() and tile.endswith("_0"):
        p = Path("artifacts/processed/compact_conus/historical") / name
    meta = json.loads(p.with_suffix(".json").read_text())
    inc = _load_incident_for_sim(p, p.with_suffix(".json"))
    with np.load(p) as f:
        frp = np.nan_to_num(f["fire_data"][i, meta["fire_channels"].index("frp_w_m2")])
    wx = weather(inc, inc["fire_ts"][i])
    return inc, wx, frp, meta


def weather(inc, t):
    j = weather_index(inc["wx_ts"], t)
    assert inc["wx_ts"][j] <= t and t - inc["wx_ts"][j] < pd.Timedelta(hours=1)
    return WeatherState(*(inc["wx_stack"][k][j] for k in WX_KEYS))


def infer(net, x):
    return v2.predict(net.to(device).eval(), torch.from_numpy(x).to(device))


def later(train):
    yr = 2019 if train else 2023
    frame = pd.read_csv("reports/phase_3/samples.csv").query(
        "year==@yr and cohort=='wildfire_only' and h==24"
    )
    x = []
    history = []
    y = []
    valid = []
    native = []
    rows = []
    for r in frame.itertuples():
        assert r.event_id[-8:-4] == str(yr)
        inc, wx, frp, _ = observed(r.tile, 1)
        with np.load(V1 / (r.tile + ".npz")) as f:
            area, mask, truth, ok, wy, wxmat = [
                f[k] for k in ("area", "mask", "truth", "valid", "wy", "wx")
            ]
        if not area[1].any():
            continue
        ft = inc["fire_ts"]
        assert (ft[1] - ft[0]) == pd.Timedelta(hours=12)
        sc = replace(inc["scenario"], initial_fire_mask=area[1])
        hist = motion(area[1], area[0])
        native.append((slice(len(rows), len(rows) + len(area) - 2), truth[1:], ok[1:], wy, wxmat))
        for j in range(2, len(area)):
            h = 12 * (j - 1)
            assert ft[j] - ft[1] == pd.Timedelta(hours=h)
            x.append(features(sc, wx, frp, np.full((3, 64, 64), np.inf), h))
            history.append(hist)
            valid.append(mask[1] & mask[j] & ~area[1])
            y.append(area[j] & valid[-1])
            rows.append(
                dict(
                    event_id=r.event_id,
                    tile=r.tile,
                    fold=r.fold,
                    h=h,
                    issue=ft[1],
                    year=yr,
                    y=int((truth[j] & ok[1] & ok[j] & ~truth[1]).any()),
                )
            )
    d = pd.DataFrame(rows)
    x = np.stack(x)
    history = np.stack(history)
    model = Predictor(BASE)
    z = np.zeros((len(x), 64, 64), np.float32)
    for fold in d.fold.unique():
        net = model.load("direct_net")
        if train:
            assert fold in (0, 1, 2)
            net.load_state_dict(
                torch.load(CACHE / f"direct_net_fold{fold}.pt", weights_only=True, map_location="cpu")
            )
        a = d.fold.to_numpy() == fold
        z[a] = infer(net, x[a])
    return d, x, np.stack(y), np.stack(valid), native, z, None, history


def first(train):
    if train:
        d, x, y, v, truth = v1.load_train()
        d["y"] = (d.growth > 0).astype(int)
        native = []
        with np.load(CACHE / "oof.npz") as raw:
            u, z, g = raw["logistic"][:, None], raw["direct_net"], raw["guided_net"]
        for tile, b in d.groupby("tile", sort=False):
            assert np.array_equal(b.index, np.arange(len(b)) + b.index[0]) and list(b.h) == list(
                HOURS[: len(b)]
            )
            native.append((slice(b.index[0], b.index[-1] + 1), *truth[tile]))
            with np.load(V1 / (tile + ".npz")) as f:
                v[b.index] &= f["mask"][0]
    else:
        x, y, v, d, native = v2.load(True)
        model = Predictor(BASE)
        u = raw_gate(model, x)
        z, g = infer(model.load("direct_net"), x), infer(model.models["guided_net"], x)
    return d, x, y, v, native, z, g, u


def fit(a, b, w):
    m = LogisticRegression(C=0.5, max_iter=300, tol=1e-7).fit(a, b, sample_weight=w / w.mean())
    return [*map(float, m.coef_[0]), float(m.intercept_[0])]


def matrices(data, mode):
    d, x, y, v, n, z, g, u = data
    if mode not in LATER:
        return design(mode, x, z, g), u
    hist = u if mode == "history" else None
    return design(mode, x, z, history=hist), later_gate(x, z, hist)


def probabilities(data, cfg, mode):
    d, x, _, _, n, *_ = data
    z, u = matrices(data, mode)
    return tuple(
        np.concatenate(a) for a in zip(*(head(z[sl], u[sl], x[sl.start, 0] > 0, cfg) for sl, *_ in n))
    )


def select(data, mode, log):
    d, x, y, v, n, *_ = data
    assert set(d.year) == {2019}
    z, u = matrices(data, mode)
    cfg = dict(conditional=mode == "joint", event=[], pixels=[], cuts=[])
    for h in sorted(d.h.unique()):
        idx = d.h.to_numpy() == h
        w = 1 / d[idx].groupby("event_id").tile.transform("size").to_numpy()
        cfg["event"].append(fit(u[idx], d.y.to_numpy()[idx], w))
        if cfg["conditional"]:
            idx &= d.y.to_numpy() == 1
        w = 1 / d[idx].groupby("event_id").tile.transform("size").to_numpy()
        valid = v[idx]
        weights = w / np.maximum(1, valid.sum((1, 2)))
        ix = np.nonzero(valid)
        ix = tuple(i[::7] for i in ix)
        cfg["pixels"].append(fit(z[idx][ix], y[idx][ix], weights[ix[0]]))
    p, g = probabilities(data, cfg, mode)
    init = x[:, 0] > 0
    prior = init.copy()
    for j, h in enumerate(sorted(d.h.unique())):
        trials = []
        for t in (0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32, 0.4):
            for gate in ((0, 0.45, 0.55, 0.65, 0.75, 0.85) if mode == "adaptive" else (0,)):
                values = []
                for sl, b, m, wy, wx in n:
                    i = sl.start + j
                    if i >= sl.stop:
                        continue
                    pred = prior[i] | ((p[i] >= t) & (g[i] >= gate))
                    a = (project(pred, wy, wx) >= 0.5) | b[0]
                    ok = m[0] & m[j + 1]
                    free = ok & ~b[0]
                    obs = b[j + 1]
                    yes = (free & obs).any()

                    def iou(v):
                        return (v & a & obs).sum() / max(1, (v & (a | obs)).sum())

                    values.append(
                        (
                            d.event_id.iat[i],
                            iou(ok),
                            iou(free) if yes else np.nan,
                            np.nan if yes else float((a & free).any()),
                        )
                    )
                iou0, giou, fpr = pd.DataFrame(values).groupby(0).mean().mean()
                score = 0.65 * giou + 0.35 * iou0 - 0.08 * fpr
                row = dict(
                    mode=mode, h=h, threshold=t, gate=gate, iou=iou0, growth=giou, false_growth=fpr, J=score
                )
                trials.append(row)
                log.append(row)
        best = max(trials, key=lambda r: r["J"])
        t, gate = best["threshold"], best["gate"]
        cfg["cuts"].append([t, gate])
        for sl, *_ in n:
            i = sl.start + j
            if i < sl.stop:
                prior[i : sl.stop] |= (p[i] >= t) & (g[i] >= gate)
    print(mode, cfg["cuts"], flush=True)
    return cfg


if __name__ == "__main__":
    start = time.perf_counter()
    ROOT.mkdir(exist_ok=True, parents=True)
    log = []
    heads = {}
    for loader, modes in [(first, MODES), (later, LATER)]:
        data = loader(True)
        print(len(data[0]), data[0].event_id.nunique())
        for mode in modes:
            heads[mode] = select(data, mode, log)
        del data
    pd.DataFrame(log).to_csv(OUT / "head_trials.csv", index=False)
    (ROOT / "heads.json").write_text(json.dumps(heads, indent=2))
    print(
        hashlib.sha256((ROOT / "heads.json").read_bytes()).hexdigest(),
        device,
        torch.cuda.max_memory_allocated(),
        time.perf_counter() - start,
    )
