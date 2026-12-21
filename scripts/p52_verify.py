"""Read-only replay of archive predictions, dispatch and paired reporting from disk."""

from concurrent.futures import ProcessPoolExecutor
import json
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from fireline.research.spread import Spread
from fireline.predictive.inputs import project
from scripts.p51_heads import observed
from scripts.p52_release import ARCHIVE, OUT, SPEC, read, verify, digest
from scripts.p52_data import manifest, additional, V1
from scripts.p52_constraints import run
from scripts.p52_stats import KEYS, METRICS, cluster_interval
from scripts.p52_calendar import SRC
from fireline.research.calendar import probability, record
from scripts.p52_release import example_weather


def spread(root):
    networks = {k: Spread(root / "phase52_v4", name=k, rule="rank") for k in ["native", "context"]}
    data = pd.read_csv(OUT / "progression.csv").set_index(["tile", "model", "h"])
    n = diff = 0
    tol = 0
    for row in manifest(False).query("h==12").itertuples():
        inc, wx, frp, _ = observed(row.tile, 0)
        extra = additional(row)
        with np.load(V1 / (row.tile + ".npz")) as z:
            y, v, wy, wx0 = [z[k] for k in ("truth", "valid", "wy", "wx")]
        for mode, net in networks.items():
            if mode == "context" and not np.isfinite(extra).all():
                net = networks["native"]
            p = net.predict(inc["scenario"], wx, frp, extra=extra)
            masks = (project(p.cumulative_mask, wy, wx0) >= 0.5) | y[0]
            q = project(p.new_burn_probability, wy, wx0)
            for i in range(1, len(y)):
                old = data.loc[(row.tile, mode + "_rank", 12 * i)]
                ok = v[0] & v[i]
                free = ok & ~y[0]
                a = masks[i - 1]
                n += 1
                diff += int(
                    (a & free).sum() != old.proposed
                    or not np.isclose(old.iou, (a & ok & y[i]).sum() / max(1, ((a | y[i]) & ok).sum()))
                )
                if free.any():
                    tol = max(tol, abs(np.mean((q[i - 1][free] - y[i][free]) ** 2) - old.brier))
    print("CPU archive vs GPU, rows / native count or IoU discrepancies / max Brier drift", n, diff, tol)
    assert n == 1268 and diff == 0 and tol < 1e-5


def intervals(d, table):
    for row in table.itertuples():
        a = d[d.model == row.model].set_index(["event_id", "tile", "h"])[row.metric]
        b = d[d.model == row.ref].set_index(["event_id", "tile", "h"])[row.metric]
        v = (a - b).dropna().groupby(level=0).mean().to_numpy()
        assert row.n == len(v)
        if not len(v):
            continue
        values = v[np.random.default_rng(2026).integers(len(v), size=(5000, len(v)))].mean(1)
        np.testing.assert_allclose(
            [row.delta, row.lo, row.hi], [v.mean(), *np.percentile(values, [2.5, 97.5])], atol=1e-9
        )
    print("Verified paired estimates and intervals", len(table))


def control():
    d = pd.read_csv(OUT / "constrained.csv")
    g = d.query("panel=='confirmation'")
    with ProcessPoolExecutor(3) as pool:
        blocks = list(pool.map(run, [(k, "confirmation") for k in sorted(g.tile.unique())]))
    a = pd.DataFrame(sum(blocks, []))
    index = ["tile", "model", "h"]
    keys = [k for k in KEYS if k not in ["planner_s", "avoided"]]
    np.testing.assert_allclose(
        g.set_index(index).sort_index()[keys], a.set_index(index).sort_index()[keys], atol=1e-8
    )
    print(
        "Repeated runs, 24 confirmation tiles x 3 policies x 2 endpoints",
        len(a),
        "matched metrics",
        len(keys),
    )
    for panel, t in (
        pd.read_csv(OUT / "constrained_pairs.csv").query("model=='constrained'").groupby("panel")
    ):
        p = d[d.panel != "update"] if panel == "constant" else d[d.panel == panel]
        for h, s in t.groupby("h"):
            intervals(p[p.h == h], s)
    geo = pd.read_csv(OUT / "geography.csv")
    x = d.query("panel!='update'").merge(geo[["tile", "cluster"]], on="tile", validate="many_to_one")
    for h, g in x.groupby("h"):
        print(
            "Spatial groups, additional avoided area",
            h,
            cluster_interval(g, "constrained", "both", "avoided"),
        )


if __name__ == "__main__":
    torch.set_num_threads(2)
    assert digest(ARCHIVE.read_bytes()) == read(OUT / "release.json")["sha256"]
    assert digest(SRC.read_bytes()) == read(OUT / "calendar_fit.json")["source_sha256"]
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(tmp)
        root = Path(tmp)
        spec = read(root / SPEC)
        assert spec == read(OUT / SPEC) and verify(root, spec) and spec["locked_test_authorized"] is False
        print("Verified archive and calendar source")
        day, w = example_weather()
        study = record("roseburg", day, w, root)
        row = pd.read_csv(SRC, parse_dates=["date"]).query("date==@day and site=='roseburg'")
        np.testing.assert_allclose(
            study["recorded_start_probability"],
            probability(row, read(root / "phase52_v4/calendar.json")).item(),
            atol=1e-10,
        )
        print("Verified daily weather feature reconstruction")
        spread(root)
    intervals(
        pd.concat([pd.read_csv("reports/phase_5_1/initial.csv"), pd.read_csv(OUT / "progression.csv")]),
        pd.read_csv(OUT / "paired.csv").query("panel=='all' and ref=='v1' and h==0"),
    )
    control()
