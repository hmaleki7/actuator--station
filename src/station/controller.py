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
from dataclasses import dataclass
from enum import Enum

from station.arm import Arm
from station.block import Block
from station.contracts import Reading, TestStep
from station.conveyor import Conveyor
from station.rules import DecisionRule


class State(Enum):
    """What the station is doing right now."""

    IDLE = "idle"  # waiting for a block to reach the end of the belt
    LOADING = "loading"  # arm carrying the block to the test bench
    TESTING = "testing"  # test steps measuring the block
    DECIDING = "deciding"  # decision rule judging the readings
    SORTING = "sorting"  # arm carrying the block to the pass or fail bin


@dataclass(frozen=True)
class StationLayout:
    """Where things are, as (x, y) in metres in the arm's frame (shoulder at the origin).

    The pick point is the end of the conveyor. The bins are both in the upper left so
    no move crosses the ±180° line where the arm can turn the long way round (issue #2).
    """

    pick: tuple[float, float] = (0.7, -0.3)  # end of the conveyor
    bench: tuple[float, float] = (0.2, 0.7)  # test bench
    pass_bin: tuple[float, float] = (-0.6, 0.3)
    fail_bin: tuple[float, float] = (-0.3, 0.6)

    def points(self) -> dict[str, tuple[float, float]]:
        """All the named points, for checking and drawing."""
        return {"pick": self.pick, "bench": self.bench,
                "pass_bin": self.pass_bin, "fail_bin": self.fail_bin}


class StationController:
    """Runs the test station one time step at a time."""

    def __init__(self, conveyor: Conveyor, arm: Arm, steps: list[TestStep],
                 rule: DecisionRule, rng: random.Random,
                 layout: StationLayout = StationLayout()) -> None:
        """Create a controller in the IDLE state.

        Args:
            conveyor: the belt that brings blocks in.
            arm: the loader arm.
            steps: the test steps to run on each block, in order.
            rule: the decision rule that turns readings into a verdict.
            rng: the one seeded random generator for the whole run.
            layout: where the pick point, bench and bins are.

        Raises:
            ValueError: if any point in the layout is out of the arm's reach.
        """
        for name, (x, y) in layout.points().items():
            if not arm.can_reach(x, y):
                raise ValueError(f"{name} {(x, y)} is out of the arm's reach")
        self._conveyor = conveyor
        self._arm = arm
        self._steps = list(steps)  # our own copy, so the caller can't change it later
        self._rule = rule
        self._rng = rng
        self._layout = layout
        self._state = State.IDLE
        self._time = 0.0
        self._block: Block | None = None  # the block being handled, if any
        self._readings: list[Reading] = []  # readings taken on the current block
        # The arm waits at the pick point, ready for the first block
        self._arm.move_to(*layout.pick)

    @property
    def state(self) -> State:
        """The state the station is in (read-only)."""
        return self._state

    @property
    def time(self) -> float:
        """Simulated time since the start, in seconds (read-only)."""
        return self._time

    @property
    def current_block(self) -> Block | None:
        """The block the station is handling, or None (read-only)."""
        return self._block

    @property
    def readings(self) -> tuple[Reading, ...]:
        """Readings taken on the current block so far (read-only copy)."""
        return tuple(self._readings)

    def step(self, dt: float) -> None:
        """Advance the whole station by dt seconds, then update the state."""
        if dt < 0:
            raise ValueError("dt must not be negative")
        self._conveyor.tick(dt)
        self._arm.tick(dt)
        self._time += dt
        self._update()

    def _update(self) -> None:
        """Move to the next state if the current state's job is done."""
        if self._state == State.IDLE:
            # Only take a block once the arm is waiting at the pick point
            if not self._arm.is_moving:
                block = self._conveyor.pop_ready()
                if block is not None:
                    self._block = block
                    self._arm.move_to(*self._layout.bench)
                    self._state = State.LOADING

        elif self._state == State.LOADING:
            # The block is on the bench once the arm has stopped there
            if not self._arm.is_moving:
                self._state = State.TESTING

        elif self._state == State.TESTING:
            # Run every test step once on the block, then hand over to the rule
            for test_step in self._steps:
                self._readings.append(test_step.measure(self._block, self._rng))
            self._state = State.DECIDING