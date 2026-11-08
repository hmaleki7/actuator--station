"""The test steps on the bench. Each one turns a block's hidden condition into a noisy reading.

Model: a good unit reads around good_mean, a bad unit around bad_mean, and the
sensor adds Gaussian (bell-curve) noise with standard deviation sigma:

    reading = (bad_mean if block.is_bad else good_mean) + noise,   noise ~ N(0, sigma)

Numbers are placeholders until we agree the real table.
"""

import random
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


class TorqueStep(TestStep):
    """Output torque test: drive the actuator against a brake and read the torque sensor."""

    def __init__(self, spec: StepSpec = TORQUE_SPEC) -> None:
        self._spec = spec

    @property
    def spec(self) -> StepSpec:
        """The numbers this step uses (read-only)."""
        return self._spec

    def measure(self, block: Block, rng: random.Random) -> Reading:
        """Test the block once and return a noisy torque reading in N·m."""
        true_mean = self._spec.bad_mean if block.is_bad else self._spec.good_mean
        value = true_mean + rng.gauss(0.0, self._spec.sigma)
        return Reading(step="torque", value=value, unit="N·m")