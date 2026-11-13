"""The test steps on the bench. Each one turns a block's hidden condition into a noisy reading.

Model for most steps: a good unit reads around good_mean, a bad unit around
bad_mean, and the sensor adds Gaussian (bell-curve) noise with standard
deviation sigma:

    reading = (bad_mean if self.name in block.faults else good_mean) + noise,   noise ~ N(0, sigma)

Numbers are from TEST_SPECS in contracts.py.
"""
from __future__ import annotations
import random
from abc import abstractmethod
from dataclasses import dataclass

from station.block import Block
from station.contracts import Reading, TestStep, TEST_SPECS, make_reading


@dataclass(frozen=True)
class StepSpec:
    """The numbers that describe one test step."""

    good_mean: float  # average reading of a good unit
    bad_mean: float  # average reading of a bad unit
    sigma: float  # sensor noise (standard deviation)

    def __post_init__(self) -> None:
        if self.sigma < 0:
            raise ValueError("sigma can't be negative")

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
        faulty = self.name in block.faults  # faulty on this test only
        true_mean = self._spec.bad_mean if faulty else self._spec.good_mean
        value = true_mean + rng.gauss(0.0, self._spec.sigma)
        return Reading(step=self.name, value=value)


class TorqueStep(GaussianStep):
    """Output torque test: drive the actuator against a brake and read the torque sensor."""

    name = "torque"

    def __init__(self, spec: StepSpec = StepSpec(**TEST_SPECS["torque"])) -> None:
        super().__init__(spec)


class BacklashStep(GaussianStep):
    """Backlash test: rock the output shaft back and forth and measure the play in the gears."""

    name = "backlash"

    def __init__(self, spec: StepSpec = StepSpec(**TEST_SPECS["backlash"])) -> None:
        super().__init__(spec)


class FrictionStep(GaussianStep):
    """Friction test: torque needed just to turn the unpowered actuator slowly."""

    name = "friction"

    def __init__(self, spec: StepSpec = StepSpec(**TEST_SPECS["friction"])) -> None:
        super().__init__(spec)

class TemperatureStep(GaussianStep):
    """Thermal test: run the actuator under load and measure how much it heats up."""

    name = "temperature"
    def __init__(self, spec: StepSpec = StepSpec(**TEST_SPECS["temperature"])) -> None:
        super().__init__(spec)

 