"""Tests for the servo joint (geared DC motor driving the link).  Run with:  pytest

Each test checks the simulation against a result you can work out by hand.

Note: written with AI assistance.
"""

import math

import pytest

from station.pendulum import LinkParams
from station.servo import EncoderParams, GearParams, MotorParams, ServoJoint

NO_GRAVITY = LinkParams(gravity=0.0)


def run(joint: ServoJoint, voltage: float, seconds: float, dt: float = 0.0005) -> None:
    for _ in range(int(seconds / dt)):
        joint.step(voltage, dt)


def test_zero_voltage_hanging_stays_still():
    j = ServoJoint()
    run(j, 0.0, 1.0)
    assert j.theta == pytest.approx(0.0, abs=1e-12)
    assert j.current == pytest.approx(0.0, abs=1e-12)


def test_stall_torque_formula():
    j = ServoJoint()
    m, g = j.motor, j.gear
    assert j.stall_torque(7.4) == pytest.approx(g.efficiency * g.ratio * m.torque_constant * 7.4 / m.resistance)


def test_reflected_inertia_scales_with_ratio_squared():
    j = ServoJoint(gear=GearParams(ratio=100))
    assert j.total_inertia - j.link_inertia == pytest.approx(100**2 * j.motor.rotor_inertia)


def test_reaches_no_load_speed_without_gravity_or_friction():
    j = ServoJoint(link=NO_GRAVITY)
    run(j, 6.0, 3.0)
    assert j.omega == pytest.approx(j.no_load_speed(6.0), rel=1e-3)
    assert j.current == pytest.approx(0.0, abs=1e-3)  # back EMF cancels the supply


def test_settles_where_motor_torque_balances_gravity():
    j = ServoJoint(link=LinkParams(damping=0.01))
    run(j, 3.0, 8.0)
    expected = math.asin(j.stall_torque(3.0) / j.gravity_stiffness)
    assert j.theta == pytest.approx(expected, rel=1e-3)
    assert j.omega == pytest.approx(0.0, abs=1e-4)


def test_voltage_is_clipped_to_supply():
    j = ServoJoint()
    j.step(50.0, 0.001)
    assert j.voltage == pytest.approx(j.motor.max_voltage)


def test_reversing_voltage_reverses_direction():
    a, b = ServoJoint(link=NO_GRAVITY), ServoJoint(link=NO_GRAVITY)
    run(a, 2.0, 0.5)
    run(b, -2.0, 0.5)
    assert a.theta == pytest.approx(-b.theta)


def test_inductance_model_matches_settled_current_model():
    fast = ServoJoint(link=NO_GRAVITY)
    slow = ServoJoint(link=NO_GRAVITY, motor=MotorParams(inductance=0.0005))
    run(fast, 4.0, 0.5, dt=1e-5)
    run(slow, 4.0, 0.5, dt=1e-5)
    assert slow.omega == pytest.approx(fast.omega, rel=1e-2)


def test_encoder_rounds_to_whole_counts():
    j = ServoJoint(encoder=EncoderParams(counts_per_rev=4096))
    j.theta = 0.0015  # smaller than one count (0.00153 rad)
    res = j.encoder.resolution
    assert j.measured_angle() in (0.0, pytest.approx(res))
    j.theta = 1.0
    assert abs(j.measured_angle() - 1.0) <= res / 2


def test_encoder_noise_is_repeatable_with_seed():
    a = ServoJoint(encoder=EncoderParams(noise_counts=2.0, seed=7), theta0=0.5)
    b = ServoJoint(encoder=EncoderParams(noise_counts=2.0, seed=7), theta0=0.5)
    assert [a.measured_angle() for _ in range(5)] == [b.measured_angle() for _ in range(5)]
