"""Servo joint: a geared DC motor driving the hanging link.

Stage 2 of the arm model. The link from pendulum.py is now driven by a
motor through a gearbox, and its angle is read by an encoder. There is still
no controller: you choose the motor voltage directly ("open loop").

    voltage V ──► DC motor ──► gearbox (N : 1) ──► link (pendulum) ──► encoder ──► measured angle
                     ▲                                  │
                     └────────── back EMF (speed) ◄─────┘

Equations (θ = link angle from straight down, ω = link speed):

    Electrical:   L·di/dt = V − R·i − Kₑ·ω_m           (ω_m = N·ω, motor speed)
    Motor torque: τ_m = Kₜ·i
    Gearbox:      τ_joint = η·N·τ_m
    Mechanical:   J_total·θ̈ = τ_joint − b_total·ω − m·g·d·sin θ

    J_total = J_link + N²·J_rotor     (the motor's inertia looks N² bigger at the joint)
    b_total = b_link + N²·b_rotor

If the winding inductance L is set to 0, the current settles instantly
(i = (V − Kₑ·ω_m) / R). That is the usual simplification, because the
electrical time constant L/R is far shorter than the mechanical one.

Default numbers are a plausible STS3215-class hobby servo (7.4 V, 1:345 gear,
roughly 1.5 N·m stall torque), not datasheet values. Change them in MotorParams
and GearParams.

"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from station.pendulum import LinkParams


@dataclass
class MotorParams:
    """Small brushed DC motor (values at the motor shaft, before the gearbox)."""

    resistance: float = 4.0        # R, winding resistance (Ω)
    inductance: float = 0.0        # L, winding inductance (H); 0 = current settles instantly
    torque_constant: float = 0.004  # Kₜ (N·m/A)
    back_emf_constant: float = 0.004  # Kₑ (V·s/rad); equals Kₜ in SI units
    rotor_inertia: float = 5e-8    # J_rotor (kg·m²)
    rotor_friction: float = 0.0    # b_rotor, viscous friction at the motor shaft (N·m·s/rad)
    max_voltage: float = 7.4       # supply limit: the drive can't apply more than ±this (V)


@dataclass
class GearParams:
    """Gearbox between motor and joint."""

    ratio: float = 345.0           # N: motor turns N times per joint turn
    efficiency: float = 0.6        # η: fraction of torque that gets through


@dataclass
class EncoderParams:
    """Angle sensor on the joint."""

    counts_per_rev: int = 4096     # resolution (12-bit)
    noise_counts: float = 0.0      # standard deviation of random noise, in counts
    seed: int = 1                  # random seed, so runs repeat exactly


class Encoder:
    """Turns the true joint angle into a measured one: quantised, optionally noisy."""

    def __init__(self, params: EncoderParams) -> None:
        self.p = params
        self.rng = random.Random(params.seed)

    @property
    def resolution(self) -> float:
        """Smallest angle step the encoder can see (rad)."""
        return 2 * math.pi / self.p.counts_per_rev

    def measure(self, theta: float) -> float:
        """Measured angle (rad): true angle plus noise, rounded to whole counts."""
        counts = theta / self.resolution
        if self.p.noise_counts > 0:
            counts += self.rng.gauss(0.0, self.p.noise_counts)
        return round(counts) * self.resolution


class ServoJoint:
    """The hanging link driven by a geared DC motor, read by an encoder."""

    def __init__(self, link: LinkParams | None = None, motor: MotorParams | None = None,
                 gear: GearParams | None = None, encoder: EncoderParams | None = None,
                 theta0: float = 0.0, omega0: float = 0.0) -> None:
        """Create the joint at angle theta0 (rad from straight down), speed omega0 (rad/s)."""
        self.link = link or LinkParams()
        self.motor = motor or MotorParams()
        self.gear = gear or GearParams()
        self.encoder = Encoder(encoder or EncoderParams())
        # State
        self.theta = theta0
        self.omega = omega0
        self.current = 0.0
        self.time = 0.0
        # Last applied voltage (after the supply limit), kept for plotting
        self.voltage = 0.0

    # ------------------------------------------------------------ properties

    @property
    def link_inertia(self) -> float:
        """Link inertia about the pivot: rod (⅓·m·L²) plus tip mass (m·L²)."""
        L = self.link.length
        return self.link.rod_mass * L**2 / 3 + self.link.tip_mass * L**2

    @property
    def total_inertia(self) -> float:
        """Inertia felt at the joint, including the motor rotor reflected through the gears."""
        return self.link_inertia + self.gear.ratio**2 * self.motor.rotor_inertia

    @property
    def total_friction(self) -> float:
        """Viscous friction felt at the joint (link pivot plus reflected motor friction)."""
        return self.link.damping + self.gear.ratio**2 * self.motor.rotor_friction

    @property
    def gravity_stiffness(self) -> float:
        """m·g·d: gravity torque on the link is −gravity_stiffness·sin θ."""
        L = self.link.length
        return self.link.gravity * (self.link.rod_mass * L / 2 + self.link.tip_mass * L)

    def stall_torque(self, voltage: float | None = None) -> float:
        """Joint torque when not moving (no back EMF): η·N·Kₜ·V/R (N·m)."""
        v = self.motor.max_voltage if voltage is None else voltage
        return self.gear.efficiency * self.gear.ratio * self.motor.torque_constant * v / self.motor.resistance

    def no_load_speed(self, voltage: float | None = None) -> float:
        """Joint speed with no load or friction, where back EMF equals V: V/(Kₑ·N) (rad/s)."""
        v = self.motor.max_voltage if voltage is None else voltage
        return v / (self.motor.back_emf_constant * self.gear.ratio)

    # --------------------------------------------------------------- physics

    def _current_settled(self, voltage: float, omega: float) -> float:
        """Current when inductance is ignored: i = (V − Kₑ·N·ω) / R."""
        back_emf = self.motor.back_emf_constant * self.gear.ratio * omega
        return (voltage - back_emf) / self.motor.resistance

    def _joint_torque(self, current: float) -> float:
        """Torque delivered to the link by the motor through the gearbox."""
        return self.gear.efficiency * self.gear.ratio * self.motor.torque_constant * current

    def _derivatives(self, theta: float, omega: float, current: float, voltage: float):
        """Rates of change of (θ, ω, i) for the given state and voltage."""
        if self.motor.inductance == 0:
            current = self._current_settled(voltage, omega)
            di_dt = 0.0
        else:
            back_emf = self.motor.back_emf_constant * self.gear.ratio * omega
            di_dt = (voltage - self.motor.resistance * current - back_emf) / self.motor.inductance
        torque = (self._joint_torque(current)
                  - self.total_friction * omega
                  - self.gravity_stiffness * math.sin(theta))
        return omega, torque / self.total_inertia, di_dt

    def step(self, voltage: float, dt: float) -> None:
        """Apply a voltage for dt seconds and advance the state with RK4.

        The voltage is clipped to ±max_voltage, like a real supply.
        With inductance > 0, use a small dt (well below L/R) or the current will blow up.
        """
        v = max(-self.motor.max_voltage, min(self.motor.max_voltage, voltage))
        self.voltage = v
        th, om, i = self.theta, self.omega, self.current
        k1 = self._derivatives(th, om, i, v)
        k2 = self._derivatives(th + 0.5 * dt * k1[0], om + 0.5 * dt * k1[1], i + 0.5 * dt * k1[2], v)
        k3 = self._derivatives(th + 0.5 * dt * k2[0], om + 0.5 * dt * k2[1], i + 0.5 * dt * k2[2], v)
        k4 = self._derivatives(th + dt * k3[0], om + dt * k3[1], i + dt * k3[2], v)
        self.theta += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        self.omega += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        if self.motor.inductance == 0:
            self.current = self._current_settled(v, self.omega)
        else:
            self.current += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
        self.time += dt

    # --------------------------------------------------------------- outputs

    def measured_angle(self) -> float:
        """What the encoder reports (rad)."""
        return self.encoder.measure(self.theta)

    def joint_torque(self) -> float:
        """Motor torque currently delivered at the joint (N·m)."""
        return self._joint_torque(self.current)

    def tip_position(self) -> tuple[float, float]:
        """(x, y) of the link tip, pivot at the origin, y up."""
        L = self.link.length
        return L * math.sin(self.theta), -L * math.cos(self.theta)


# ----------------------------------------------------------------------- demo


def open_loop_demo(voltage: float = 3.0, duration: float = 3.0, dt: float = 0.0005,
                   save_path: str | None = None) -> None:
    """Apply a constant voltage and plot what the joint does.

    With no controller, the link lifts until the motor torque balances gravity
    (and back EMF fades as it slows), then settles at that angle. Plotted: angle
    (true and as measured by the encoder), speed, current, and torques.
    """
    import matplotlib.pyplot as plt

    joint = ServoJoint(link=LinkParams(damping=0.002))
    ts, th, th_meas, om, cur, tq, tg = [], [], [], [], [], [], []
    for _ in range(int(duration / dt)):
        joint.step(voltage, dt)
        ts.append(joint.time)
        th.append(math.degrees(joint.theta))
        th_meas.append(math.degrees(joint.measured_angle()))
        om.append(joint.omega)
        cur.append(joint.current)
        tq.append(joint.joint_torque())
        tg.append(joint.gravity_stiffness * math.sin(joint.theta))

    # Where it should settle: motor stall torque at this voltage balances gravity
    ratio = joint.stall_torque(voltage) / joint.gravity_stiffness
    expected = math.degrees(math.asin(ratio)) if ratio <= 1 else None

    fig, axs = plt.subplots(4, 1, figsize=(7, 9), sharex=True)
    fig.suptitle(f"Servo joint, open loop: constant {voltage:.1f} V, no controller", fontsize=12)
    axs[0].plot(ts, th, label="true angle")
    axs[0].plot(ts, th_meas, lw=0.8, alpha=0.7, label="encoder")
    if expected is not None:
        axs[0].axhline(expected, ls="--", color="grey", lw=0.8, label=f"predicted balance {expected:.1f}°")
    axs[0].set_ylabel("θ [deg]")
    axs[0].legend(fontsize=8)
    axs[1].plot(ts, om, color="tab:green")
    axs[1].set_ylabel("ω [rad/s]")
    axs[2].plot(ts, cur, color="tab:red")
    axs[2].set_ylabel("current [A]")
    axs[3].plot(ts, tq, label="motor torque at joint")
    axs[3].plot(ts, tg, label="gravity torque")
    axs[3].set_ylabel("torque [N·m]")
    axs[3].set_xlabel("t [s]")
    axs[3].legend(fontsize=8)
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=120)
    else:
        plt.show()


if __name__ == "__main__":
    j = ServoJoint()
    print(f"Stall torque at {j.motor.max_voltage} V: {j.stall_torque():.2f} N·m")
    print(f"No-load speed at {j.motor.max_voltage} V: {j.no_load_speed():.2f} rad/s")
    print(f"Max gravity torque on the link: {j.gravity_stiffness:.2f} N·m (link horizontal)")
    print(f"Inertia at joint: link {j.link_inertia:.4f} + reflected motor "
          f"{j.gear.ratio**2 * j.motor.rotor_inertia:.4f} kg·m²")
    open_loop_demo(voltage=3.0)
