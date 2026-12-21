import numpy as np
import pytest

from fireline.predictive.inputs import features,overlap,project,CHANNELS
from scripts.build_phase3 import anchors,validate
from test_react_physics import _make_uniform_scenario,_make_uniform_weather


def test_locked_and_mismatched_id():
    for eid in ["CA12320240101","../CA12320190309","CA12320230101"]:
        with pytest.raises(ValueError):
            validate(dict(year=2019,split="train",cohort="wildfire_only",event_id=eid))


def test_native_subpixel_geometry():
    keep,m=overlap(np.array([-100.,50.,350.,6300.]),300,0)
    assert keep.tolist()==[1,2]
    assert np.allclose(m.sum(1),1)
    # A 50 m x 50 m corner in a 300 m x 300 m cell.
    a=np.zeros((64,64))
    a[0,0]=1
    assert project(a,m,m)[0,0]==pytest.approx(1/36)
    assert project(a,m,m)[0,1]==0


def test_components_band_one():
    fire=np.eye(3,dtype=bool)
    fire[1,1]=False
    assert anchors(fire,np.array([0,20]),np.array([0,20]),(5,5,15,15))==[(0,0),(2,2)]


def test_prior_right_censoring():
    t=np.full((3,64,64),np.inf)
    s=_make_uniform_scenario()
    w=_make_uniform_weather()
    a=features(s,w,np.zeros((64,64)),t,12)
    t[:]=721
    b=features(s,w,np.zeros((64,64)),t,12)
    np.testing.assert_array_equal(a,b)
    assert a.shape==(len(CHANNELS),64,64)
    assert np.isfinite(a).all()
