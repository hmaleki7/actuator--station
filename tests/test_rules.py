"""Tests for the decision rules in rules.py.

Each test uses readings whose answer we worked out by hand from the torque
numbers (good 10.0, bad 8.5, sigma 0.5, 5% bad).
"""

import pytest
from station.rules import BayesianRule, normal_pdf, PRIOR_PER_TEST

# A good reading on every test, each right on that test's good average (from TEST_SPECS)
ALL_GOOD = [("torque", 10.0), ("backlash", 1.0), ("friction", 0.30), ("temperature", 20.0)]

def test_clear_good_unit_passes():
    """A reading right on the good average passes straight away."""
    rule = BayesianRule()
    assert rule.decide(ALL_GOOD) == "PASS"   # p_bad ≈ 0.0006


def test_one_low_reading_continue():
    """One low reading is suspicious but not enough to scrap the unit."""
    rule = BayesianRule()
    assert rule.decide([("torque", 8.5)]) == "CONTINUE"   # p_bad ≈ 0.83, under the 0.95 line


def test_two_low_readings_fail():
    """A second low reading adds to the evidence and fails the unit."""
    rule = BayesianRule()
    assert rule.decide([("torque", 8.5), ("torque", 8.5)]) == "FAIL"   # p_bad ≈ 0.998


def test_halfway_reading_passes_with_low_prior():
    """A reading halfway between good and bad tells us nothing, so the chance stays at 1.27% prior, which is under 5%."""
    rule = BayesianRule()
    # Fits both equally, so p_bad stays at the 5% prior, which is not below 0.05
    assert rule.decide(ALL_GOOD[1:] + [("torque", 9.25)]) == "PASS"


def test_custom_fail_threshold():
    """A stricter fail line changes the verdict, so the setting is really used."""
    rule = BayesianRule(fail_above=0.5)
    assert rule.decide([("torque", 8.5)]) == "FAIL"   # p_bad ≈ 0.54 is above 0.5


def test_normal_pdf_values():
    """The bell curve gives the values worked out by hand."""
    # On the mean: only the peak height, 1 / (0.5 * sqrt(2*pi))
    assert normal_pdf(10.0, 10.0, 0.5) == pytest.approx(0.798, abs=1e-3)
    # One sigma away: peak height * e^(-0.5)
    assert normal_pdf(9.0, 8.5, 0.5) == pytest.approx(0.484, abs=1e-3)

def test_one_faulty_test_fails_unit():
    """One faulty test is enough to scrap the unit, even when the other three are fine"""
    rule = BayesianRule()
    assert rule.decide(ALL_GOOD[:1] + [("backlash", 3.0), ("backlash", 3.0)]) == "FAIL"

def test_needs_all_four_tests_to_pass():
    """A unit can't pass until every test has been read, even if the tests so far look fine."""
    rule = BayesianRule()
    # Torque is clearly fine, but backlash, friction and temperature haven't been read yet
    assert rule.decide([("torque", 10.0)]) == "CONTINUE"

def test_prior_per_test():
    """The per-test prior matches the hand calculation: 1 - 0.95^(1/4) ≈ 0.0127."""
    assert PRIOR_PER_TEST == pytest.approx(0.0127, abs=1e-4)

