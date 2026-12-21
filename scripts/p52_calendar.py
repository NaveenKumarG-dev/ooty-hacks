"""Independent geographic and chronological comparisons on Oregon site-days."""

from pathlib import Path
import json, time, hashlib
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, log_loss
from fireline.research.calendar import design, probability, CENTERS
from fireline.refinement.ignition import estimate, HOLD
from fireline.selection.occurrence import adjust
from scripts.p52_data import OUT, ROOT

SRC = Path("artifacts/phase5/calendar_v2.csv")


def fit(train, weather, local):
    if (
        train.date.dt.year.max() > 2019
        or (pd.to_datetime(train.last_weather) > train.date - pd.Timedelta(days=2)).any()
    ):
        raise ValueError("Invalid training dates")
    sites = sorted(train.site.unique()) if local else []
    x = design(train, sites, weather)
    s = x.std(axis=0)
    s[s < 1e-8] = 1
    if sites:
        s[-3 * len(sites) :] = 1.0
    mu = x.mean(0)
    m = LogisticRegression(C=1, max_iter=1000, tol=1e-8).fit((x - mu) / s, train.y)
    b = m.coef_[0] / s
    fields = ["T2M_MAX", "RH2M", "WS10M", "PRECTOTCORR", "heat7", "rh7", "rain7", "rain30"]
    return dict(
        sites=sites,
        weather=weather,
        intercept=float(m.intercept_[0] - mu @ b),
        beta=b.tolist(),
        ranges={k: [float(train[k].min()), float(train[k].max())] for k in fields},
    )


def metrics(d, name):
    p = d[name].to_numpy()
    y = d.y.to_numpy()
    bins = np.minimum(9, (p * 10).astype(int))
    ece = sum(abs((p - y)[bins == i].sum()) for i in range(10)) / len(d)
    return dict(
        n=len(d),
        obs=y.mean(),
        score=p.mean(),
        brier=((p - y) ** 2).mean(),
        ece=ece,
        ap=average_precision_score(y, p) if y.any() else np.nan,
        auc=roc_auc_score(y, p) if len(np.unique(y)) > 1 else np.nan,
        logloss=log_loss(y, p, labels=[0, 1]),
    )


def month_ci(d, model, ref):
    delta = (d[model] - d.y) ** 2 - (d[ref] - d.y) ** 2
    v = delta.groupby(d.date.dt.to_period("M")).agg(["sum", "size"]).to_numpy()
    draws = v[np.random.default_rng(2026).integers(len(v), size=(5000, len(v)))].sum(1)
    return dict(
        delta=delta.mean(),
        lo=np.quantile(draws[:, 0] / draws[:, 1], 0.025),
        hi=np.quantile(draws[:, 0] / draws[:, 1], 0.975),
    )


if __name__ == "__main__":
    t = time.perf_counter()
    d = pd.read_csv(SRC, parse_dates=["date"])
    assert len(d) == 51130 and d.date.dt.year.max() == 2023 and set(d.site) == set(CENTERS)
    assert not d.duplicated(["site", "date"]).any()
    train = d[d.date.dt.year <= 2019].copy()
    ablate = fit(train, False, True)
    known = fit(train, True, True)
    no_site = fit(train[~train.site.isin(HOLD)], True, False)
    held = {k: fit(train[train.site != k], True, False) for k in CENTERS}
    (ROOT / "calendar.json").write_text(json.dumps(known, indent=2))
    (OUT / "calendar_fit.json").write_text(
        json.dumps(
            dict(
                season=ablate,
                zero_shot=no_site,
                held=held,
                source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),
                calendar_sha256=hashlib.sha256((ROOT / "calendar.json").read_bytes()).hexdigest(),
            ),
            indent=2,
        )
    )
    test = d[d.date.dt.year >= 2020].copy()
    test["original"] = estimate(test)
    offsets = json.loads(Path("artifacts/models/phase51_v3/sites.json").read_text())["offset"]
    test["adapted"] = adjust(test.original, test.site.map(offsets))
    for k, cfg in [("season", ablate), ("site_weather", known), ("eight_only", no_site)]:
        test[k] = probability(test, cfg)
    for k, g in test.groupby("site"):
        test.loc[g.index, "leave_one"] = probability(g, held[k])
    rows = []
    pairs = []
    reliability = []
    for split, g in [("all", test), *test.groupby("split"), *test.groupby("site")]:
        for method in ["original", "adapted", "season", "site_weather", "eight_only", "leave_one"]:
            rows.append(dict(group=split, model=method, **metrics(g, method)))
            if split in ("temporal", "geographic", "all"):
                for idx, b in g.groupby(np.minimum(9, (10 * g[method]).astype(int))):
                    reliability.append(
                        dict(
                            group=split,
                            model=method,
                            bin=idx,
                            n=len(b),
                            pred=b[method].mean(),
                            obs=b.y.mean(),
                        )
                    )
        for method, ref in [
            ("site_weather", "original"),
            ("site_weather", "adapted"),
            ("site_weather", "season"),
            ("leave_one", "original"),
            ("eight_only", "original"),
        ]:
            pairs.append(dict(group=split, model=method, ref=ref, **month_ci(g, method, ref)))
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "occurrence.csv", index=False)
    pd.DataFrame(pairs).to_csv(OUT / "occurrence_pairs.csv", index=False)
    pd.DataFrame(reliability).to_csv(OUT / "occurrence_bins.csv", index=False)
    print(frame.iloc[:18].round(5).to_string(index=False))
    print(time.perf_counter() - t)
