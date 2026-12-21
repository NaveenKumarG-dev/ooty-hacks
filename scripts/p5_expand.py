"""Resumable 2014-only training shard. Read only completed, CRC-checked members."""

from pathlib import Path
import hashlib, io, json, re, zipfile, time
import numpy as np
import pandas as pd
import rasterio
from fireline.data.adapters.base import AdapterConfig
from fireline.data.adapters.pyrostack import PyroStackAdapter
from fireline.data.feature_registry import FeatureRegistry
from fireline.predictive.forecast import from_canonical
from fireline.predictive.inputs import features, simulate, overlap
from scripts.build_phase3 import anchors

ROOT = Path("artifacts/phase5")
RAW = ROOT / "2014.prefix"
DATA = ROOT / "windows"
OUT = Path("reports/phase_5")
URL = "https://zenodo.org/records/20434804/files/fires_2014.zip?download=1"
SIZE = 1164380710
LIMIT = 80


def eligible():
    d = pd.read_csv("datasets/PyroStack/manifest.csv")
    return set(
        d[(d.Year == 2014) & (d.Incid_Type == "Wildfire") & ~d.Event_ID.str.startswith("AK")].Event_ID
    )


def selected():
    allowed = eligible()
    tail = (ROOT / "tail.bin").read_bytes()
    assert len(tail) == 1380710
    with zipfile.ZipFile(io.BytesIO(tail)) as index:
        groups = {}
        for m in index.infolist():
            seg = m.filename.split("/")
            if len(seg) < 3 or seg[0] != "cubes" or seg[1] not in allowed:
                continue
            if not re.fullmatch(r"cubes/[A-Z]{2}\d+2014\d{4}/[\w./-]+", m.filename) or ".." in m.filename:
                raise ValueError(m.filename)
            m.header_offset += SIZE - len(tail)
            if m._end_offset is not None:
                m._end_offset += SIZE - len(tail)
            groups.setdefault(seg[1], []).append(m)
        if len(groups) != 207:
            raise ValueError("Unexpected index")
        return list(groups.items())[:LIMIT]


def process(eid, members):
    folder = ROOT / "cubes" / eid
    check = DATA / (eid + ".json")
    if check.exists():
        result = json.loads(check.read_text())
        if all(
            hashlib.sha256((DATA / (r["tile"] + ".npz")).read_bytes()).hexdigest() == r["sha256"]
            for r in result
            if (DATA / (r["tile"] + ".npz")).exists()
        ) and all((DATA / (r["tile"] + ".npz")).exists() for r in result):
            return result
    if RAW.stat().st_size < max(m._end_offset for m in members):
        return []
    with zipfile.ZipFile(io.BytesIO((ROOT / "tail.bin").read_bytes())) as idx, RAW.open("rb") as fd:
        # ZipExtFile checks each entry CRC, including when the remote archive is incomplete.
        idx.fp = fd
        for m in members:
            if m.is_dir():
                continue
            dest = ROOT / m.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(idx.read(m))
        idx.fp = None
    adapter = PyroStackAdapter(
        AdapterConfig.load(Path("configs/adapters/pyrostack.yaml")), FeatureRegistry.load()
    )

    def load(anchor=None):
        return adapter.load_sample(
            source=folder,
            year=2014,
            region="CONUS",
            initial_pixel=anchor,
            max_weather_steps=110,
            max_fire_steps=5,
        )

    first = load()
    with rasterio.open(folder / "fire_spread/farea.tif") as f:
        tr = f.transform
        assert f.crs.to_epsg() == 5070 and (tr.a, tr.e, tr.b, tr.d) == (300, -300, 0, 0)
        raw = f.read(range(1, len(first.metadata.fire_timestamps_utc) + 1), masked=True)
        seed = raw[0].filled(0) > 0
        xs, ys = f.xy(*np.where(seed))
        picks = anchors(seed, xs, ys, first.metadata.spatial.bounds)
    params = json.loads(Path("reports/phase_3/training.json").read_text())["config"]["physics"]
    rows = []
    for j, anchor in enumerate(picks):
        sample = first if anchor is None else load(anchor)
        meta = sample.metadata
        left, _, _, top = meta.spatial.bounds
        iy, wy = overlap(-tr.f + 300 * np.arange(raw.shape[1]), 300, -top)
        ix, wx = overlap(tr.c + 300 * np.arange(raw.shape[2]), 300, left)
        native = raw[:, iy][:, :, ix]
        truth = native.filled(0) > 0
        valid = ~np.ma.getmaskarray(native)
        ft = pd.to_datetime(meta.fire_timestamps_utc, utc=True)
        if len(ft) < 2 or not (ft.diff()[1:] == pd.Timedelta(hours=12)).all():
            raise ValueError("Missing regular 12h followup: " + str(list(ft)))
        sc, w, frp = from_canonical(sample, ft[0])
        arr = simulate(sc, [w], params, (len(ft) - 1) * 12)
        tile = f"{eid}_{j}"
        i = meta.fire_channels.index("fire_area")
        mask = sample.fire_valid_mask[:, i]
        path = DATA / (tile + ".npz")
        np.savez_compressed(
            path,
            x=np.stack([features(sc, w, frp, arr, k * 12) for k in range(1, len(ft))]),
            area=(sample.fire_data[:, i] > 0) & mask,
            mask=mask,
            truth=truth,
            valid=valid,
            wx=wx,
            wy=wy,
        )
        rows.append(
            dict(
                event_id=eid,
                tile=tile,
                year=2014,
                split="train",
                issue=str(ft[0]),
                samples=len(ft) - 1,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
        )
    check.write_text(json.dumps(rows))
    return rows


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    DATA.mkdir(exist_ok=True)
    start = time.time()
    with ProcessPoolExecutor(3) as pool:
        jobs = [(k, pool.submit(process, k, m)) for k, m in selected()]
        rows = []
        errors = []
        for k, future in jobs:
            try:
                rows.extend(future.result())
            except Exception as exc:
                errors.append([k, str(exc)])
    pd.DataFrame(rows).to_csv(OUT / "expanded.csv", index=False)
    print(len(rows), len(errors), errors[:2], time.time() - start)
    (OUT / "expansion.json").write_text(
        json.dumps(
            dict(
                url=URL,
                size=SIZE,
                limit=LIMIT,
                errors=errors,
                seconds=time.time() - start,
                index_sha256=hashlib.sha256((ROOT / "tail.bin").read_bytes()).hexdigest(),
            ),
            indent=2,
        )
    )
