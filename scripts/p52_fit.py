"""2019 spatially grouped out-of-fold fitting. No 2023 labels or tiles."""

import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import json, time, hashlib
import numpy as np, pandas as pd, torch
import torch.nn.functional as F
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from fireline.research.spread import ROOT, NAMES, network, descriptors, transform, inverse, logits, rank_cut
from scripts.p52_data import OUT, CACHE, load, pack

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
SEED = 52026
EPOCHS = 12


def projected(z, seed, wy, wx):
    return wy @ (z.sigmoid() * (1 - seed)) @ wx.transpose(1, 2)


def fit(name, tensors, tr, va):
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    x, y, v, wy, wx, b, m, wt = tensors
    model = network(name).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=0.002, weight_decay=0.001)
    scaler = torch.amp.GradScaler("cuda", enabled=DEVICE == "cuda")
    losses = []
    for epoch in range(EPOCHS):
        model.train()
        order = rng.permutation(tr)
        ll = []
        for start in range(0, len(tr), 16):
            j = order[start : start + 16]
            k = int(rng.integers(4))
            mirror = bool(rng.integers(2))
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type=DEVICE, dtype=torch.float16, enabled=DEVICE == "cuda"):
                z = inverse(model(transform(x[j], k, mirror)), k, mirror)
            if name == "augment":
                pixel = F.binary_cross_entropy_with_logits(z, y[j], reduction="none")
                mask = v[j]
            else:
                p = projected(z, x[j, 0], wy[j], wx[j]).clamp(1e-6, 1 - 1e-6)
                pixel = F.binary_cross_entropy(p, b[j], reduction="none")
                mask = m[j]
            loss = (((pixel * mask).sum((1, 2)) / mask.sum((1, 2)).clamp_min(1)) * wt[j]).mean()
            if not torch.isfinite(loss):
                raise ValueError("Training failure")
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            ll.append(loss.item())
        losses.append(float(np.mean(ll)))
    model.eval()
    if va is None:
        torch.save(model.cpu().state_dict(), ROOT / (name + ".pt"))
        return None, losses
    return torch.cat([logits(model, a) for a in x[va].split(16)]).cpu().numpy(), losses


def cum(v, n):
    return np.concatenate([np.maximum.accumulate(v[sl], axis=0) for sl, *_ in n])


def calibrate(z, seed, pack_, w):
    # Project before scoring the log likelihood. Calibrate prior to temporal pooling.
    wy, wx, b, m = [torch.as_tensor(a, dtype=torch.float64) for a in pack_]
    z = torch.tensor(z, dtype=torch.float64)
    wt = torch.as_tensor(w)
    seed = torch.as_tensor(seed)

    def obj(a):
        param = torch.tensor(a, requires_grad=True)
        p = projected(param[0] * z + param[1], seed, wy, wx).clamp(1e-8, 1 - 1e-8)
        val = F.binary_cross_entropy(p, b, reduction="none") * m
        loss = (wt * val.sum((1, 2)) / m.sum((1, 2)).clamp_min(1)).mean()
        loss.backward()
        return loss.item(), param.grad.numpy()

    result = minimize(obj, [1.0, 0.0], bounds=[(0.01, 5), (-6, 6)], method="L-BFGS-B", jac=True)
    if not result.success:
        raise ValueError(result.message)
    return result.x.tolist()


def weights(d):
    w = 1 / d.groupby("event_id").tile.transform("size").to_numpy()
    return w / w.mean()


def select(d, z, name, arrays, trials, recall_floor):
    frame, x, y, v, n = d
    label = frame.growth.to_numpy() > 0
    seed = x[:, 0]
    w = weights(frame)
    a, b = calibrate(z, seed, arrays, w)
    p = cum(expit(a * z.astype(float) + b), n) * (1 - seed)
    feats = descriptors(x, z, name == "context")
    sc = StandardScaler().fit(feats, sample_weight=w)
    lr = LogisticRegression(C=0.1, max_iter=500).fit(sc.transform(feats), label, sample_weight=w)
    beta = lr.coef_[0] / sc.scale_
    bias = lr.intercept_[0] - beta @ sc.mean_
    g = cum(expit(feats @ beta + bias), n)
    wy, wx, target, free = arrays
    init = np.zeros_like(target)
    ok = np.zeros_like(free)
    for sl, t, m, *_ in n:
        h, l = t.shape[1:]
        init[sl, :h, :l] = t[0]
        ok[sl, :h, :l] = m[1:] & m[0]

    def project(v):
        return wy @ v.astype(float) @ wx.transpose(0, 2, 1)

    def area(q):
        return q.sum((1, 2))

    def macro(values, idx):
        return np.average(values[idx], weights=weights(frame[idx]))

    def iou(pred, b):
        return area(pred & target & b) / area((pred | target) & b).clip(1)

    brier = ((project(p) - target) ** 2 * free).sum((1, 2)) / area(free).clip(1)
    brier = macro(brier, area(free) > 0)
    for t in [0.12, 0.16, 0.20, 0.24, 0.28, 0.32, 0.40, "rank"]:
        cuts = np.array([rank_cut(a) for a in p]) if t == "rank" else np.full(len(p), t)
        proposal = p >= cuts[:, None, None]
        for gate in [0.0, 0.4, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8]:
            new = cum(proposal & (g >= gate)[:, None, None], n)
            pred = (project(new | (seed > 0)) >= 0.5) | init
            yes = area(pred & free) > 0
            recall = macro(yes, label)
            fpr = macro(yes, ~label)
            iou0 = macro(iou(pred, ok), np.ones_like(label))
            growth = macro(iou(pred, free), label)
            J = 0.65 * growth + 0.35 * iou0 - 0.06 * fpr - 0.25 * brier
            trials.append(
                dict(
                    name=name,
                    rule="rank" if t == "rank" else "fixed",
                    threshold=0 if t == "rank" else t,
                    gate=gate,
                    recall=recall,
                    false_growth=fpr,
                    iou=iou0,
                    growth=growth,
                    brier=brier,
                    J=J,
                    eligible=bool(recall >= recall_floor),
                )
            )
    eligible = [r for r in trials if r["name"] == name and r["rule"] == "fixed" and r["eligible"]]
    best = max(eligible, key=lambda r: r["J"])
    return dict(
        name=name, cal=[a, b], beta=beta.tolist(), bias=bias, threshold=best["threshold"], gate=best["gate"]
    )


def reference_recall(d):
    spec = json.loads((ROOT.parent / "phase3_v1/config.json").read_text())["parameters"]
    with np.load("artifacts/benchmarks/phase3_v1/oof.npz") as raw:
        a, b = spec["logistic"]["cal"]
        gate = cum(expit(a * raw["logistic"] + b), d.native) >= spec["logistic"]["threshold"]
    idx = d.df.growth.to_numpy() > 0
    return float(np.average(gate[idx], weights=weights(d.df[idx])))


if __name__ == "__main__":
    t = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    CACHE.mkdir(parents=True, exist_ok=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    d = load(True)
    assert set(d.df.year) == {2019}
    d.df[["tile", "event_id", "fold", "h"]].to_csv(OUT / "folds.csv", index=False)
    matrices = pack(d)
    tensors = [
        torch.as_tensor(a, device=DEVICE, dtype=torch.float32)
        for a in (d.x, d.y, d.v, *matrices, weights(d.df))
    ]
    floor = reference_recall(d)
    print(DEVICE, "floor", floor, flush=True)
    trials = []
    spec = {}
    runs = []
    for name in NAMES:
        z = np.zeros_like(d.y, dtype=np.float32)
        for fold in [0, 1, 2, -1]:
            tr = np.flatnonzero(d.df.fold != fold)
            va = np.flatnonzero(d.df.fold == fold) if fold >= 0 else None
            out, loss = fit(name, tensors, tr, va)
            if fold >= 0:
                z[va] = out
            runs.append(dict(name=name, fold=fold, n=len(tr), loss=loss, elapsed=time.perf_counter() - t))
            print(name, fold, loss[-1], round(time.perf_counter() - t, 2), flush=True)
        np.savez_compressed(CACHE / (name + ".npz"), logits=z)
        spec[name] = select(d, z, name, matrices, trials, floor)
        print(name, spec[name]["cal"], spec[name]["threshold"], spec[name]["gate"], flush=True)
    pd.DataFrame(trials).to_csv(OUT / "oof.csv", index=False)
    # Rank is a direct rule ablation using the same gate as the chosen fixed cut per backbone.
    chosen = max(
        [
            r
            for r in trials
            if r["eligible"]
            and r["gate"] == spec[r["name"]]["gate"]
            and (r["rule"] == "rank" or r["threshold"] == spec[r["name"]]["threshold"])
        ],
        key=lambda r: r["J"],
    )
    meta = dict(models=spec, selected=chosen, epochs=EPOCHS, seed=SEED, recall_floor=floor)
    (ROOT / "spread.json").write_text(json.dumps(meta, indent=2))
    freeze = {
        f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
        for f in ["spread.json", *[k + ".pt" for k in NAMES]]
    }
    (OUT / "training.json").write_text(
        json.dumps(
            dict(
                **meta,
                freeze=freeze,
                seconds=time.perf_counter() - t,
                peak_cuda=torch.cuda.max_memory_allocated(),
                runs=runs,
            ),
            indent=2,
        )
    )
    print(chosen)
