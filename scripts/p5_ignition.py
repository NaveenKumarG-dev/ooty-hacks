"""Natural-calendar regional ignition experiment, without case-control subsampling."""

import json, hashlib, time
from pathlib import Path
import pandas as pd, numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.metrics import average_precision_score, roc_auc_score, log_loss
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb, xgboost as xgb
from fireline.refinement.ignition import CENTERS, HOLD, ROOT, estimate

OUT = Path("reports/phase_5")
SRC = Path("artifacts/phase5")
FILES = {
    "odf": "https://data.oregon.gov/resource/fa7z-shhx.csv?$select=serial,fireyear,firecategory,districtname,lat_dd,long_dd,ign_datetime,discover_datetime,reportdatetime&$where=fireyear%20between%20%272010%27%20and%20%272023%27&$limit=50000&$order=serial",
    **{
        name: f"https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,RH2M,WS10M,PRECTOTCORR&community=AG&longitude={lon}&latitude={lat}&start=20091201&end=20231231&format=CSV"
        for name, (lat, lon) in CENTERS.items()
    },
}


def build():
    d = pd.read_csv(SRC / "odf.csv")
    assert len(d) < 50000 and d.fireyear.between(2010, 2023).all()

    def parse(col):
        return pd.to_datetime(col, format="%Y %b %d %I:%M:%S %p", errors="coerce").fillna(
            pd.to_datetime(col, format="ISO8601", errors="coerce")
        )

    start = parse(d.ign_datetime)
    disc = parse(d.discover_datetime)
    valid = (
        start.notna()
        & start.dt.year.eq(d.fireyear)
        & ~(start > disc)
        & d.lat_dd.between(41, 47)
        & d.long_dd.between(-125, -116)
    )
    print(
        "Registry",
        len(d),
        "missing",
        start.isna().sum(),
        "valid",
        valid.sum(),
        "same as discovery",
        (start[valid] == disc[valid]).sum(),
    )
    frames = []
    for name, (lat, lon) in CENTERS.items():
        h = (
            np.sin(np.radians(d.lat_dd - lat) / 2) ** 2
            + np.cos(np.radians(lat))
            * np.cos(np.radians(d.lat_dd))
            * np.sin(np.radians(d.long_dd - lon) / 2) ** 2
        )
        mask = valid & (6371 * 2 * np.arcsin(np.sqrt(h)) <= 40)
        p = SRC / (name + ".csv")
        text = p.read_text()
        w = pd.read_csv(p, skiprows=text.splitlines().index("-END HEADER-") + 1)
        w.index = pd.to_datetime(w.YEAR * 1000 + w.DOY, format="%Y%j")
        assert w.index.equals(pd.date_range("2009-12-01", "2023-12-31"))
        w = w.drop(columns=["YEAR", "DOY"]).replace(-999, np.nan)
        w["rain7"] = w.PRECTOTCORR.rolling(7).sum()
        w["rain30"] = w.PRECTOTCORR.rolling(30).sum()
        w["heat7"] = w.T2M_MAX.rolling(7).mean()
        w["rh7"] = w.RH2M.rolling(7).mean()
        x = w.shift(2).loc["2010":].copy()
        assert x.notna().all().all()
        x["sin"] = np.sin(x.index.dayofyear * 2 * np.pi / 365.25)
        x["cos"] = np.cos(x.index.dayofyear * 2 * np.pi / 365.25)
        x["weekend"] = (x.index.weekday >= 5).astype(int)
        x["count"] = start[mask].dt.normalize().value_counts().reindex(x.index, fill_value=0)
        x["y"] = (x["count"] > 0).astype(int)
        x["site"] = name
        x["date"] = x.index
        x["issue_day"] = x.index - pd.Timedelta(days=1)
        x["last_weather"] = x.index - pd.Timedelta(days=2)
        x["split"] = (
            np.where(x.index.year <= 2017, "train", np.where(x.index.year <= 2019, "cal", "temporal"))
            if name not in HOLD
            else np.where(x.index.year >= 2020, "geographic", "unused")
        )
        frames.append(x)
    return pd.concat(frames, ignore_index=True)


def calibrate(z, y):
    def loss(ab):
        v = ab[0] * z + ab[1]
        return (np.logaddexp(0, v) - v * y).mean()

    fit = minimize(loss, [1.0, 0.0], bounds=[(0.001, 5), (-12, 12)])
    if not fit.success:
        raise RuntimeError(fit.message)
    return fit.x.tolist()


def fit(df):
    tr = df[df.split == "train"]
    ca = df[df.split == "cal"]
    spec = {}
    for name in ("season", "logistic", "lightgbm", "xgboost"):
        fields = ["sin", "cos", "weekend"]
        if name != "season":
            fields += ["T2M_MAX", "RH2M", "WS10M", "PRECTOTCORR", "rain7", "rain30", "heat7", "rh7"]
        x = tr[fields].to_numpy()
        v = ca[fields].to_numpy()
        y = tr.y.to_numpy()
        m = dict(fields=fields)
        if name == "lightgbm":
            b = lgb.train(
                dict(
                    objective="binary",
                    learning_rate=0.05,
                    num_leaves=8,
                    min_data_in_leaf=75,
                    lambda_l2=4,
                    seed=2026,
                    num_threads=2,
                    verbosity=-1,
                ),
                lgb.Dataset(x, label=y),
                num_boost_round=85,
            )
            z = b.predict(v, raw_score=True, num_threads=2)
            b.save_model(str(ROOT / "odf.txt"))
        elif name == "xgboost":
            b = xgb.train(
                dict(
                    objective="binary:logistic",
                    eta=0.05,
                    max_depth=3,
                    min_child_weight=8,
                    seed=2026,
                    nthread=2,
                ),
                xgb.DMatrix(x, label=y),
                num_boost_round=85,
            )
            z = b.inplace_predict(v, predict_type="margin")
            b.save_model(ROOT / "odf.ubj")
        else:
            s = StandardScaler().fit(x)
            b = LogisticRegression(C=0.3).fit(s.transform(x), y)
            beta = b.coef_[0] / s.scale_
            m.update(beta=beta.tolist(), bias=float(b.intercept_[0] - s.mean_ @ beta))
            z = v @ beta + m["bias"]
        a, c = calibrate(z, ca.y.to_numpy())
        p = expit(a * z + c)
        from sklearn.metrics import precision_recall_curve

        prec, rec, th = precision_recall_curve(ca.y, p)
        f = 2 * prec * rec / np.maximum(prec + rec, 1e-9)
        m.update(cal=[a, c], threshold=float(th[np.argmax(f[:-1])]), logloss=log_loss(ca.y, p))
        spec[name] = m
    spec["selected"] = min(spec, key=lambda k: spec[k]["logloss"])
    (ROOT / "odf.json").write_text(json.dumps(spec, indent=2))
    return spec


if __name__ == "__main__":
    t = time.time()
    df = build()
    print(df.groupby("split").agg({"y": ["size", "sum"], "count": "sum"}))
    df.to_csv(SRC / "calendar_v2.csv", index=False)
    df.groupby(["split", "site"]).agg(
        days=("y", "size"), starts=("count", "sum"), positive=("y", "sum")
    ).to_csv(OUT / "odf_manifest.csv")
    spec = fit(df)
    print(spec["selected"])
    scores = []
    rel = []
    for split in ["temporal", "geographic"]:
        d = df[df.split == split].copy()
        y = d.y.values
        for name in list(spec)[:-1]:
            p = estimate(d, name)
            raw = estimate(d, name, raw=True)
            d[name] = p
            call = p >= spec[name]["threshold"]
            ece = 0.0
            for i in range(10):
                mask = np.minimum((10 * p).astype(int), 9) == i
                if not mask.any():
                    continue
                ece += abs((p - y)[mask].sum()) / len(y)
                rel.append(
                    dict(
                        split=split,
                        model=name,
                        bin=i,
                        n=int(mask.sum()),
                        score=p[mask].mean(),
                        observed=y[mask].mean(),
                    )
                )
            scores.append(
                dict(
                    split=split,
                    model=name,
                    n=len(y),
                    prevalence=y.mean(),
                    ap=average_precision_score(y, p),
                    auc=roc_auc_score(y, p),
                    raw_brier=np.mean((raw - y) ** 2),
                    brier=np.mean((p - y) ** 2),
                    ece=ece,
                    precision=y[call].mean(),
                    recall=call[y == 1].mean(),
                    fpr=call[y == 0].mean(),
                    false_alarms=int(call[y == 0].sum()),
                )
            )
        d.to_csv(SRC / (split + ".csv"), index=False)
    print(pd.DataFrame(scores).round(4).to_string(index=False))
    pd.DataFrame(scores).to_csv(OUT / "odf_scores.csv", index=False)
    pd.DataFrame(rel).to_csv(OUT / "odf_reliability.csv", index=False)
    (OUT / "odf_sources.json").write_text(
        json.dumps(
            dict(
                seconds=time.time() - t,
                centers=CENTERS,
                urls=FILES,
                sha256={k: hashlib.sha256((SRC / (k + ".csv")).read_bytes()).hexdigest() for k in FILES},
            ),
            indent=2,
        )
    )
