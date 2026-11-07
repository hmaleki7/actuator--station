"""Two-link planar arm: geometry (kinematics) only.

The arm has two revolute joints. theta1 is the shoulder angle measured from
the +x axis; theta2 is the elbow angle measured relative to link 1.
Angles are in radians, lengths in metres.

Forward kinematics (angles -> gripper position):
    x = L1*cos(theta1) + L2*cos(theta1 + theta2)
    y = L1*sin(theta1) + L2*sin(theta1 + theta2)
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ArmParams:
    """Fixed geometry of the arm. frozen=True means it can't be changed after creation."""

    l1: float = 0.5  # shoulder-to-elbow length (m)
    l2: float = 0.5  # elbow-to-gripper length (m)

    def __post_init__(self) -> None:
        # Reject impossible geometry as soon as it's created
        if self.l1 <= 0 or self.l2 <= 0:
            raise ValueError("Link lengths must be positive")


class Arm:
    """A two-link planar arm."""

    def __init__(self, params: ArmParams) -> None:
        self._params = params

    @property
    def params(self) -> ArmParams:
        """The arm's geometry (read-only)."""
        return self._params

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