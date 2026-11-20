"""Checks for the fixed-threshold baseline rule against hand calculations."""

import random

import pytest

from station.rules import TEST_SPECS, DecisionRule, FixedThresholdRule

ALL_GOOD = [("torque", 10.0), ("backlash", 1.0), ("friction", 0.30), ("temperature", 20.0)]


def test_is_a_decision_rule():
    assert isinstance(FixedThresholdRule(), DecisionRule)


@pytest.mark.parametrize("name, line", [("torque", 9.25), ("backlash", 2.0),
                                        ("friction", 0.45), ("temperature", 25.0)])
def test_lines_sit_halfway_between_the_means(name, line):
    assert FixedThresholdRule().threshold_for(TEST_SPECS[name]) == pytest.approx(line)


def test_low_torque_fails_high_torque_passes():
    rule = FixedThresholdRule()
    assert rule._judge_test([9.0], TEST_SPECS["torque"]) == "FAIL"   # below 9.25
    assert rule._judge_test([9.5], TEST_SPECS["torque"]) == "PASS"   # above 9.25


def test_high_backlash_fails_low_backlash_passes():
    rule = FixedThresholdRule()
    assert rule._judge_test([2.5], TEST_SPECS["backlash"]) == "FAIL"  # above 2.0
    assert rule._judge_test([1.5], TEST_SPECS["backlash"]) == "PASS"  # below 2.0


def test_unit_with_all_good_readings_passes():
    assert FixedThresholdRule().decide(ALL_GOOD) == "PASS"


def test_one_bad_test_fails_the_unit():
    readings = [("torque", 10.0), ("backlash", 1.0), ("friction", 0.30), ("temperature", 29.0)]
    assert FixedThresholdRule().decide(readings) == "FAIL"


def test_missing_tests_means_continue():
    assert FixedThresholdRule().decide([("torque", 10.0)]) == "CONTINUE"


def test_good_units_are_falsely_scrapped_about_24_percent_of_the_time():
    """Each line is about 1.5 sigma from the good mean, so a good test fails 6.68% of the
    time and a good unit (4 tests) fails 1 - 0.9332^4 = 24.2% of the time."""
    rule, rng = FixedThresholdRule(), random.Random(3)
    n, scrapped = 20_000, 0
    for _ in range(n):
        readings = [(name, rng.gauss(s["good_mean"], s["sigma"])) for name, s in TEST_SPECS.items()]
        scrapped += rule.decide(readings) == "FAIL"
    assert scrapped / n == pytest.approx(0.242, abs=0.01)