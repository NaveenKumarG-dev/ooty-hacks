"""Small, matched 12 h benchmark. Diagnostic replay is deliberately separate."""

from dataclasses import replace
import time, hashlib, json
import numpy as np, pandas as pd, torch
from fireline.selection.forcing import Sequence, forecast
from fireline.react.benchmark import grid_north_offset
from fireline.predictive.inputs import simulate, features
from scripts.p51_heads import OUT, BASE, V1, observed, weather, Predictor
from scripts.p51_archive import RUNS, BASE as CACHE
from scripts.p51_score import score


def extract():
    from pyproj import Transformer
    import rasterio

    full = (
        pd.read_csv("reports/phase_3/samples.csv")
        .query("year==2023 and cohort=='wildfire_only' and h==12")
        .drop_duplicates("event_id")
    )
    records = []
    provenance = []
    for cycle, steps in RUNS.items():
        t = pd.to_datetime(cycle, format="%Y%m%d%H", utc=True)
        issue = t + pd.Timedelta(hours=9 if cycle == "2023081600" else 7)
        d = full[pd.to_datetime(full.issue, utc=True) == issue]
        assert len(d) == 5
        for h in steps:
            stem = CACHE / f"{cycle}-{h}"
            meta = json.loads(stem.with_suffix(".json").read_text())
            assert hashlib.sha256(stem.with_suffix(".grib").read_bytes()).hexdigest() == meta["sha256"]
            provenance.append(meta)
            valid = t + pd.Timedelta(hours=h)
            assert pd.Timestamp(meta["available"]) <= issue
            with rasterio.open(stem.with_suffix(".grib")) as ds:
                assert [ds.tags(i)["GRIB_ELEMENT"] for i in range(1, 5)] == ["TMP", "RH", "UGRD", "VGRD"]
                assert ds.tags(5)["GRIB_ELEMENT"].startswith("APCP")
                for i in range(1, 6):
                    assert int(ds.tags(i)["GRIB_REF_TIME"]) == int(t.timestamp())
                    assert int(ds.tags(i)["GRIB_VALID_TIME"]) == int(valid.timestamp())
                for r in d.itertuples():
                    lon, lat = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True).transform(
                        r.left + 3200, r.top - 3200
                    )
                    temp, rh, u, v, rain = next(ds.sample([(lon, lat)]))
                    records.append(
                        dict(
                            tile=r.tile,
                            init=t,
                            issue=issue,
                            available=meta["available"],
                            valid=valid,
                            lon=lon,
                            lat=lat,
                            t2=temp,
                            rh2=rh,
                            u10=u,
                            v10=v,
                            rain=rain,
                            period=meta["fields"][-1].split(":")[5],
                        )
                    )
    pd.DataFrame(records).to_csv(OUT / "gfs.csv", index=False)
    (OUT / "gfs_sources.json").write_text(json.dumps(provenance, indent=2))


def sequence(g, wx, sp):
    issue = pd.Timestamp(g.issue.iloc[0])
    hours = pd.date_range(issue, periods=12, freq="h")
    states = []
    offset = grid_north_offset(sp["bounds"], sp["crs"])
    for t in hours:
        r = g[pd.to_datetime(g.valid, utc=True) <= t].iloc[-1]
        if t - pd.Timestamp(r.valid) >= pd.Timedelta(hours=3):
            raise ValueError("No usable forecast lead")
        states.append(
            replace(
                wx,
                wind_speed_ms=np.full((64, 64), np.hypot(r.u10, r.v10)),
                wind_dir_from_deg=np.full(
                    (64, 64), (np.degrees(np.arctan2(-r.u10, -r.v10)) + offset) % 360
                ),
            )
        )
    return Sequence(
        g.init.iloc[0],
        pd.to_datetime(g.available, utc=True).max(),
        tuple(hours),
        tuple(states),
        "NOAA GFS 1 degree 10m wind",
    )


if __name__ == "__main__":
    import sys

    start = time.perf_counter()
    if "--extract" in sys.argv:
        extract()
    model = Predictor(BASE)
    rows = []
    torch.set_num_threads(2)
    for tile, g in pd.read_csv(OUT / "gfs.csv").groupby("tile"):
        inc, wx, frp, meta = observed(tile, 0)
        issue = inc["fire_ts"][0]
        assert issue == pd.Timestamp(g.issue.iloc[0])
        sc = inc["scenario"]
        s = sequence(g.sort_values("valid"), wx, meta["spatial"])
        past = model.predict(sc, wx, frp, 12)
        archive = forecast(model, sc, wx, frp, s, issue)
        # Only here do we access future historical data. Never pass replay to the forecast API.
        obs = [weather(inc, t) for t in s.valid]
        a = simulate(sc, obs, model.config["physics"], 12)
        x = features(sc, wx, frp, a, 12)[None]
        replay = model.result(x, model.probabilities(x))
        with np.load(V1 / (tile + ".npz")) as f:
            native = [(slice(0, 1), f["truth"][:2], f["valid"][:2], f["wy"], f["wx"])]
        d = pd.DataFrame([dict(tile=tile, event_id=tile.split("_")[0], h=12)])
        for name, p, series in [
            ("persistence", past, [wx] * 12),
            ("gfs", archive, s.states),
            ("diagnostic", replay, obs),
        ]:
            r = score(name, (d, x, None, None, native), p.new_burn_probability, p.new_burn_mask)[0][0]
            r["wind_mae"] = np.mean(
                [np.abs(w.wind_speed_ms - ref.wind_speed_ms).mean() for w, ref in zip(series, obs)]
            )
            r["prob_shift"] = np.abs(p.new_burn_probability - past.new_burn_probability).mean()
            rows.append(r)
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "weather.csv", index=False)
    print(frame.groupby("model").mean(numeric_only=True).round(6).to_string(), time.perf_counter() - start)
