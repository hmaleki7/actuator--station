
"""Animation of the two-link arm moving to one target.

Run from the src folder:  python -m station.arm_demo

Only for looking at the arm: the arm's behaviour lives in arm.py.
"""

import math

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from station.arm import Arm, ArmParams

TARGET = (0.6, 0.3)  # where we want the gripper (m)
DT = 0.02  # time step per frame (s), so 50 frames per simulated second


def main() -> None:
    arm = Arm(ArmParams())  # starts straight out along x
    arm.move_to(*TARGET)
    l1, l2 = arm.params.l1, arm.params.l2

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.add_patch(plt.Circle((0, 0), l1 + l2, fill=False, ls="--", color="grey"))
    ax.plot(*TARGET, "x", color="red", ms=14, mew=2, label="target")
    (links,) = ax.plot([], [], "o-", lw=4, ms=8, label="arm")  # filled in each frame
    info = ax.text(0.02, 0.97, "", transform=ax.transAxes, va="top", family="monospace")
    ax.set_aspect("equal")
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left")

    elapsed = 0.0

    def update(_frame):
        """Called once per frame: move the arm one step, then redraw it."""
        nonlocal elapsed
        if arm.is_moving:
            arm.tick(DT)
            elapsed += DT

        theta1, theta2 = arm.angles
        elbow = (l1 * math.cos(theta1), l1 * math.sin(theta1))
        gripper = arm.position
        links.set_data([0, elbow[0], gripper[0]], [0, elbow[1], gripper[1]])
        info.set_text(f"t      = {elapsed:.2f} s\n"
                      f"theta1 = {theta1:+.3f} rad\n"
                      f"theta2 = {theta2:+.3f} rad\n"
                      f"moving = {arm.is_moving}")
        return links, info

    # Keep a reference to the animation, or Python deletes it and nothing moves
    anim = FuncAnimation(fig, update, interval=DT * 1000, blit=True, cache_frame_data=False)
    plt.show()


if __name__ == "__main__":
    main()