
"""Animation of the two-link arm visiting several targets, with the gripper's path.

Run from the src folder:  python -m station.arm_demo

Only for looking at the arm: the arm's behaviour lives in arm.py.
"""

import math

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from station.arm import Arm, ArmParams

# Gripper stops in order (m): pick, test bench, bin, back to pick
TARGETS = [(0.7, -0.3), (0.2, 0.7), (-0.6, 0.3), (0.7, -0.3)]
DT = 0.02  # time step per frame (s), so 50 frames per simulated second
PAUSE = 0.3  # how long the arm waits before each move (s)


def main() -> None:
    arm = Arm(ArmParams())  # starts straight out along x
    l1, l2 = arm.params.l1, arm.params.l2

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.add_patch(plt.Circle((0, 0), l1 + l2, fill=False, ls="--", color="grey"))
    for i, (tx, ty) in enumerate(TARGETS[:-1]):  # last target repeats the first
        ax.plot(tx, ty, "x", color="red", ms=14, mew=2)
        ax.annotate(f"T{i + 1}", (tx, ty), textcoords="offset points", xytext=(8, 8))
    (trail,) = ax.plot([], [], "-", lw=1, color="tab:orange", label="gripper path")
    (links,) = ax.plot([], [], "o-", lw=4, ms=8, label="arm")
    info = ax.text(0.02, 0.97, "", transform=ax.transAxes, va="top", family="monospace")
    ax.set_aspect("equal")
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left")

    trail_x, trail_y = [], []
    elapsed = 0.0
    waited = 0.0
    next_target = 0  # index into TARGETS

    def update(_frame):
        """Called once per frame: start the next move if it's time, step the arm, redraw."""
        nonlocal elapsed, waited, next_target
        done = next_target == len(TARGETS) and not arm.is_moving

        if not done:
            if not arm.is_moving:
                waited += DT
                if waited >= PAUSE:  # paused long enough: go to the next target
                    arm.move_to(*TARGETS[next_target])
                    next_target += 1
                    waited = 0.0
            arm.tick(DT)
            elapsed += DT

        theta1, theta2 = arm.angles
        elbow = (l1 * math.cos(theta1), l1 * math.sin(theta1))
        gripper = arm.position
        links.set_data([0, elbow[0], gripper[0]], [0, elbow[1], gripper[1]])
        if not done:
            trail_x.append(gripper[0])
            trail_y.append(gripper[1])
            trail.set_data(trail_x, trail_y)
        info.set_text(f"t      = {elapsed:.2f} s\n"
                      f"theta1 = {theta1:+.3f} rad\n"
                      f"theta2 = {theta2:+.3f} rad\n"
                      f"moving = {arm.is_moving}")
        return trail, links, info

    # Keep a reference to the animation, or Python deletes it and nothing moves
    anim = FuncAnimation(fig, update, interval=DT * 1000, blit=True, cache_frame_data=False)
    plt.show()


if __name__ == "__main__":
    main()