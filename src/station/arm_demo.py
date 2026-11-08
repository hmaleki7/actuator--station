"""Drawing of the two-link arm. Run from the src folder:  python -m station.arm_demo

Only for looking at the arm: the arm's behaviour lives in arm.py.
"""

import math

import matplotlib.pyplot as plt

from station.arm import Arm, ArmParams


def main() -> None:
    arm = Arm(ArmParams(), theta1=0.0, theta2=math.pi / 2)  # elbow bent 90 degrees up
    l1 = arm.params.l1
    theta1, _ = arm.angles

    shoulder = (0.0, 0.0)
    elbow = (l1 * math.cos(theta1), l1 * math.sin(theta1))
    gripper = arm.position

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([shoulder[0], elbow[0], gripper[0]], [shoulder[1], elbow[1], gripper[1]],
            "o-", lw=4, ms=8)
    ax.set_aspect("equal")  # so 1 m looks the same in x and y
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.grid(alpha=0.3)
    ax.set_title(f"Gripper at ({gripper[0]:.2f}, {gripper[1]:.2f}) m")
    plt.show()


if __name__ == "__main__":
    main()