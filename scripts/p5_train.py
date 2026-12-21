"""Paired development sweep with model selection before scoring any 2023 file."""

import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np, pandas as pd, time, torch, json, copy, psutil, hashlib
from pathlib import Path
import torch.nn.functional as F
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from scipy.special import expit
from fireline.refinement.spatial import architecture, assemble, ROOT
from fireline.predictive.inputs import summaries, project
from scripts.p5_ignition import calibrate
from scripts.p5_physics import V1, OUT, PARAM

EXTRA = Path("artifacts/phase5/windows")
device = "cuda" if torch.cuda.is_available() else "cpu"


def load(validation):
    d = pd.read_csv("reports/phase_3/samples.csv")
    d = d[(d.h == 12) & (d.year == (2023 if validation else 2019)) & (d.cohort == "wildfire_only")][
        ["tile", "year", "fold"]
    ]
    if not validation:
        d = pd.concat([d, pd.read_csv(OUT / "expanded.csv").assign(fold=3)])
    X = []
    Y = []
    V = []
    rows = []
    native = []
    for r in d.itertuples():
        eid = r.tile.split("_")[0]
        if eid[-8:-4] != str(r.year) or r.year not in (2014, 2019, 2023) or (r.year == 2023) != validation:
            raise ValueError(eid)
        with np.load((EXTRA if r.year == 2014 else V1) / (r.tile + ".npz")) as z:
            x, area, mask, truth, valid, wy, wx = [
                z[k] for k in ["x", "area", "mask", "truth", "valid", "wy", "wx"]
            ]
            free = mask[0] & mask[1:] & ~area[0]
            idx = slice(len(rows), len(rows) + len(x))
            X.extend(x)
            Y.extend(area[1:] & free)
            V.extend(free)
            native.append((idx, truth, valid, wy, wx))
            for i in range(len(x)):
                rows.append(
                    dict(
                        tile=r.tile,
                        event_id=eid,
                        year=r.year,
                        fold=r.fold,
                        h=(i + 1) * 12,
                        y=int((truth[i + 1] & ~truth[0] & valid[0] & valid[i + 1]).any()),
                    )
                )
    return np.stack(X), np.stack(Y), np.stack(V), pd.DataFrame(rows), native


def lossfn(z, y, m, kind):
    bce = F.binary_cross_entropy_with_logits(z, y, reduction="none")
    prob = z.sigmoid()
    den = m.sum().clamp_min(1)
    base = (bce * m).sum() / den
    if kind == "dice":
        dice = (2 * (prob * y * m).sum((1, 2)) + 1) / (((prob + y) * m).sum((1, 2)) + 1)
        return base + 0.35 * (1 - dice.mean())
    if kind == "focal":
        return (bce * (y - prob).square() * m).sum() / den
    if kind == "boundary":
        edge = F.max_pool2d(y, 3, 1, 1) + F.max_pool2d(-y, 3, 1, 1)
        return base + 2 * (bce * edge * m).sum() / den
    if kind == "hard":
        return base + 0.25 * ((bce * m * (1 - y)).flatten(1).topk(256).values.mean())
    return base


def predict(m, x):
    with torch.inference_mode():
        return torch.cat([m(a) for a in x.split(16)]).cpu().numpy()


def train(name, kind, tensors, tr, ca):
    torch.manual_seed(2026)
    gen = np.random.default_rng(2026)
    x, y, v = tensors
    net = architecture(kind).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.002, weight_decay=0.001)
    amp = device == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    best = 1e8
    losses = []
    for e in range(1, 13):
        net.train()
        order = gen.permutation(tr)
        for i in range(0, len(order), 16):
            j = order[i : i + 16]
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=amp):
                z = net(x[j])
                loss = lossfn(z, y[j], v[j], kind)
            if not torch.isfinite(loss):
                raise ValueError(name)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
        net.eval()
        with torch.inference_mode():
            z = torch.cat([net(a) for a in x[ca].split(16)])
            val = float(lossfn(z, y[ca], v[ca], kind))
        losses.append(val)
        if val < best:
            best = val
            epoch = e
            state = copy.deepcopy(net.state_dict())
        if e - epoch >= 3:
            break
    net.load_state_dict(state)
    torch.save(net.cpu().state_dict(), ROOT / (name + ".pt"))
    return predict(net.to(device), x[ca]), dict(
        epoch=epoch, losses=losses, parameters=sum(p.numel() for p in net.parameters())
    )


def gate(frame, df, tr):
    from sklearn.utils.class_weight import compute_sample_weight

    w = 1 / df.iloc[tr].groupby("event_id").tile.transform("size").to_numpy()
    w /= w.mean()
    x = frame.to_numpy(float)[tr]
    scale = StandardScaler().fit(x, sample_weight=w)
    b = LogisticRegression(C=0.1, max_iter=500).fit(
        scale.transform(x), df.y.to_numpy()[tr], sample_weight=w
    )
    beta = b.coef_[0] / scale.scale_
    return dict(beta=beta.tolist(), bias=b.intercept_[0] - beta @ scale.mean_, fields=list(frame.columns))


def probabilities(x, z, frame, native, cfg):
    p = np.zeros((len(x), 64, 64))
    g = expit(frame[cfg["fields"]].to_numpy() @ cfg["beta"] + cfg["bias"])
    for idx, *_ in native:
        g[idx] = np.maximum.accumulate(g[idx])
        p[idx] = assemble(z[idx], g[idx], x[idx][0, 0] > 0, cfg)
    return p, g


def metrics(df, native, p, threshold, details=False):
    scores = []
    for idx, truth, valid, wy, wx in native:
        prob = project(p[idx], wy, wx)
        # Apply the production threshold at 100 m before voting onto native support.
        pred = (project((p[idx] >= threshold) | initial[idx], wy, wx) >= 0.5) | truth[0]
        for a, q, b, ok in zip(pred, prob, truth[1:], valid[1:] & valid[0]):
            free = ok & ~truth[0]
            yes = (b & free).any()

            def iou(m):
                return (a & b & m).sum() / max(1, ((a | b) & m).sum())

            scores.append(
                (
                    iou(ok),
                    iou(free) if yes else np.nan,
                    np.nan if yes else float((a & free).any()),
                    np.mean((b[free] - q[free]) ** 2) if free.any() else np.nan,
                    average_precision_score(b[free], q[free]) if yes and details else np.nan,
                )
            )
    out = df.copy()
    out[["iou", "growth", "false_growth", "brier", "pixel_ap"]] = scores
    return out


def group(m):
    return (
        m.groupby("event_id")[["iou", "growth", "false_growth", "brier", "pixel_ap"]]
        .mean()
        .mean()
        .to_dict()
    )


def prepare(data, indices):
    x, y, v, d, native = data
    chosen = np.zeros(len(x), bool)
    chosen[indices] = True
    pairs = []
    offset = 0
    for sl, *other in native:
        if chosen[sl].all():
            pairs.append((slice(offset, offset + sl.stop - sl.start), *other))
            offset += sl.stop - sl.start
    assert offset == len(indices)
    return x[indices], d.iloc[indices].reset_index(drop=True), pairs


if __name__ == "__main__":
    t = time.time()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    data = load(False)
    X, Y, V, d, native = data
    tr = np.flatnonzero(d.fold != 0)
    ca = np.flatnonzero(d.fold == 0)
    x, dc, nc = prepare(data, ca)
    initial = x[:, 0] > 0
    frame = pd.DataFrame([summaries(a) for a in X]).drop(columns=["iso", "aniso", "roth"])
    tensors = [torch.as_tensor(a, dtype=torch.float32, device=device) for a in (X, Y, V)]
    variants = {}
    trials = []
    for name in [
        "current_bce",
        "current_fusion",
        "expanded_bce",
        "expanded_dice",
        "expanded_focal",
        "expanded_boundary",
        "expanded_hard",
        "expanded_fixed",
        "expanded_fusion",
    ]:
        kind = name.split("_")[1]
        train_idx = tr if name.startswith("expanded") else np.flatnonzero((d.fold != 0) & (d.year == 2019))
        z, info = train(name, kind, tensors, train_idx, ca)
        valid = V[ca]
        cal = calibrate(z[valid][::9].astype(float), Y[ca][valid][::9])
        cfg = dict(kind=kind, cal=cal, **gate(frame, d, train_idx), **info)
        for power in (0.0, 1.5):
            p, _ = probabilities(x, z, frame.iloc[ca], nc, dict(**cfg, power=power))
            for threshold in (0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32):
                m = group(metrics(dc, nc, p, threshold))
                J = 0.65 * m["growth"] + 0.35 * m["iou"] - 0.06 * m["false_growth"] - 0.25 * m["brier"]
                trials.append(dict(name=name, power=power, threshold=threshold, J=J, **m))
        best = max([r for r in trials if r["name"] == name], key=lambda r: r["J"])
        variants[name] = dict(**cfg, power=best["power"], threshold=best["threshold"], J=best["J"])
        print(
            name,
            info["epoch"],
            best["J"],
            best["power"],
            best["threshold"],
            round(time.time() - t),
            flush=True,
        )
    pd.DataFrame(trials).to_csv(OUT / "spatial_trials.csv", index=False)
    selected = max(variants, key=lambda n: variants[n]["J"])
    spec = dict(selected=selected, variants=variants, physics=PARAM)
    (ROOT / "spatial.json").write_text(json.dumps(spec, indent=2))
    (OUT / "spatial_freeze.json").write_text(
        json.dumps(
            {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.iterdir() if p.is_file()},
            indent=2,
        )
    )
    (OUT / "training.json").write_text(
        json.dumps(
            dict(
                **spec,
                seconds=time.time() - t,
                train=len(tr),
                cal=len(ca),
                device=torch.cuda.get_device_name() if device == "cuda" else "cpu",
                peak_mb=torch.cuda.max_memory_allocated() / 1e6,
                ram_mb=psutil.Process().memory_info().rss / 1e6,
            ),
            indent=2,
        )
    )
    X, Y, V, d, native = load(True)
    initial = X[:, 0] > 0
    frame = pd.DataFrame([summaries(a) for a in X])
    scores = []
    for name, cfg in variants.items():
        net = architecture(cfg["kind"])
        net.load_state_dict(torch.load(ROOT / (name + ".pt"), map_location="cpu", weights_only=True))
        z = predict(net.eval().to(device), torch.from_numpy(X).to(device))
        for power in (0.0, 1.5):
            p, g = probabilities(X, z, frame, native, dict(cfg, power=power))
            threshold = max(
                [r for r in trials if r["name"] == name and r["power"] == power], key=lambda r: r["J"]
            )["threshold"]
            result = metrics(d, native, p, threshold, True).assign(
                name=name, power=power, gate=g, threshold=threshold, chosen=power == cfg["power"]
            )
            scores.append(result)
            if power == cfg["power"]:
                print(name, group(result), flush=True)
    pd.concat(scores).to_csv(OUT / "spatial_predictions.csv", index=False)
    print("total seconds", time.time() - t)
