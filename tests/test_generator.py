"""Checks for the unit generator against hand calculations."""

import random

import pytest

from station.contracts import PRIOR_BAD, PRIOR_PER_TEST, TEST_NAMES
from station.generator import UnitGenerator


def test_ids_count_up_from_one():
    """The generator hands out consecutive ids, starting at 1."""
    gen = UnitGenerator(random.Random(1))
    assert [gen.next_block().id for _ in range(3)] == [1, 2, 3]

def test_certain_chance_gives_every_fault():
    """With fault_chance 1.0 every test is faulty, so the block has all four faults."""
    gen = UnitGenerator(random.Random(1), fault_chance=1.0)
    assert gen.next_block().faults == frozenset(TEST_NAMES)


def test_same_seed_gives_same_blocks():
    """Two generators with the same seed make exactly the same faults, so runs can be repeated."""
    a = UnitGenerator(random.Random(7))
    b = UnitGenerator(random.Random(7))
    assert [a.next_block().faults for _ in range(50)] == [b.next_block().faults for _ in range(50)]


def test_about_five_percent_of_units_are_faulty():
    """Per-test chance 1.27%, four tests: 1 - (1 - 0.0127)^4 = 5% of units have a fault.

    With 50 000 units the random spread is about 0.1% for the unit rate and 0.05% for
    the torque rate, so the allowed error is about 4 times that spread.
    """
    gen, n = UnitGenerator(random.Random(3)), 50_000
    blocks = [gen.next_block() for _ in range(n)]
    faulty_units = sum(b.is_bad for b in blocks) / n
    torque_faults = sum("torque" in b.faults for b in blocks) / n
    assert faulty_units == pytest.approx(PRIOR_BAD, abs=0.004)
    assert torque_faults == pytest.approx(PRIOR_PER_TEST, abs=0.002)