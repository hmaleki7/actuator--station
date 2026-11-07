"""Checks for the two-link arm kinematics against hand calculations."""

import math

import pytest

from station.arm import Arm, ArmParams


def test_straight_out_along_x():
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    assert arm.forward(0, 0) == pytest.approx((1.0, 0.0))


def test_elbow_bent_up_90_degrees():
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    assert arm.forward(0, math.pi / 2) == pytest.approx((0.5, 0.5))


def test_straight_up():
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    assert arm.forward(math.pi / 2, 0) == pytest.approx((0.0, 1.0), abs=1e-12)


def test_negative_length_rejected():
    with pytest.raises(ValueError):
        ArmParams(l1=-0.5, l2=0.5)

def test_inverse_matches_worked_example():
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    theta1, theta2 = arm.inverse(0.6, 0.3)
    assert theta1 == pytest.approx(-0.372, abs=1e-3)
    assert theta2 == pytest.approx(1.671, abs=1e-3)


@pytest.mark.parametrize("target", [(0.6, 0.3), (0.2, -0.7), (-0.5, 0.5), (1.0, 0.0)])
def test_inverse_then_forward_returns_to_target(target):
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    theta1, theta2 = arm.inverse(*target)
    assert arm.forward(theta1, theta2) == pytest.approx(target, abs=1e-9)


def test_unreachable_target_rejected():
    arm = Arm(ArmParams(l1=0.5, l2=0.5))
    with pytest.raises(ValueError):
        arm.inverse(2.0, 0.0)


def test_can_reach():
    arm = Arm(ArmParams(l1=0.5, l2=0.3))
    assert arm.can_reach(0.6, 0.0)       # inside the ring 0.2 to 0.8
    assert not arm.can_reach(0.9, 0.0)   # too far
    assert not arm.can_reach(0.1, 0.0)   # too close