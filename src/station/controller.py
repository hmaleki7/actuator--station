"""The station controller: runs one unit at a time through the test cell.

It is a state machine, like a PLC sequence. At any moment the station is in one
state; each call to step(dt) advances the parts by dt seconds and, when a state's
job is done, moves to the next state:

    IDLE -> LOADING -> TESTING -> DECIDING -> SORTING -> IDLE

The controller only uses the shared methods of its parts (conveyor, arm, any
list of TestSteps and any DecisionRule), so rules and steps can be swapped
without changing this file.
"""

from __future__ import annotations

import random
from enum import Enum

from station.arm import Arm
from station.contracts import TestStep
from station.conveyor import Conveyor
from station.rules import DecisionRule


class State(Enum):
    """What the station is doing right now."""

    IDLE = "idle"  # waiting for a block to reach the end of the belt
    LOADING = "loading"  # arm carrying the block to the test bench
    TESTING = "testing"  # test steps measuring the block
    DECIDING = "deciding"  # decision rule judging the readings
    SORTING = "sorting"  # arm carrying the block to the pass or fail bin


class StationController:
    """Runs the test station one time step at a time."""

    def __init__(self, conveyor: Conveyor, arm: Arm, steps: list[TestStep],
                 rule: DecisionRule, rng: random.Random) -> None:
        """Create a controller in the IDLE state.

        Args:
            conveyor: the belt that brings blocks in.
            arm: the loader arm.
            steps: the test steps to run on each block, in order.
            rule: the decision rule that turns readings into a verdict.
            rng: the one seeded random generator for the whole run.
        """
        self._conveyor = conveyor
        self._arm = arm
        self._steps = list(steps)  # our own copy, so the caller can't change it later
        self._rule = rule
        self._rng = rng
        self._state = State.IDLE
        self._time = 0.0

    @property
    def state(self) -> State:
        """The state the station is in (read-only)."""
        return self._state

    @property
    def time(self) -> float:
        """Simulated time since the start, in seconds (read-only)."""
        return self._time

    def step(self, dt: float) -> None:
        """Advance the whole station by dt seconds."""
        if dt < 0:
            raise ValueError("dt must not be negative")
        self._conveyor.tick(dt)
        self._arm.tick(dt)
        self._time += dt