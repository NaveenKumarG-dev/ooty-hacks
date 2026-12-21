"""Three-fold incident cross-fitting. No validation file is loaded here."""

from pathlib import Path
import json, time, copy, os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score, log_loss
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb
import xgboost as xgb
import torch
import psutil
from fireline.predictive.network import ProgressionNet
from fireline.predictive.inputs import DIRECT, CHANNELS, prior_logit, summaries, project

OUT = Path("reports/phase_3")
STORE = Path("artifacts/models/phase3_v1")
DATA = Path("artifacts/processed/phase3_v1")
CACHE = Path("artifacts/benchmarks/phase3_v1")
SEED = 2026
EVENTS = ["logistic", "lightgbm", "xgboost"]
PIXELS = ["direct_tree", "guided_tree", "direct_net", "guided_net"]


def load_train():
    df = pd.read_csv(OUT / "samples.csv")
    df = df[df.split == "train"].reset_index(drop=True)
    if (
        not (df.year == 2019).all()
        or not (df.cohort == "wildfire_only").all()
        or df.event_id.nunique() != 174
        or df.groupby("event_id").fold.nunique().max() != 1
    ):
        raise ValueError("Invalid train manifest")
    X = np.empty((len(df), len(CHANNELS), 64, 64), np.float32)
    Y = np.zeros((len(df), 64, 64), bool)
    V = Y.copy()
    native = {}
    for tile, group in df.groupby("tile", sort=False):
        if not tile.startswith(group.event_id.iloc[0] + "_") or group.event_id.iloc[0][-8:-4] != "2019":
            raise ValueError("Forbidden training input")
        with np.load(DATA / (tile + ".npz")) as z:
            idx = group.index
            X[idx] = z["x"]
            V[idx] = z["mask"][1:] & ~z["area"][0]
            Y[idx] = z["area"][1:] & V[idx]
            native[tile] = [z[k] for k in ("truth", "valid", "wy", "wx")]
    return df, X, Y, V, native


def event_fit(name, X, y, w, tr, te, refit):
    if name == "logistic":
        s = StandardScaler().fit(X[tr], sample_weight=w[tr])
        model = LogisticRegression(C=0.1, max_iter=500).fit(s.transform(X[tr]), y[tr], sample_weight=w[tr])
        beta = model.coef_[0] / s.scale_
        intercept = model.intercept_[0] - beta @ s.mean_
        if refit:
            (STORE / "logistic.json").write_text(json.dumps(dict(beta=beta.tolist(), intercept=intercept)))
        return X[te] @ beta + intercept
    if name == "lightgbm":
        model = lgb.LGBMClassifier(
            n_estimators=70,
            learning_rate=0.05,
            num_leaves=6,
            max_depth=3,
            min_child_samples=30,
            reg_lambda=2,
            random_state=SEED,
            n_jobs=2,
            verbosity=-1,
            deterministic=True,
            force_col_wise=True,
        )
        model.fit(X[tr], y[tr], sample_weight=w[tr])
        if refit:
            model.booster_.save_model(str(STORE / "lightgbm.txt"))
        return model.booster_.predict(X[te], raw_score=True, num_threads=2)
    model = xgb.XGBClassifier(
        n_estimators=70,
        learning_rate=0.05,
        max_depth=3,
        reg_lambda=3,
        min_child_weight=6,
        tree_method="hist",
        random_state=SEED,
        n_jobs=2,
    )
    model.fit(X[tr], y[tr], sample_weight=w[tr])
    if refit:
        model.save_model(STORE / "xgboost.ubj")
    return model.predict(X[te], output_margin=True)


def pixel_matrix(x, n):
    return np.moveaxis(x[:, :n], 1, -1).reshape(-1, n)


def tree_fit(name, X, Y, V, tr, te, refit):
    guided = name.startswith("guided")
    n = len(CHANNELS if guided else DIRECT)
    rng = np.random.default_rng(SEED)
    # Equal probability per eligible pixel across fields. No oversampling of positives.
    eligible = np.flatnonzero(V[tr])
    indices = rng.choice(eligible, size=min(len(eligible), 180000), replace=False)
    row, r, c = np.unravel_index(indices, (len(tr), 64, 64))
    i = tr[row]
    mat = X[i, :n, r, c]
    offset = prior_logit(X)[i, r, c] if guided else None
    dataset = lgb.Dataset(mat, label=Y[i, r, c].astype(np.int8), init_score=offset)
    params = dict(
        objective="binary",
        num_leaves=15,
        min_data_in_leaf=250,
        learning_rate=0.065,
        lambda_l2=5,
        num_threads=3,
        verbosity=-1,
        seed=SEED,
        deterministic=True,
        force_col_wise=True,
    )
    m = lgb.train(params, dataset, num_boost_round=75)
    if refit:
        m.save_model(str(STORE / (name + ".txt")))
        return
    out = []
    for start in range(0, len(te), 16):
        a = X[te[start : start + 16]]
        z = m.predict(pixel_matrix(a, n), raw_score=True, num_threads=3).reshape(-1, 64, 64)
        out.append(z + prior_logit(a) if guided else z)
    return np.concatenate(out)


def net_fit(name, data, tr, te, epochs, fold, log):
    guided = name.startswith("guided")
    torch.manual_seed(SEED)
    x, y, v = data
    net = ProgressionNet(guided).to(x.device)
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.002, weight_decay=0.001)
    amp = x.is_cuda
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    rng = np.random.default_rng(SEED)
    best = 1e9
    best_epoch = 0
    history = []
    for epoch in range(1, epochs + 1):
        net.train()
        perm = rng.permutation(tr)
        for i in range(0, len(perm), 16):
            j = perm[i : i + 16]
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=x.device.type, dtype=torch.float16, enabled=amp):
                raw = net(x[j])
                loss = (
                    torch.nn.functional.binary_cross_entropy_with_logits(raw, y[j], reduction="none") * v[j]
                ).sum() / v[j].sum().clamp_min(1)
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite AMP loss")
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
        if fold < 0:
            continue
        with torch.no_grad():
            net.eval()
            out = torch.cat([net(x[te[i : i + 16]]) for i in range(0, len(te), 16)])
            val = (
                (
                    torch.nn.functional.binary_cross_entropy_with_logits(out, y[te], reduction="none")
                    * v[te]
                ).sum()
                / v[te].sum()
            ).item()
        history.append(val)
        if val < best - 1e-5:
            best = val
            best_epoch = epoch
            logits = out.cpu().numpy()
            weights = copy.deepcopy(net.state_dict())
        if epoch - best_epoch >= 4:
            break
    if fold < 0:
        torch.save(net.cpu().state_dict(), STORE / (name + ".pt"))
    else:
        torch.save({k: v.cpu() for k, v in weights.items()}, CACHE / f"{name}_fold{fold}.pt")
    log.append(
        dict(
            model=name,
            fold=fold,
            epochs=epoch,
            chosen=best_epoch if fold >= 0 else epochs,
            parameters=sum(t.numel() for t in net.parameters()),
            validation_loss=history,
        )
    )
    print(name, fold, epoch, best_epoch, flush=True)
    if fold >= 0:
        return logits


def calibrate(score, target, weight=None):
    cal = LogisticRegression(C=1.0, max_iter=500).fit(score[:, None], target, sample_weight=weight)
    return [float(cal.coef_[0, 0]), float(cal.intercept_[0])]


def temporal(df, p):
    for _, g in df.groupby("tile", sort=False):
        p[g.index] = np.maximum.accumulate(p[g.index], axis=0)
    return p


def select(df, X, Y, V, native, oof, w):
    params = {}
    curves = []
    label = df.growth.to_numpy() > 0
    for name in EVENTS + PIXELS:
        z = oof[name]
        if name in EVENTS:
            a, b = calibrate(z, label, w)
            p = temporal(df, expit(z * a + b))
            for t in np.arange(0.25, 0.96, 0.01):
                pred = p >= t
                tpr = np.average(pred[label], weights=w[label])
                fpr = np.average(pred[~label], weights=w[~label])
                curves.append(dict(model=name, threshold=t, score=tpr - fpr, tpr=tpr, fpr=fpr))
            threshold = max([c for c in curves if c["model"] == name], key=lambda c: c["score"])[
                "threshold"
            ]
            params[name] = dict(
                cal=[a, b], threshold=threshold, oof_logloss=log_loss(label, p, sample_weight=w)
            )
            continue
        a, b = calibrate(z[V][::9], Y[V][::9])
        p = temporal(df, expit(z * a + b))
        for threshold in np.arange(0.08, 0.51, 0.03):
            scores = []
            for tile, g in df.groupby("tile", sort=False):
                truth, valid, wy, wx = native[tile]
                pred = project((p[g.index] >= threshold) | (X[g.index, 0] > 0), wy, wx) >= 0.5
                new = pred & ~truth[0] & valid[1:]
                target = truth[1:] & ~truth[0] & valid[1:]
                union = (new | target).sum((1, 2))
                growth = (new & target).sum((1, 2)) / np.maximum(union, 1)
                total = (pred & truth[1:] & valid[1:]).sum((1, 2)) / np.maximum(
                    1, ((pred | truth[1:]) & valid[1:]).sum((1, 2))
                )
                scores.extend(zip(g.event_id, growth, total, target.any((1, 2))))
            m = pd.DataFrame(scores, columns=["eid", "growth", "iou", "yes"])
            j = (
                0.7 * m[m.yes].groupby("eid").growth.mean().mean()
                + 0.3 * m.groupby("eid").iou.mean().mean()
            )
            curves.append(dict(model=name, threshold=threshold, score=j))
        best = max([c for c in curves if c["model"] == name], key=lambda c: c["score"])
        params[name] = dict(cal=[a, b], threshold=best["threshold"], oof_J=best["score"])
    pd.DataFrame(curves).to_csv(OUT / "thresholds.csv", index=False)
    return params


if __name__ == "__main__":
    for folder in (STORE, CACHE):
        folder.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(device, flush=True)
    df, X, Y, V, native = load_train()
    frame = pd.DataFrame([summaries(x) for x in X])
    m = frame.to_numpy(dtype=float)
    y = (df.growth.to_numpy() > 0).astype(int)
    w = 1 / df.groupby("event_id").tile.transform("size").to_numpy()
    w = w / w.mean()
    oof = {name: np.full(len(df), np.nan) for name in EVENTS}
    oof.update({name: np.full(Y.shape, np.nan, np.float32) for name in PIXELS})
    log = []
    tensors = [torch.as_tensor(a, dtype=torch.float32, device=device) for a in (X, Y, V)]
    for fold in (0, 1, 2, -1):
        tr = np.flatnonzero(df.fold != fold)
        te = np.flatnonzero(df.fold == fold) if fold >= 0 else tr[:1]
        for name in EVENTS:
            raw = event_fit(name, m, y, w, tr, te, fold < 0)
            if fold >= 0:
                oof[name][te] = raw
        for name in PIXELS:
            if name.endswith("tree"):
                raw = tree_fit(name, X, Y, V, tr, te, fold < 0)
            else:
                epochs = (
                    24 if fold >= 0 else int(np.median([r["chosen"] for r in log if r["model"] == name]))
                )
                raw = net_fit(name, tensors, tr, te, epochs, fold, log)
            if fold >= 0:
                oof[name][te] = raw
        print("fold", fold, round(time.perf_counter() - start, 2), flush=True)
    if not all(np.isfinite(a).all() for a in oof.values()):
        raise ValueError("Incomplete OOF")
    np.savez_compressed(CACHE / "oof.npz", **oof)
    params = select(df, X, Y, V, native, oof, w)
    config = dict(
        version="phase3_v1",
        seed=SEED,
        channels=CHANNELS,
        summary=list(frame.columns),
        parameters=params,
        growth=min(EVENTS, key=lambda n: params[n]["oof_logloss"]),
        spatial=max(PIXELS, key=lambda n: params[n]["oof_J"]),
        physics=json.loads(Path("reports/phase_2_1/calibration.json").read_text())["full_train"],
    )
    (STORE / "config.json").write_text(json.dumps(config, indent=2))
    (OUT / "training.json").write_text(
        json.dumps(
            dict(
                config=config,
                history=log,
                device=torch.cuda.get_device_name() if device == "cuda" else device,
                seconds=time.perf_counter() - start,
                peak_mb=getattr(
                    psutil.Process().memory_info(), "peak_wset", psutil.Process().memory_info().rss
                )
                / 1e6,
                peak_gpu_mb=torch.cuda.max_memory_allocated() / 1e6 if device == "cuda" else 0,
            ),
            indent=2,
        )
    )
    print(config["growth"], config["spatial"], params)
