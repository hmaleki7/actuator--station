
import math

import pytest

from station.pendulum import LinkParams, Pendulum


def test_hanging_still_stays_still():
    p = Pendulum(LinkParams(), theta0=0.0)
    for _ in range(1000):
        p.step(0.001)
    assert p.theta == pytest.approx(0.0, abs=1e-12)


def test_inertia_of_bare_rod_is_one_third_m_l_squared():
    p = Pendulum(LinkParams(length=0.6, rod_mass=0.3, tip_mass=0.0))
    assert p.inertia == pytest.approx(0.3 * 0.6**2 / 3)


def test_small_swing_period_matches_theory():
    p = Pendulum(LinkParams(), theta0=math.radians(2))
    # Time between two downward zero crossings = one full period
    crossings = []
    prev = p.theta
    while len(crossings) < 3:
        p.step(0.0005)
        if prev > 0 >= p.theta:
            crossings.append(p.time)
        prev = p.theta
    measured = crossings[2] - crossings[1]
    assert measured == pytest.approx(p.small_angle_period(), rel=1e-3)


def test_energy_is_conserved_without_friction():
    p = Pendulum(LinkParams(damping=0.0), theta0=math.radians(80))
    e0 = p.total_energy()
    for _ in range(20000):  # 20 s
        p.step(0.001)
    assert p.total_energy() == pytest.approx(e0, rel=1e-6)


def test_friction_makes_it_settle_hanging_down():
    p = Pendulum(LinkParams(damping=0.05), theta0=math.radians(60))
    for _ in range(60000):  # 60 s
        p.step(0.001)
    assert abs(p.theta) < math.radians(1)
    assert p.total_energy() < 0.01 * Pendulum(LinkParams(), theta0=math.radians(60)).total_energy()


def test_tip_position_hangs_at_minus_length():
    p = Pendulum(LinkParams(length=0.5))
    x, y = p.tip_position()
    assert (x, y) == pytest.approx((0.0, -0.5))
