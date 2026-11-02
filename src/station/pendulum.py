
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class LinkParams:
    """Physical parameters of the hanging link."""

    length: float = 0.5        # L, pivot to tip (m)
    rod_mass: float = 0.2      # mass of the link itself, spread evenly (kg)
    tip_mass: float = 0.1      # point mass at the tip (kg); 0 for a bare rod
    damping: float = 0.0       # b, viscous friction at the pivot (N·m·s/rad)
    gravity: float = 9.81      # g (m/s²)


class Pendulum:
    """A rigid link swinging about a fixed pivot under gravity."""

    def __init__(self, params: LinkParams, theta0: float = 0.0, omega0: float = 0.0) -> None:
        """Create the link at angle theta0 (rad from straight down) and speed omega0 (rad/s)."""
        self.p = params
        self.theta = theta0
        self.omega = omega0
        self.time = 0.0

    # ----------------------------------------------------------- properties

    @property
    def inertia(self) -> float:
        """Moment of inertia about the pivot (kg·m²)."""
        L = self.p.length
        return self.p.rod_mass * L**2 / 3 + self.p.tip_mass * L**2

    @property
    def gravity_stiffness(self) -> float:
        """g times the mass-weighted distance of the centre of mass from the pivot (N·m)."""
        L = self.p.length
        return self.p.gravity * (self.p.rod_mass * L / 2 + self.p.tip_mass * L)

    def small_angle_period(self) -> float:
        """Textbook period for small swings: T = 2π·sqrt(J / (m·g·d))."""
        return 2 * math.pi * math.sqrt(self.inertia / self.gravity_stiffness)

    # -------------------------------------------------------------- physics

    def acceleration(self, theta: float, omega: float) -> float:
        """Angular acceleration from the equation of motion (rad/s²)."""
        gravity_torque = -self.gravity_stiffness * math.sin(theta)
        friction_torque = -self.p.damping * omega
        return (gravity_torque + friction_torque) / self.inertia

    def step(self, dt: float) -> None:
        """Advance the state by dt seconds using 4th-order Runge-Kutta (RK4).

        RK4 samples the slope four times per step and averages them. Unlike plain
        Euler, it keeps the energy of an undamped pendulum almost constant.
        """
        th, om = self.theta, self.omega
        k1_th, k1_om = om, self.acceleration(th, om)
        k2_th, k2_om = om + 0.5 * dt * k1_om, self.acceleration(th + 0.5 * dt * k1_th, om + 0.5 * dt * k1_om)
        k3_th, k3_om = om + 0.5 * dt * k2_om, self.acceleration(th + 0.5 * dt * k2_th, om + 0.5 * dt * k2_om)
        k4_th, k4_om = om + dt * k3_om, self.acceleration(th + dt * k3_th, om + dt * k3_om)
        self.theta += dt / 6 * (k1_th + 2 * k2_th + 2 * k3_th + k4_th)
        self.omega += dt / 6 * (k1_om + 2 * k2_om + 2 * k3_om + k4_om)
        self.time += dt

    # -------------------------------------------------------------- outputs

    def tip_position(self) -> tuple[float, float]:
        """(x, y) of the tip in metres, pivot at the origin, y up (hangs at y = -L)."""
        L = self.p.length
        return L * math.sin(self.theta), -L * math.cos(self.theta)

    def kinetic_energy(self) -> float:
        """½·J·ω² (J)."""
        return 0.5 * self.inertia * self.omega**2

    def potential_energy(self) -> float:
        """Height of the centre of mass above its lowest point, times weight (J)."""
        return self.gravity_stiffness * (1 - math.cos(self.theta))

    def total_energy(self) -> float:
        """Kinetic plus potential energy (J)."""
        return self.kinetic_energy() + self.potential_energy()


# ------------------------------------------------------------------ animation


def animate(params: LinkParams | None = None, theta0_deg: float = 60.0,
            dt: float = 0.001, fps: int = 50, duration: float = 20.0,
            save_path: str | None = None) -> None:
    """Show the pendulum swinging, with a fading tip trace and an energy plot."""
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    params = params or LinkParams()
    pend = Pendulum(params, theta0=math.radians(theta0_deg))
    L = params.length
    steps_per_frame = round(1 / (fps * dt))
    n_frames = int(duration * fps)

    fig, (ax, ax_e) = plt.subplots(2, 1, figsize=(6, 8), gridspec_kw={"height_ratios": [3, 1.3]})
    fig.suptitle("Single link hanging from the ceiling (no motor)", fontsize=12)

    # Arm view
    ax.set_xlim(-1.2 * L, 1.2 * L)
    ax.set_ylim(-1.25 * L, 0.15 * L)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([-1.1 * L, 1.1 * L], [0, 0], color="black", lw=2)               # ceiling
    for x in [i * 0.08 * L for i in range(-13, 14)]:                          # hatching
        ax.plot([x, x + 0.06 * L], [0, 0.07 * L], color="black", lw=0.8)
    ax.plot([0], [0], "o", color="black", ms=6)                               # pivot
    trace_line, = ax.plot([], [], color="tab:red", lw=1, alpha=0.5)
    rod_line, = ax.plot([], [], color="0.3", lw=6, solid_capstyle="round")
    tip_dot, = ax.plot([], [], "o", color="tab:orange", ms=14 if params.tip_mass > 0 else 0)
    time_text = ax.text(-1.15 * L, -1.2 * L, "", fontsize=9)

    # Energy plot
    ax_e.set_xlim(0, duration)
    e0 = pend.total_energy()
    ax_e.set_ylim(0, 1.15 * max(e0, 1e-6))
    ax_e.set_xlabel("t [s]")
    ax_e.set_ylabel("E [J]")
    ke_line, = ax_e.plot([], [], label="kinetic", color="tab:red")
    pe_line, = ax_e.plot([], [], label="potential", color="tab:blue")
    te_line, = ax_e.plot([], [], label="total", color="black", lw=1)
    ax_e.legend(loc="upper right", fontsize=8)
    fig.tight_layout()

    trace_x: list[float] = []
    trace_y: list[float] = []
    ts: list[float] = []
    kes: list[float] = []
    pes: list[float] = []

    def update(_frame: int):
        for _ in range(steps_per_frame):
            pend.step(dt)
        x, y = pend.tip_position()
        trace_x.append(x)
        trace_y.append(y)
        del trace_x[:-60], trace_y[:-60]          # keep a short fading trail
        rod_line.set_data([0, x], [0, y])
        tip_dot.set_data([x], [y])
        trace_line.set_data(trace_x, trace_y)
        time_text.set_text(f"t = {pend.time:5.2f} s   θ = {math.degrees(pend.theta):6.1f}°")
        ts.append(pend.time)
        kes.append(pend.kinetic_energy())
        pes.append(pend.potential_energy())
        ke_line.set_data(ts, kes)
        pe_line.set_data(ts, pes)
        te_line.set_data(ts, [k + p for k, p in zip(kes, pes)])
        return rod_line, tip_dot, trace_line, time_text, ke_line, pe_line, te_line

    anim = FuncAnimation(fig, update, frames=n_frames, interval=1000 / fps, blit=True, repeat=False)
    if save_path:
        anim.save(save_path, fps=fps)
    else:
        plt.show()


if __name__ == "__main__":
    p = Pendulum(LinkParams())
    print(f"Inertia about pivot: {p.inertia:.4f} kg·m²")
    print(f"Small-angle period:  {p.small_angle_period():.3f} s")
    # Try damping=0.02 to watch it settle, or tip_mass=0 for a bare rod.
    animate(LinkParams(damping=0.0), theta0_deg=60)
