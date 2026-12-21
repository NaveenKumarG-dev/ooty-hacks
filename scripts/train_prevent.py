"""Independent lagged fire-day proxy experiment. Download once with --download."""

import argparse, hashlib, json, time, zipfile
from pathlib import Path
from urllib.request import urlopen
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_curve
import lightgbm as lgb
import xgboost as xgb
from fireline.predictive import FireDayProxy

URL = "https://archive.ics.uci.edu/static/public/547/algerian+forest+fires+dataset.zip"
SHA = "9a8b34893cd99a91e0d04a1220356c48dcb2a4aa9767113bd6f26ed03b71b7b8"
ARCHIVE = Path("artifacts/benchmarks/phase3_v1/uci547.zip")
ROOT = Path("artifacts/models/phase3_v1")
OUT = Path("reports/phase_3")
FIELDS = ["temp_c", "rh_pct", "wind_kmh", "rain_mm", "ffmc", "dmc"]


def dataset():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Check UCI source")
    with zipfile.ZipFile(ARCHIVE) as z:
        lines = z.read("Algerian_forest_fires_dataset_UPDATE.csv").decode().splitlines()
    groups = []
    for region, section in (("Bejaia", lines[2:124]), ("Sidi Bel Abbes", lines[127:])):
        rows = []
        for line in section:
            v = line.strip().split(",")
            day, month, year = map(int, v[:3])
            date = pd.Timestamp(year, month, day)
            # July 14 has merged DC and ISI columns. Neither enters the selected prefix or final label.
            if len(v) != 14 and not (
                region == "Sidi Bel Abbes" and date == pd.Timestamp("2012-07-14") and len(v) == 13
            ):
                raise ValueError(line)
            rows.append([date, region, *map(float, v[3:9]), {"fire": 1, "not fire": 0}[v[-1].strip()]])
        g = pd.DataFrame(rows, columns=["target", "region", *FIELDS, "label"])
        if not g.target.equals(pd.Series(pd.date_range("2012-06-01", "2012-09-30"))):
            raise ValueError("Incomplete calendar")
        g["issue_day"] = g.target.shift()
        g[FIELDS] = g[FIELDS].shift()
        g = g.iloc[1:].copy()
        g["split"] = "unused"
        if region == "Bejaia":
            g.loc[g.target <= "2012-07-20", "split"] = "train"
            g.loc[g.target.between("2012-07-22", "2012-08-20"), "split"] = "calibrate"
        g.loc[g.target >= "2012-08-22", "split"] = "temporal" if region == "Bejaia" else "transfer"
        groups.append(g)
    return pd.concat(groups, ignore_index=True)


def fit(df):
    models = {}
    tr = df.split == "train"
    ca = df.split == "calibrate"
    for kind in ("logistic", "lightgbm", "xgboost", "logistic_weather"):
        fields = FIELDS[:4] if kind.endswith("weather") else FIELDS
        name = "prevent_" + kind if kind in ("xgboost", "lightgbm") else kind
        cfg = dict(features=fields, kind=kind.split("_")[0])
        x = df.loc[tr, fields].to_numpy()
        y = df.loc[tr, "label"]
        v = df.loc[ca, fields].to_numpy()
        if kind.startswith("logistic"):
            s = StandardScaler().fit(x)
            m = LogisticRegression(C=0.2).fit(s.transform(x), y)
            beta = m.coef_[0] / s.scale_
            cfg.update(
                beta=beta.tolist(),
                intercept=float(m.intercept_[0] - beta @ s.mean_),
                parameters=len(fields) + 1,
            )
            z = m.decision_function(s.transform(v))
        elif kind == "lightgbm":
            m = lgb.train(
                dict(
                    objective="binary",
                    learning_rate=0.06,
                    num_leaves=4,
                    max_depth=2,
                    min_data_in_leaf=6,
                    seed=2026,
                    num_threads=2,
                    verbosity=-1,
                    deterministic=True,
                    force_col_wise=True,
                ),
                lgb.Dataset(x, label=y),
                num_boost_round=32,
            )
            cfg.update(leaves=sum(t["num_leaves"] for t in m.dump_model()["tree_info"]))
            m.save_model(str(ROOT / (name + ".txt")))
            z = m.predict(v, raw_score=True, num_threads=2)
        else:
            m = xgb.train(
                dict(
                    objective="binary:logistic",
                    eta=0.06,
                    max_depth=2,
                    min_child_weight=1.5,
                    seed=2026,
                    nthread=2,
                ),
                xgb.DMatrix(x, label=y),
                num_boost_round=32,
            )
            cfg.update(leaves=sum(t.count("leaf=") for t in m.get_dump()))
            m.save_model(ROOT / (name + ".ubj"))
            z = m.inplace_predict(v, predict_type="margin")
        cal = LogisticRegression(C=1).fit(z[:, None], df.loc[ca, "label"])
        cfg["cal"] = [float(cal.coef_[0, 0]), float(cal.intercept_[0])]
        models[name] = cfg
    manifest = dict(
        target="uci547_next_day_fire_label",
        models=models,
        source=URL,
        sha256=SHA,
        credit="F. Abid, Algerian Forest Fires, UCI, 2019, doi:10.24432/C5KW4N, CC BY 4.0",
    )
    (ROOT / "prevent.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def evaluate(df, manifest):
    scores = []
    fig, axes = plt.subplots(2, 2, figsize=(10, 8), layout="constrained")
    predictions = []
    for (pr, rel), split in zip(axes, ["temporal", "transfer"]):
        g = df[df.split == split].copy()
        y = g.label.to_numpy()
        for name in [*manifest["models"], "climatology"]:
            if name == "climatology":
                raw = p = np.full(len(y), df[df.split == "calibrate"].label.mean())
            else:
                model = FireDayProxy(ROOT, name)
                raw = model.score(g, calibrated=False)
                p = model.score(g)
            g[name] = p
            precision, recall, _ = precision_recall_curve(y, p)
            label = name.removeprefix("prevent_")
            pr.step(recall, precision, where="post", label=label)
            bins = np.minimum((5 * p).astype(int), 4)
            pts = [(p[bins == i].mean(), y[bins == i].mean(), sum(bins == i)) for i in np.unique(bins)]
            rel.plot(*np.array(pts).T[:2], marker="o", label=label)
            scores.append(
                dict(
                    split=split,
                    model=label,
                    n=len(y),
                    positives=y.sum(),
                    ap=average_precision_score(y, p),
                    auc=roc_auc_score(y, p),
                    ap_raw=average_precision_score(y, raw),
                    auc_raw=roc_auc_score(y, raw),
                    brier_raw=np.mean((y - raw) ** 2),
                    brier=np.mean((y - p) ** 2),
                    ece5=sum(abs(a - b) * c for a, b, c in pts) / len(y),
                )
            )
        predictions.append(g)
        pr.set(xlabel="Recall", ylabel="Precision", title=g.region.iloc[0] + " / " + split)
        pr.axhline(y.mean(), ls=":", color="gray")
        rel.set(xlabel="Mean fire-day score", ylabel="Label frequency", title="Reliability, five bins")
        rel.plot([0, 1], [0, 1], ls=":", color="gray")
        for ax in (pr, rel):
            ax.set(xlim=(-0.02, 1.02), ylim=(-0.02, 1.02))
            ax.grid(alpha=0.15)
    axes[0, 1].legend(fontsize=8, loc="upper left")
    fig.suptitle("Next-day fire label   /   22 Aug – 30 Sep 2012   /   no ignition endpoint")
    fig.savefig(OUT / "prevent_curves.png", dpi=145)
    pd.concat(predictions).to_csv(OUT / "prevent_predictions.csv", index=False)
    pd.DataFrame(scores).to_csv(OUT / "prevent_scores.csv", index=False)
    print(pd.DataFrame(scores).round(3).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    if parser.parse_args().download and not ARCHIVE.exists():
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(URL, timeout=30) as response:
            data = response.read(50000)
        if hashlib.sha256(data).hexdigest() != SHA:
            raise ValueError("Unexpected UCI content")
        ARCHIVE.write_bytes(data)
    for folder in (ROOT, OUT):
        folder.mkdir(parents=True, exist_ok=True)
    df = dataset()
    df.to_csv(OUT / "prevent_manifest.csv", index=False)
    print(df.groupby(["region", "split"]).label.agg(["count", "sum"]))
    start = time.perf_counter()
    manifest = fit(df)
    print("Fit seconds", time.perf_counter() - start)
    evaluate(df, manifest)
