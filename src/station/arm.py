"""Two-link planar arm: kinematics and simple timed motion.

The arm has two revolute joints. theta1 is the shoulder angle measured from
the +x axis; theta2 is the elbow angle measured relative to link 1.
Angles are in radians, lengths in metres.

Forward kinematics (angles -> gripper position):
    x = L1*cos(theta1) + L2*cos(theta1 + theta2)
    y = L1*sin(theta1) + L2*sin(theta1 + theta2)

Motion: move_to() sets a goal, tick(dt) moves toward it. Each joint moves
independently at max_joint_speed and stops when it reaches its own goal,
so the joint with less to turn arrives first.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ArmParams:
    """Fixed settings of the arm. frozen=True means they can't be changed after creation."""

    l1: float = 0.5  # shoulder-to-elbow length (m)
    l2: float = 0.5  # elbow-to-gripper length (m)
    max_joint_speed: float = 2.0  # fastest a joint may turn (rad/s), about 115 deg/s

    def __post_init__(self) -> None:
        # Reject impossible settings as soon as they're created
        if self.l1 <= 0 or self.l2 <= 0:
            raise ValueError("Link lengths must be positive")
        if self.max_joint_speed <= 0:
            raise ValueError("Max joint speed must be positive")


class Arm:
    """A two-link planar arm."""

    def __init__(self, params: ArmParams, theta1: float = 0.0, theta2: float = 0.0) -> None:
        self._params = params
        # Current joint angles
        self._theta1 = theta1
        self._theta2 = theta2
        # Goal joint angles (equal to current ones means not moving)
        self._goal1 = theta1
        self._goal2 = theta2

    @property
    def params(self) -> ArmParams:
        """The arm's settings (read-only)."""
        return self._params

    @property
    def angles(self) -> tuple[float, float]:
        """Current joint angles (theta1, theta2) in radians."""
        return self._theta1, self._theta2

    @property
    def position(self) -> tuple[float, float]:
        """Current gripper position (x, y) in metres."""
        return self.forward(self._theta1, self._theta2)

    @property
    def is_moving(self) -> bool:
        """True until the arm reaches its goal."""
        return (self._theta1, self._theta2) != (self._goal1, self._goal2)

    def forward(self, theta1: float, theta2: float) -> tuple[float, float]:
        """Gripper position (x, y) in metres for the given joint angles in radians."""
        l1, l2 = self._params.l1, self._params.l2
        x = l1 * math.cos(theta1) + l2 * math.cos(theta1 + theta2)
        y = l1 * math.sin(theta1) + l2 * math.sin(theta1 + theta2)
        return x, y

    def can_reach(self, x: float, y: float) -> bool:
        """True if the gripper can get to (x, y)."""
        l1, l2 = self._params.l1, self._params.l2
        r = math.hypot(x, y)  # distance from shoulder to target
        return abs(l1 - l2) <= r <= l1 + l2

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        """Joint angles (theta1, theta2) in radians that put the gripper at (x, y).

        Of the two possible solutions, returns the one with theta2 >= 0.
        Raises ValueError if (x, y) is out of reach.
        """
        if not self.can_reach(x, y):
            raise ValueError(f"Target ({x}, {y}) is out of reach")
        l1, l2 = self._params.l1, self._params.l2

        # Elbow angle from the law of cosines
        cos_theta2 = (x**2 + y**2 - l1**2 - l2**2) / (2 * l1 * l2)
        cos_theta2 = max(-1.0, min(1.0, cos_theta2))  # guard against rounding just past +/-1
        theta2 = math.acos(cos_theta2)

        # Shoulder angle: direction to the target, minus the angle link 2 adds
        theta1 = math.atan2(y, x) - math.atan2(l2 * math.sin(theta2), l1 + l2 * math.cos(theta2))
        return theta1, theta2

    def move_to(self, x: float, y: float) -> None:
        """Start moving the gripper toward (x, y). Call tick() to make it move.

        Raises ValueError (and doesn't change the goal) if (x, y) is out of reach.
        """
        self._goal1, self._goal2 = self.inverse(x, y)

    def time_to_goal(self) -> float:
        """Seconds left until the arm reaches its goal, set by the joint with farther to go."""
        biggest_turn = max(abs(self._goal1 - self._theta1), abs(self._goal2 - self._theta2))
        return biggest_turn / self._params.max_joint_speed

    def tick(self, dt: float) -> None:
        """Advance the motion by dt seconds."""
        if dt < 0:
            raise ValueError("dt must not be negative")
        max_step = self._params.max_joint_speed * dt  # biggest turn allowed this step
        self._theta1 = _step_toward(self._theta1, self._goal1, max_step)
        self._theta2 = _step_toward(self._theta2, self._goal2, max_step)

def _step_toward(current: float, goal: float, max_step: float) -> float:
    """Move current toward goal by at most max_step; land exactly on goal if close enough."""
    gap = goal - current
    if abs(gap) <= max_step:
        return goal
    return current + math.copysign(max_step, gap)