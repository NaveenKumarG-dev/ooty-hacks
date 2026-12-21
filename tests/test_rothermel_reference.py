"""Published example plus independent scalar sums over SAV classes."""
from math import exp, sqrt

import numpy as np
import pytest

from fireline.react.fuel_models import FBFM40_TABLE, build_fuel_arrays
from fireline.react.rothermel import RothermelParams, compute_rothermel_field


def field(code, wind=0, moist=6, herb=75, woody=80, **params):
    a = np.ones((1,1))
    f, mask, _ = build_fuel_arrays(a*code)
    return compute_rothermel_field(f, mask, 0*a, 0*a, wind*a, 270*a, moist*a,
                                   (moist+2)*a, (moist+4)*a, herb*a, woody*a,
                                   params=RothermelParams(**params))


def test_andrews_2018_figure46_and_finney_ellipse():
    # GR1. 9 mph at midflame, measured at 20 ft with assumed WAF 0.4.
    u = 9*.44704
    f = field(101, u/.4, 8, 100)
    limited = field(101, u/.4, 8, 100, apply_wind_limit=True)
    assert f.ros_head_ms.item()*60/.3048 == pytest.approx(8.2, abs=.05)
    assert limited.ros_head_ms.item()*60/.3048 == pytest.approx(.7, abs=.05)
    assert .9*f.reaction_intensity.item()/88 == pytest.approx(1.6, abs=.05)
    lb = .936*exp(.2566*u)+.461*exp(-.1548*u)-.397
    assert f.lb_ratio.item() == pytest.approx(lb)
    e = sqrt(1-lb**-2)
    assert f.eccentricity.item() == pytest.approx(e)
    assert f.ros_backing_ms.item()/f.ros_head_ms.item() == pytest.approx((1-e)/(1+e))
    assert field(101).lb_ratio.item() == 1
    assert field(101, 50).lb_ratio.item() == 8
    assert field(101, 4, waf_scale=0).lb_ratio.item() == 1
    assert field(101, 8, 15, 30).ros_head_ms.item() == 0


def scalar_reference(p, herb):
    cure = max(0, min(1, (120-herb)/90)) if p.is_dynamic else 0
    dead = [(p.load_1h_tac,p.sav_1h_ft,.06), (p.load_10h_tac,109,.08),
            (p.load_100h_tac,30,.10), (p.load_lh_tac*cure,p.sav_lh_ft,.06)]
    live = [(p.load_lh_tac*(1-cure),p.sav_lh_ft,herb/100), (p.load_lw_tac,p.sav_lw_ft,.8)]
    dead, live = [[(w/21.78,s,m) for w,s,m in group if w] for group in (dead,live)]
    fuels = dead+live
    area = sum(w*s for w,s,m in fuels)
    sigma = sum(w*s*s for w,s,m in fuels)/area
    density = sum(w for w,s,m in fuels)/p.depth_ft
    beta = density/32
    ratio = beta/(3.348*sigma**(-.8189))
    exponent = 133/sigma**.7913
    gamma = ratio**exponent*exp(exponent*(1-ratio))/(495/sigma**1.5+.0594)
    mx = p.mx_dead_pct/100
    fine = sum(w*exp(-138/s) for w,s,m in dead)
    moisture = sum(w*m*exp(-138/s) for w,s,m in dead)/fine
    green = sum(w*exp(-500/s) for w,s,m in live)
    mlx = max(mx, 2.9*fine/green*(1-moisture/mx)-.226) if green else mx

    def bin_id(s):
        return sum(s >= edge for edge in (16,48,96,192,1200))

    result = 0
    for category, limit in ((dead,mx),(live,mlx)):
        if not category:
            continue
        area_i = sum(w*s for w,s,m in category)
        r = min(1,sum(w*s*m for w,s,m in category)/area_i/limit)
        damping = 1-2.59*r+5.11*r*r-3.52*r**3
        for load,sav,_ in category:
            g = sum(w*s for w,s,m in category if bin_id(s)==bin_id(sav))/area_i
            result += load*.9445*g*p.heat_content_btu_lb*damping*.174*.01**(-.19)*gamma
    sink = density*sum(w*s*exp(-138/s)*(250+1116*m) for w,s,m in fuels)/area
    flux = exp((.792+.681*sqrt(sigma))*(beta+.1))/(192+.2595*sigma)
    return result, result*flux/sink*.00508


@pytest.mark.parametrize("herb", [30,75,120])
def test_all_fuels(herb):
    models = [p for p in FBFM40_TABLE.values() if p.is_burnable]
    assert len(models) == 40
    for p in models:
        ir, rate = scalar_reference(p,herb)
        f = field(p.code, herb=herb)
        assert f.reaction_intensity.item() == pytest.approx(ir,rel=2e-6)
        assert f.ros_head_ms.item() == pytest.approx(rate,rel=2e-6)
