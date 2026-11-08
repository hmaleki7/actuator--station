"""Drawing of the two-link arm. Run from the src folder:  python -m station.arm_demo

Only for looking at the arm: the arm's behaviour lives in arm.py.
"""

import math

import matplotlib.pyplot as plt

from station.arm import Arm, ArmParams

TARGET = (0.6, 0.3)  # where we want the gripper (m)


def main() -> None:
    arm = Arm(ArmParams())
    theta1, theta2 = arm.inverse(*TARGET)  # angles that should reach the target
    arm = Arm(arm.params, theta1=theta1, theta2=theta2)  # an arm posed at those angles
    l1, l2 = arm.params.l1, arm.params.l2

    shoulder = (0.0, 0.0)
    elbow = (l1 * math.cos(theta1), l1 * math.sin(theta1))
    gripper = arm.position

    fig, ax = plt.subplots(figsize=(6, 6))
    # Reach circle: the gripper can't get outside this
    ax.add_patch(plt.Circle(shoulder, l1 + l2, fill=False, ls="--", color="grey"))
    ax.plot(*TARGET, "x", color="red", ms=14, mew=2, label="target")
    ax.plot([shoulder[0], elbow[0], gripper[0]], [shoulder[1], elbow[1], gripper[1]],
            "o-", lw=4, ms=8, label="arm")
    ax.set_aspect("equal")  # so 1 m looks the same in x and y
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left")
    ax.set_title(f"theta1 = {theta1:.3f} rad, theta2 = {theta2:.3f} rad\n"
                 f"gripper at ({gripper[0]:.2f}, {gripper[1]:.2f}) m")
    plt.show()


if __name__ == "__main__":
    main()