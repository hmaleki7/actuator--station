"""The test steps on the bench. Each one turns a block's hidden condition into a noisy reading.

Model for most steps: a good unit reads around good_mean, a bad unit around
bad_mean, and the sensor adds Gaussian (bell-curve) noise with standard
deviation sigma:

    reading = (bad_mean if block.is_bad else good_mean) + noise,   noise ~ N(0, sigma)

Numbers are placeholders until we agree the real table.
"""

import random
from abc import abstractmethod
from dataclasses import dataclass

from station.block import Block
from station.contracts import Reading, TestStep


@dataclass(frozen=True)
class StepSpec:
    """The numbers that describe one test step."""

    good_mean: float  # average reading of a good unit
    bad_mean: float  # average reading of a bad unit
    sigma: float  # sensor noise (standard deviation)

    def __post_init__(self) -> None:
        if self.sigma < 0:
            raise ValueError("sigma can't be negative")



TORQUE_SPEC = StepSpec(good_mean=10.0, bad_mean=8.5, sigma=0.5)  # N·m, placeholder
BACKLASH_SPEC = StepSpec(good_mean=0.20, bad_mean=0.50, sigma=0.08)  # deg, placeholder
FRICTION_SPEC = StepSpec(good_mean=0.05, bad_mean=0.12, sigma=0.02)  # N·m, placeholder
THERMAL_SPEC = StepSpec(good_mean=15.0, bad_mean=25.0, sigma=3.0)  # °C rise, placeholder

class GaussianStep(TestStep):
    """A test step whose reading is the unit's mean value plus bell-curve noise.

    Subclasses only say what they measure (name) and in what unit.
    """

    def __init__(self, spec: StepSpec) -> None:
        self._spec = spec

    @property
    @abstractmethod
    def name(self) -> str:
        """Which test this is, e.g. "torque"."""

    @property
    @abstractmethod
    def unit(self) -> str:
        """Unit of the reading, e.g. "N·m"."""

    @property
    def spec(self) -> StepSpec:
        """The numbers this step uses (read-only)."""
        return self._spec

    def measure(self, block: Block, rng: random.Random) -> Reading:
        """Test the block once and return a noisy reading."""
        true_mean = self._spec.bad_mean if block.is_bad else self._spec.good_mean
        value = true_mean + rng.gauss(0.0, self._spec.sigma)
        return Reading(step=self.name, value=value, unit=self.unit)


class TorqueStep(GaussianStep):
    """Output torque test: drive the actuator against a brake and read the torque sensor."""

    name = "torque"
    unit = "N·m"

    def __init__(self, spec: StepSpec = TORQUE_SPEC) -> None:
        super().__init__(spec)


class BacklashStep(GaussianStep):
    """Backlash test: rock the output shaft back and forth and measure the play in the gears."""

    name = "backlash"
    unit = "deg"

    def __init__(self, spec: StepSpec = BACKLASH_SPEC) -> None:
        super().__init__(spec)


class FrictionStep(GaussianStep):
    """Friction test: torque needed just to turn the unpowered actuator slowly."""

    name = "friction"
    unit = "N·m"

    def __init__(self, spec: StepSpec = FRICTION_SPEC) -> None:
        super().__init__(spec)

class ThermalStep(GaussianStep):
    """Thermal test: run the actuator under load and measure how much it heats up.

    Unlike the other steps, this one has memory. If the same unit is tested
    again straight away (a retest), it hasn't cooled down, so part of the last
    temperature rise is still there:

        reading = (normal Gaussian reading) + carryover * (this unit's last reading)

    With carryover = 0.3, a good unit (mean 15 °C) reads 15, then 19.5, then 20.85
    on back-to-back tests, creeping toward the bad mean of 25.
    """

    name = "thermal"
    unit = "°C"

    def __init__(self, spec: StepSpec = THERMAL_SPEC, carryover: float = 0.3) -> None:
        super().__init__(spec)
        if not 0 <= carryover < 1:
            raise ValueError("carryover must be at least 0 and less than 1")
        self._carryover = carryover
        self._last_reading: dict[int, float] = {}  # block id -> its last thermal reading

    def measure(self, block: Block, rng: random.Random) -> Reading:
        """Test the block once; leftover heat from its previous test adds to the reading."""
        fresh = super().measure(block, rng)  # the normal Gaussian reading
        leftover = self._carryover * self._last_reading.get(block.id, 0.0)
        value = fresh.value + leftover
        self._last_reading[block.id] = value
        return Reading(step=self.name, value=value, unit=self.unit)