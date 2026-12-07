"""Checks for the feeder and for running the whole station."""

import random

import pytest

from station.conveyor import Conveyor
from station.generator import UnitGenerator
from station.rules import BayesianRule, FixedThresholdRule, SPRTRule
from station.run import Feeder, run_station


def make_feeder(max_units: int = 10) -> tuple[Feeder, Conveyor]:
    conveyor = Conveyor()
    return Feeder(conveyor, UnitGenerator(random.Random(1)), 4.0, max_units), conveyor


def test_first_block_at_time_zero_then_every_interval():
    feeder, conveyor = make_feeder()
    feeder.update(0.0)
    assert feeder.fed == 1
    feeder.update(3.9)
    assert feeder.fed == 1  # next one is due at 4.0 s
    feeder.update(4.0)
    assert feeder.fed == 2
    feeder.update(12.0)
    assert feeder.fed == 4  # blocks due at 0, 4, 8, 12 s
    assert len(conveyor.blocks) == 4


def test_feeder_stops_at_max_units():
    feeder, _ = make_feeder(max_units=3)
    feeder.update(100.0)
    assert feeder.fed == 3


def test_feeder_rejects_zero_interval():
    with pytest.raises(ValueError):
        Feeder(Conveyor(), UnitGenerator(random.Random(1)), 0.0, 5)


def test_run_station_sorts_every_unit_in_order():
    results = run_station(5, BayesianRule(), seed=1)
    assert [r.block_id for r in results] == [1, 2, 3, 4, 5]
    assert all(r.verdict in ("PASS", "FAIL") for r in results)


def test_same_seed_gives_same_run():
    a = run_station(20, BayesianRule(), seed=4)
    b = run_station(20, BayesianRule(), seed=4)
    assert a == b


def test_every_rule_sees_the_same_units():
    """Units come from their own random generator, so retesting doesn't change them."""
    fixed = run_station(50, FixedThresholdRule(), seed=2)
    bayes = run_station(50, BayesianRule(), seed=2)
    assert [r.faults for r in fixed] == [r.faults for r in bayes]


def test_more_retests_scrap_fewer_units():
    """SPRT often needs more than one retest, so a higher limit fails fewer units."""
    few = run_station(50, SPRTRule(), seed=2, max_retests=1)
    many = run_station(50, SPRTRule(), seed=2, max_retests=6)
    assert sum(r.verdict == "FAIL" for r in few) > sum(r.verdict == "FAIL" for r in many)