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


@dataclass(frozen=True)
class UnitResult:
    """The record kept for one unit once it has been sorted."""

    block_id: int
    faults: frozenset[str]  # hidden truth, kept only for scoring (escapes, false scraps)
    verdict: str  # "PASS" or "FAIL"
    readings: tuple[Reading, ...]  # every reading taken, in order
    retests: int  # extra rounds of testing it needed
    started: float  # time the arm picked it up (s)
    finished: float  # time it landed in a bin (s)

    @property
    def correct(self) -> bool:
        """True if the verdict matches the hidden truth."""
        return (self.verdict == "FAIL") == bool(self.faults)


class StationController:
    """Runs the test station one time step at a time."""

    def __init__(self, conveyor: Conveyor, arm: Arm, steps: list[TestStep],
                 rule: DecisionRule, rng: random.Random,
                 layout: StationLayout = StationLayout(), max_retests: int = 1) -> None:
        """Create a controller in the IDLE state.

        Args:
            conveyor: the belt that brings blocks in.
            arm: the loader arm.
            steps: the test steps to run on each block, in order.
            rule: the decision rule that turns readings into a verdict.
            rng: the one seeded random generator for the whole run.
            layout: where the pick point, bench and bins are.
            max_retests = how many extra rounds of testing a unit may get before it is failed.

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
        self._max_retests = max_retests
        self._state = State.IDLE
        self._time = 0.0
        self._block: Block | None = None  # the block being handled, if any
        self._readings: list[Reading] = []  # readings taken on the current block
        self._retests = 0  # extra rounds of testing the current block has had
        self._verdict: str | None = None  # the final verdict for the current block
        self._started = 0.0  # time the current block was picked up
        self._results: list[UnitResult] = []  # one record per finished unit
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

    @property
    def retests(self) -> int:
        """Extra rounds of testing the current block has had (read-only)."""
        return self._retests

    @property
    def verdict(self) -> str | None:
        """Final verdict for the current block, "PASS" or "FAIL", or None if not decided."""
        return self._verdict

    @property
    def results(self) -> tuple[UnitResult, ...]:
        """Records of every unit sorted so far (read-only copy)."""
        return tuple(self._results)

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
                    self._started = self._time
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

        elif self._state == State.DECIDING:
            # The rules return the strings "PASS", "FAIL" or "CONTINUE"
            result = self._rule.decide(self._readings)
            if result == "CONTINUE" and self._retests < self._max_retests:
                # Not sure yet: test the block again; new readings add to the old ones
                self._retests += 1
                self._state = State.TESTING
                return
            # Still not sure after the last retest: fail it, to be safe
            self._verdict = "PASS" if result == "PASS" else "FAIL"
            bin_point = self._layout.pass_bin if self._verdict == "PASS" else self._layout.fail_bin
            self._arm.move_to(*bin_point)
            self._state = State.SORTING

        elif self._state == State.SORTING:
            # The unit is in its bin once the arm has stopped there: record it, start over
            if not self._arm.is_moving:
                self._results.append(UnitResult(
                    block_id=self._block.id,
                    faults=self._block.faults,
                    verdict=self._verdict,
                    readings=tuple(self._readings),
                    retests=self._retests,
                    started=self._started,
                    finished=self._time,
                ))
                self._block = None
                self._readings = []
                self._retests = 0
                self._verdict = None
                self._arm.move_to(*self._layout.pick)
                self._state = State.IDLE