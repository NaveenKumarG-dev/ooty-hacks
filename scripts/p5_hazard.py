"""Exploratory 12-hour conditional hazard with cumulative incidence via product of survival."""

from scripts import p5_train as t
import torch, time, json, numpy as np, pandas as pd

if __name__ == "__main__":
    start = time.time()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    data = t.load(False)
    X, Y, V, d, native = data
    risk = V.copy()
    for sl, *_ in native:
        risk[sl.start + 1 : sl.stop] &= ~np.logical_or.accumulate(Y[sl][:-1], axis=0)
    tr = np.flatnonzero(d.fold != 0)
    ca = np.flatnonzero(d.fold == 0)
    tensors = [torch.as_tensor(a, dtype=torch.float32, device=t.device) for a in (X, Y, risk)]
    z, info = t.train("hazard", "hazard", tensors, tr, ca)
    valid = risk[ca]
    cal = t.calibrate(z[valid][::9].astype(float), Y[ca][valid][::9])
    frame = pd.DataFrame([t.summaries(a) for a in X]).drop(columns=["iso", "aniso", "roth"])
    cfg = dict(kind="hazard", cal=cal, **t.gate(frame, d, tr), **info)
    x, dc, nc = t.prepare(data, ca)
    curves = []
    for power in (0.0, 1.5):
        p, _ = t.probabilities(x, z, frame.iloc[ca], nc, dict(**cfg, power=power))
        for threshold in (0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.32):
            m = t.group(t.metrics(dc, nc, p, threshold, x[:, 0] > 0))
            J = 0.65 * m["growth"] + 0.35 * m["iou"] - 0.06 * m["false_growth"] - 0.25 * m["brier"]
            curves.append(dict(power=power, threshold=threshold, J=J, **m))
    best = max(curves, key=lambda r: r["J"])
    cfg.update(threshold=best["threshold"], power=best["power"], J=best["J"])
    (t.ROOT / "hazard.json").write_text(json.dumps(cfg, indent=2))
    pd.DataFrame(curves).to_csv(t.OUT / "hazard_trials.csv", index=False)
    X, Y, V, d, native = t.load(True)
    frame = pd.DataFrame([t.summaries(a) for a in X])
    net = t.architecture("hazard")
    net.load_state_dict(torch.load(t.ROOT / "hazard.pt", map_location="cpu", weights_only=True))
    z = t.predict(net.eval().to(t.device), torch.from_numpy(X).to(t.device))
    rows = []
    for power in (0.0, 1.5):
        p, g = t.probabilities(X, z, frame, native, dict(cfg, power=power))
        th = max([r for r in curves if r["power"] == power], key=lambda r: r["J"])["threshold"]
        res = t.metrics(d, native, p, th, X[:, 0] > 0, True).assign(
            name="hazard", power=power, gate=g, threshold=th, chosen=power == cfg["power"]
        )
        print(power, t.group(res))
        rows.append(res)
    pd.concat(rows).to_csv(t.OUT / "hazard_predictions.csv", index=False)
    print(time.time() - start)
