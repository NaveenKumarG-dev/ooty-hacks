"""Follow-up. Emergency and primary budgets enter the acceptance screen too."""

from concurrent.futures import ProcessPoolExecutor
import hashlib, time
import numpy as np, pandas as pd, torch
from scripts.p52_control import panel, manifest, separation, distances, make, Predictor, ROOT, OUT
from scripts.p51_heads import observed, weather
from scripts.p52_stats import KEYS, means, paired
from fireline.research.portfolio import allocate
from fireline.selection.dispatch import passive
from fireline.selection.offline import dispatch


def panels():
    d = manifest(False).query("h==12").reset_index(drop=True)
    sep = separation()
    known = panel()
    dist = distances(d)
    # Reconstruct the IDs touched by the discarded index-misaligned pilot solely for exclusion.
    old = d.index[d.tile.isin(known.query("panel=='legacy'").tile)].tolist()
    eligible = d[
        ~d.event_id.isin(d.iloc[old].event_id) & (sep.nearest_m.reindex(d.index).fillna(-1) >= 10000)
    ].copy()
    eligible["key"] = eligible.tile.map(lambda t: hashlib.sha256(("phase52" + t).encode()).hexdigest())
    eligible = eligible.sort_values("key").drop_duplicates("event_id")
    eligible["order"] = eligible.groupby("region").cumcount()
    for i in eligible.sort_values(["order", "key"]).index:
        if dist[i, old].min() >= 10000:
            old.append(i)
            if len(old) == 55:
                break
    prior = set(known.event_id) | set(d.iloc[old].event_id)
    sep = sep.set_index("tile").loc[d.tile].reset_index()
    ids = d.index[d.event_id.isin(prior)].tolist()
    fresh = d[(~d.event_id.isin(prior)) & (sep.nearest_m >= 10000)].copy()
    fresh["key"] = fresh.tile.map(lambda t: hashlib.sha256(("budget52" + t).encode()).hexdigest())
    take = []
    for i in fresh.sort_values("key").drop_duplicates("event_id").index:
        if dist[i, ids + take].min() >= 10000:
            take.append(i)
        if len(take) == 24:
            break
    assert len(take) == 24
    a = d.loc[take, known.columns.drop("panel")].assign(panel="confirmation")
    assert not set(a.event_id) & prior
    return pd.concat([known, a], ignore_index=True)


def run(arg):
    tile, group = arg
    torch.set_num_threads(1)
    case = make(tile, Predictor(ROOT))
    rows = []
    for update in ([False, True] if group == "reserve" else [False]):
        for name in (["both", "none", "constrained"] if group == "confirmation" else ["constrained"]):
            s = dispatch(case, name) if name != "constrained" else allocate(case, name)
            wx = case.weather[0]
            for i in range(72):
                if update and i == 36:
                    inc, *_ = observed(tile, 0)
                    wx = weather(inc, inc["fire_ts"][0] + pd.Timedelta(hours=6))
                s.step(wx)
            for h in [12, 24]:
                if h == 24:
                    for _ in range(72):
                        passive(s, wx)
                m = s.metrics()
                rows.append(
                    dict(
                        model=name,
                        tile=tile,
                        h=h,
                        event_id=tile.split("_")[0],
                        panel="update" if update else group,
                        observed_min=m["contain_min"] or h * 60,
                        choice=" ".join(f"{i}-{k}" for i, k in getattr(s, "choices", ())),
                        **m,
                    )
                )
    return rows


if __name__ == "__main__":
    start = time.perf_counter()
    a = panels()
    a.to_csv(OUT / "constraints_panel.csv", index=False)
    with ProcessPoolExecutor(3) as pool:
        runs = list(pool.map(run, zip(a.tile, a.panel)))
    d = pd.DataFrame(sum(runs, []))
    prev = pd.concat([pd.read_csv(OUT / (k + ".csv")) for k in ["control", "stress"]])
    d = pd.concat([d, prev.query("model in ['none','both'] and panel!='fixture'")], ignore_index=True)
    d["avoided"] = (
        d.groupby(["tile", "h", "panel"]).burned_km2.transform(
            lambda s: s[d.model.loc[s.index] == "none"].item()
        )
        - d.burned_km2
    )
    d.to_csv(OUT / "constrained.csv", index=False)
    stats = []
    pairs = []
    for group, g in [*d.groupby("panel"), ("constant", d[d.panel != "update"])]:
        for h, b in g.groupby("h"):
            stats.append(means(b, KEYS).assign(panel=group, h=h))
            pairs.append(paired(b, KEYS, ["both"]).assign(panel=group, h=h))
    result = pd.concat(pairs)
    result.to_csv(OUT / "constrained_pairs.csv", index=False)
    pd.concat(stats).to_csv(OUT / "constrained_scores.csv", index=False)
    print(result.query("model=='constrained' and metric=='avoided'").round(6).to_string(index=False))
    print(time.perf_counter() - start)
