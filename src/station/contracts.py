"""Shared types that the station's parts use to talk to each other.

Test steps produce Readings; decision rules turn Readings into a Verdict.
Keeping these in one file means both sides agree on the exact shape.

Draft by Chris, to be reviewed and extended by Hirad.
"""

import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from station.block import Block


class Verdict(Enum):
    """What a decision rule concludes about a unit."""

    PASS = "pass"  # unit is good, send to the good bin
    FAIL = "fail"  # unit is bad, send to the reject bin
    CONTINUE = "continue"  # not sure yet, test again


@dataclass(frozen=True)
class Reading:
    """One measurement from one test step."""

    step: str  # which test: "torque", "backlash", "friction", "thermal"
    value: float  # the measured number
    unit: str  # its unit, e.g. "N·m"

    def __post_init__(self) -> None:
        if not self.step:
            raise ValueError("Reading needs a step name")
        if not math.isfinite(self.value):
            raise ValueError("Reading value must be a real number (not NaN or infinity)")


class TestStep(ABC):
    """One test on the bench. Every kind of test step must provide measure()."""

    @abstractmethod
    def measure(self, block: Block, rng: random.Random) -> Reading:
        """Test the block once and return a (noisy) reading."""