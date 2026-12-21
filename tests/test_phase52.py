"""Regression tests for isolated Phase 5.2 experiments."""

import numpy as np
import pandas as pd
import pytest
import torch
from fireline.research.spread import transform, inverse, rank_cut, deficit, context
from scripts.p52_data import manifest, distances, path_for
from scripts.p52_fit import projected
from fireline.predictive.inputs import project


@pytest.mark.parametrize("k", range(4))
@pytest.mark.parametrize("flip", [True, False])
def test_cartesian_symmetry(k, flip):
    x = torch.zeros((1, 29, 4, 4))
    x[:, 0, 1, 2] = 1
    x[:, 12, 1, 2] = 1
    x[:, 5, 1, 2] = -2
    y = transform(x, k, flip)
    assert torch.equal(inverse(y[:, 0], k, flip), x[:, 0])
    east, north = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
    assert y[:, 12].sum() == (-east if flip else east)
    assert y[:, 13].sum() == north
    assert y[:, 4].sum() == (-1 if flip else 1) * 2 * north
    assert y[:, 5].sum() == -2 * east
    assert x[:, 12].sum() == 1


def test_projection_and_differentiation():
    z = torch.zeros(1, 3, 3, requires_grad=True)
    seed = torch.zeros_like(z)
    seed[0, 0, 0] = 1
    w = torch.full((1, 1, 3), 1 / 3)
    p = projected(z, seed, w, w)
    q = project((0.5 * (1 - seed[0])).numpy(), w[0].numpy(), w[0].numpy())
    assert p.item() == pytest.approx(q.item())
    p.sum().backward()
    assert z.grad[0, 0, 0] == 0 and z.grad[0, 1, 1] > 0


def test_rank_against_all_subsets():
    p = np.array([0.6, 0.4, 0.4, 0.15, 0.03])

    def j(m):
        return p[m].sum() / (m.sum() + p[~m].sum())

    import itertools

    assert j(p >= rank_cut(p)) == pytest.approx(
        max(j(np.array(x)) for x in itertools.product([False, True], repeat=len(p)))
    )
    assert rank_cut(np.zeros_like(p)) == 1


def test_no_cross_fold_neighbors():
    a = manifest(True).query("h==12")
    assert a.groupby("event_id").fold.nunique().max() == 1
    fold = a.fold.to_numpy()
    assert distances(a)[fold[:, None] != fold[None, :]].min() >= 10000


def test_time_and_input_lock():
    with pytest.raises(ValueError):
        path_for("TX11020240731_0", 2024)
    with pytest.raises(ValueError):
        path_for("../20230101_0", 2023)
    t = pd.Timestamp("2019-01-01T14:00Z")
    d = pd.DataFrame([[20.0, 10.0]] * 7, index=pd.date_range(end=t, periods=7, freq="h"))
    v = np.zeros((64, 64), bool)
    assert deficit(20.0, 10.0) == pytest.approx(1.110, abs=0.002)
    assert context(t, 5, v, v, d).shape == (6, 64, 64)
    with pytest.raises(ValueError):
        context(t - pd.Timedelta(hours=1), 5, v, v, d)
    with pytest.raises(ValueError):
        deficit(-999, 10)
