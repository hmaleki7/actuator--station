"""Shared types that the station's parts use to talk to each other.

Test steps produce Readings; decision rules turn a units Readings into a Verdict, with agreed 
parameters. The test step draw their readings from it, and the decision rules judge readings against it.

"""
from __future__ import annotations
import math
import random
from abc import ABC, abstractmethod
from typing import NamedTuple
from enum import Enum

from station.block import Block

# TEST_SPECS, UNITS, TEST_NAMES and the priors below are all shared.
# The agreed numbers for each test. A good unit reads around good_mean, a faulty
# one around bad_mean, and sensor noise is sigma. The gap between the means is
# 3 sigma for every test, so all four are equally easy to read.
TEST_SPECS = {
    "torque":      {"good_mean": 10.0, "bad_mean": 8.5,  "sigma": 0.5},   # N·m, bad reads lower
    "backlash":    {"good_mean": 1.0,  "bad_mean": 3.0,  "sigma": 0.67},  # arcmin, bad reads higher
    "friction":    {"good_mean": 0.30, "bad_mean": 0.60, "sigma": 0.10},  # N·m, bad reads higher
    "temperature": {"good_mean": 20.0, "bad_mean": 30.0, "sigma": 3.3},   # °C rise, bad reads higher
}
UNITS = {"torque": "N·m", "backlash": "arcmin", "friction": "N·m", "temperature": "°C"}
TEST_NAMES = tuple(TEST_SPECS)   # ("torque", "backlash", "friction", "temperature")

PRIOR_BAD = 0.05   # chance a unit has at least one fault (agreed assumption)
# Chance a unit is faulty on one test. A unit is fault-free only if all four tests
# are fine, so (1 - q)^4 = 0.95, which gives q = 1 - 0.95^(1/4) ≈ 0.0127.
PRIOR_PER_TEST = 1 - (1 - PRIOR_BAD) ** (1 / 4)

class Verdict(str, Enum):
    """What a decision rule concludes about a unit."""

    PASS = "PASS"  # unit is good, send to the good bin
    FAIL = "FAIL"  # unit is bad, send to the reject bin
    CONTINUE = "CONTINUE"  # not sure yet, test again


# Reading takes a dataclass with step, value and its unit, 
# so a list of readings goes straight inot rule.decide()
class Reading(NamedTuple):
    """One measurement from one test step. (test name, value). 
    A named tuple is a plain (name, value) pair, so a list of Readings can be 
    goven straight to a decision rule: rule.decide(readings). The unit is not 
    part of the reading; look it up with UNITS[reading.name] to display it.
    """

    name: str  # which test: one of the keys of Test_Specs "torque", "backlash", "friction", "thermal"
    value: float  # the measured number

def make_reading(name: str, value: float) -> Reading:
    """Build a Reading, rejecting a test name that is not in TEST_SPECS or a bad number."""
    if name not in TEST_SPECS:
        raise ValueError(f"Unknown test {name!r}, expected one of {TEST_NAMES}")
    if not math.isfinite(value):
        raise ValueError("Reading value must be a real number (not NaN or infinity)")
    return Reading(name, value)

class TestStep(ABC):
    """One test on the bench. Every kind of test step must provide measure()."""
    name: str

    @abstractmethod
    def measure(self, block: Block, rng: random.Random) -> Reading:
        """Test the block once and return a (noisy) reading."""