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

DT = 0.01  # simulation time step (s)


def run_until_stopped(arm: Arm, dt: float = DT) -> float:
    """Tick the arm until it stops; return how long that took (s)."""
    elapsed = 0.0
    while arm.is_moving:
        arm.tick(dt)
        elapsed += dt
    return elapsed


def test_new_arm_is_still():
    arm = Arm(ArmParams())
    assert not arm.is_moving
    assert arm.position == pytest.approx((1.0, 0.0))


def test_move_takes_time_set_by_slower_joint():
    arm = Arm(ArmParams(max_joint_speed=2.0))
    arm.move_to(0.6, 0.3)
    assert arm.is_moving
    # Elbow has farther to go: 1.671 rad at 2.0 rad/s = 0.836 s
    assert run_until_stopped(arm) == pytest.approx(1.671 / 2.0, abs=DT)
    assert arm.position == pytest.approx((0.6, 0.3), abs=1e-9)


def test_shoulder_arrives_before_elbow():
    arm = Arm(ArmParams(max_joint_speed=2.0))
    arm.move_to(0.6, 0.3)
    goal1, _ = arm.inverse(0.6, 0.3)
    for _ in range(40):  # 0.40 s into the move
        arm.tick(DT)
    theta1, theta2 = arm.angles
    # Shoulder needed 0.372 rad (0.19 s), so it is already there
    assert theta1 == goal1
    # Elbow needed 1.671 rad (0.84 s); so far it has turned 2.0 * 0.40 = 0.80 rad
    assert theta2 == pytest.approx(0.80)


def test_joint_speed_never_exceeds_limit():
    arm = Arm(ArmParams(max_joint_speed=2.0))
    arm.move_to(-0.5, 0.5)
    while arm.is_moving:
        before = arm.angles
        arm.tick(DT)
        after = arm.angles
        assert abs(after[0] - before[0]) <= 2.0 * DT + 1e-12
        assert abs(after[1] - before[1]) <= 2.0 * DT + 1e-12


def test_unreachable_move_leaves_arm_still():
    arm = Arm(ArmParams())
    with pytest.raises(ValueError):
        arm.move_to(2.0, 0.0)
    assert not arm.is_moving


def test_zero_speed_rejected():
    with pytest.raises(ValueError):
        ArmParams(max_joint_speed=0.0)

def test_negative_dt_rejected():
    arm = Arm(ArmParams())
    arm.move_to(0.6, 0.3)
    with pytest.raises(ValueError):
        arm.tick(-0.01)