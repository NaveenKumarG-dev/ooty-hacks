"""Static topological diagnostic and one-step numerical audit. No policy changes."""

import numpy as np, pandas as pd, time
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow
from scripts.p5_physics import load, PARAM
from fireline.predictive.inputs import engines
from fireline.react.environment import WildfireSimEnv
from scripts.p51_stats import OUT
from fireline.react.models import NEIGHBORS_16


def line_bound(open_cells, seed):
    """Minimum unburned vertex separator for cardinal paths to an open outer rim."""
    if open_cells.shape != seed.shape or np.any(open_cells & seed):
        raise ValueError("Invalid vertex sets")
    n = seed.size
    source, sink, inf = 2 * n, 2 * n + 1, n + 1
    h, w = seed.shape
    rim = np.ones_like(seed)
    rim[1:-1, 1:-1] = False
    if (rim & seed).any():
        return None
    ids = np.arange(n).reshape(h, w)
    rows = []
    cols = []
    values = []

    def add(u, v, c):
        rows.extend(u)
        cols.extend(v)
        values.extend(np.broadcast_to(c, len(u)))

    ids0 = ids[open_cells | seed]
    add(ids0, ids0 + n, np.where(seed.flat[ids0], inf, 1))
    add(np.full(seed.sum(), source), ids[seed], inf)
    add(ids[rim & open_cells] + n, np.full((rim & open_cells).sum(), sink), inf)
    for a, b in [(ids[:, :-1], ids[:, 1:]), (ids[:-1], ids[1:])]:
        ok = (open_cells | seed).ravel()
        select = ok[a] & ok[b]
        add(a[select] + n, b[select], inf)
        add(b[select] + n, a[select], inf)
    graph = csr_matrix((values, (rows, cols)), shape=(2 * n + 2, 2 * n + 2), dtype=np.int32)
    return maximum_flow(graph, source, sink).flow_value


def probe(tile):
    sc, w, _ = load(tile)
    env = WildfireSimEnv(sc, engines(PARAM)[1], seed=2026)
    active = env.state == 1
    bound = line_bound(env.state == 0, active)
    for _ in range(144):
        env.step(w)
    old = env.cell_progress.copy()
    k, r, c = np.where(old > 0)
    dr, dc = np.array(NEIGHBORS_16, dtype=float)[k, :2].astype(int).T
    y, x = r + dr, c + dc
    assert ((y >= 0) & (y < 64) & (x >= 0) & (x < 64)).all()
    live = env.state[y, x] == 0
    spent = live & (env.state[r, c] != 1)
    env.step(w)
    moved = (env.cell_progress[k, r, c] > old[k, r, c]) | (env.state[y, x] != 0)
    return dict(
        case=tile,
        active_initial=active.sum(),
        cut=bound,
        pending24=live.sum(),
        spent24=spent.sum(),
        advanced=(moved & live).sum(),
        spent_advanced=(moved & spent).sum(),
    )


if __name__ == "__main__":
    t = time.perf_counter()
    data = pd.read_csv(OUT / "dispatch.csv").query("source=='held' and arm=='none' and h==24")
    frame = pd.DataFrame([probe(tile) for tile in data["case"]])
    np.testing.assert_array_equal(frame.pending24, data.pending)
    frame.to_csv(OUT / "edges.csv", index=False)
    print(frame.drop(columns="case").agg(["count", "min", "median", "max", "sum"]).to_string())
    print(
        "above 24 / 28", int((frame.cut > 24).sum()), int((frame.cut > 28).sum()), time.perf_counter() - t
    )
