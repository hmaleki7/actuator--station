"""Makes the units (blocks) that arrive at the test station.

Each new block gets the next id number and a hidden set of faults. Every test
is faulty on its own with chance fault_chance, independently of the others, so
with the agreed per-test chance of about 1.27% roughly 5% of units have at least
one fault: 1 - (1 - 0.0127)^4 = 0.05.
"""

from __future__ import annotations

import random

from station.block import Block
from station.contracts import PRIOR_PER_TEST, TEST_NAMES


class UnitGenerator:
    """Produces blocks one at a time, with random hidden faults."""

    def __init__(self, rng: random.Random, fault_chance: float = PRIOR_PER_TEST,
                 tests: tuple[str, ...] = TEST_NAMES, first_id: int = 1) -> None:
        """Set up the generator.

        Args:
            rng: the one seeded random generator for the whole run.
            fault_chance: chance that a unit is faulty on any one test.
            tests: the names of the tests a unit can fail.
            first_id: id number of the first block made.

        Raises:
            ValueError: if fault_chance is not between 0 and 1.
        """
        if not 0.0 <= fault_chance <= 1.0:
            raise ValueError("fault_chance must be between 0 and 1")
        self._rng = rng
        self._fault_chance = fault_chance
        self._tests = tuple(tests)
        self._next_id = first_id

    @property
    def fault_chance(self) -> float:
        """Chance that a unit is faulty on any one test (read-only)."""
        return self._fault_chance

    def next_block(self) -> Block:
        """Make the next block: a new id and a random set of faults (often empty)."""
        faults = {test for test in self._tests if self._rng.random() < self._fault_chance}
        block = Block(self._next_id, faults)
        self._next_id += 1
        return block