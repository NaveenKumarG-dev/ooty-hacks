"""Geographic transfer, calibration-in-the-large and response to location uncertainty."""

import hashlib, json, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import brentq
from sklearn.metrics import average_precision_score, roc_auc_score
from fireline.refinement.ignition import CENTERS, estimate, ROOT
from fireline.selection.occurrence import adjust, applicability
from scripts.p5_ignition import SRC, FILES
from scripts.p51_heads import OUT, ROOT as NEW


def causes():
    raw = SRC / "odf51.csv"
    d = pd.read_csv(raw)
    old = pd.read_csv(SRC / "odf.csv")
    assert d[old.columns].equals(old) and d.fireyear.between(2010, 2023).all()

    def parse(col):
        return pd.to_datetime(col, format="%Y %b %d %I:%M:%S %p", errors="coerce").fillna(
            pd.to_datetime(col, format="ISO8601", errors="coerce")
        )

    start = parse(d.ign_datetime)
    disc = parse(d.discover_datetime)
    ok = (
        start.notna()
        & start.dt.year.eq(d.fireyear)
        & ~(start > disc)
        & d.lat_dd.between(41, 47)
        & d.long_dd.between(-125, -116)
    )
    print(
        FILES["odf"].replace("reportdatetime", "reportdatetime,humanorlightning,generalcause"),
        hashlib.sha256(raw.read_bytes()).hexdigest(),
    )
    print(
        len(d), ok.sum(), (start[ok] == disc[ok]).sum(), d.loc[ok].humanorlightning.value_counts().to_dict()
    )
    out = []
    for name, (lat, lon) in CENTERS.items():
        a = (
            np.sin(np.radians(d.lat_dd - lat) / 2) ** 2
            + np.cos(np.radians(lat))
            * np.cos(np.radians(d.lat_dd))
            * np.sin(np.radians(d.long_dd - lon) / 2) ** 2
        )
        dist = 12742 * np.arcsin(np.sqrt(a))
        within = ok & (dist <= 40)
        for season, season_mask in [
            ("Jun-Sep", start.dt.month.between(6, 9)),
            ("Oct-May", ~start.dt.month.between(6, 9)),
        ]:
            s = within & season_mask
            out.append(
                dict(
                    site=name,
                    season=season,
                    n=s.sum(),
                    human=(s & d.humanorlightning.eq("Human")).sum(),
                    lightning=(s & d.humanorlightning.eq("Lightning")).sum(),
                    uncertain=(s & d.humanorlightning.eq("Under Invest")).sum(),
                    edge1km=(ok & season_mask & ((dist - 40).abs() <= 1)).sum(),
                    rounded=(s & d.lat_dd.round(2).eq(d.lat_dd) & d.long_dd.round(2).eq(d.long_dd)).sum(),
                )
            )
    return pd.DataFrame(out)


def offset(d):
    if d.date.max() >= pd.Timestamp("2020-01-01"):
        raise ValueError("Adaptation requires pre-2020 data")
    target = (d.y.sum() + 365 * d.p.mean()) / (len(d) + 365)
    return brentq(lambda b: adjust(d.p, b).mean() - target, -20, 20)


def stats(g, p):
    y = g.y.to_numpy()
    ece = 0
    for k in range(10):
        sel = np.minimum(9, (10 * p).astype(int)) == k
        ece += abs(y[sel].sum() - p[sel].sum()) / len(p)
    return dict(
        n=len(g),
        prevalence=y.mean(),
        score=p.mean(),
        brier=np.mean((p - y) ** 2),
        ece=ece,
        ap=average_precision_score(y, p) if y.any() else np.nan,
        auc=roc_auc_score(y, p) if len(np.unique(y)) > 1 else np.nan,
        outside=g.outside.mean(),
    )


if __name__ == "__main__":
    start = time.perf_counter()
    c = causes()
    c.to_csv(OUT / "causes.csv", index=False)
    d = pd.read_csv(SRC / "calendar_v2.csv", parse_dates=["date"])
    assert d.date.dt.year.max() == 2023 and d["count"].sum() == c.n.sum() and len(d) == 51130
    spec = json.loads((ROOT / "odf.json").read_text())["lightgbm"]
    train = d[d.split == "train"]
    ranges = {k: [train[k].min().item(), train[k].max().item()] for k in spec["fields"]}
    d["p"] = estimate(d)
    shifts = {site: offset(g) for site, g in d[d.date.dt.year.between(2018, 2019)].groupby("site")}
    model = dict(ranges=ranges, offset=shifts, prior_days=365, fit_years=[2018, 2019])
    (NEW / "sites.json").write_text(json.dumps(model, indent=2))
    d = d[d.date.dt.year >= 2020].copy()
    d["outside"] = [
        bool(applicability(r["site"], r, model)["outside_training_range"]) for r in d.to_dict("records")
    ]
    d["local"] = adjust(d.p, d.site.map(shifts))
    d["season"] = np.where(d.date.dt.month.between(6, 9), "Jun-Sep", "Oct-May")
    rows = []
    for cols in [["split"], ["split", "site"], ["split", "season"]]:
        for key, g in d.groupby(cols):
            for method in ["p", "local"]:
                rows.append(dict(**dict(zip(cols, key)), method=method, **stats(g, g[method].to_numpy())))
    pd.DataFrame(rows).to_csv(OUT / "transfer.csv", index=False)
    for split, g in d.groupby("split"):
        delta = (
            ((g.local - g.y) ** 2 - (g.p - g.y) ** 2)
            .groupby(g.date.dt.to_period("M"))
            .agg(["sum", "size"])
            .to_numpy()
        )
        sample = delta[np.random.default_rng(2026).integers(len(delta), size=(5000, len(delta)))].sum(1)
        print(
            split,
            "Brier delta",
            delta[:, 0].sum() / delta[:, 1].sum(),
            np.quantile(sample[:, 0] / sample[:, 1], [0.025, 0.975]),
        )
    print(time.perf_counter() - start)
