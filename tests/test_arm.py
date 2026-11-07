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