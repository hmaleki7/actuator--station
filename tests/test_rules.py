"""Tests for the decision rules in rules.py.

Each test uses readings whose answer we worked out by hand from the torque
numbers (good 10.0, bad 8.5, sigma 0.5, 5% bad).
"""

import pytest, math, random
from station.rules import BayesianRule, SPRTRule, DecisionRule, FixedThresholdRule, normal_pdf, PRIOR_PER_TEST, TEST_SPECS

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

def test_finish_lines_follow_alpha_and_beta():
    """The finish lines are computed from the mistake rates"""
    # Equal rates give lines that are mirror images of each other.
    even = SPRTRule(alpha=0.01, beta=0.01)
    assert even.fail_line == pytest.approx(4.595, abs=0.01)
    assert even.pass_line == pytest.approx(-4.595, abs=0.01)

    # Different rates give lopsided lines. This catches alpha and beta being
    # swapped in the formulas, which the symmetric case above cannot.
    strict = SPRTRule(alpha=0.05, beta=0.001)
    assert strict.fail_line == pytest.approx(2.99, abs=0.01)
    assert strict.pass_line == pytest.approx(-6.86, abs=0.01)

def test_score_signs_point_the_right_way():
    """Positive means the reading looks faulty, negative means it looks good.

    Backlash is included because there a faulty unit reads higher, not lower,
    so the sign has to come from the two means and not from a fixed direction.
    """
    rule = SPRTRule()
    torque = TEST_SPECS["torque"]
    backlash = TEST_SPECS["backlash"]

    assert rule._score(9.25, torque) == pytest.approx(0.0, abs=0.01)     # halfway: no evidence
    assert rule._score(8.5, torque) == pytest.approx(4.5, abs=0.01)      # faulty mean: +4.5
    assert rule._score(10.0, torque) == pytest.approx(-4.5, abs=0.01)    # good mean: -4.5
    assert rule._score(3.0, backlash) == pytest.approx(4.455, abs=0.01)  # faulty reads higher

def test_settings_change_the_verdict():
    """The same reading can be undecided under loose settings and decisive under strict ones.

    One torque reading of 8.5 scores about +4.5. That falls just short of the
    +4.595 fail line at 1% / 1%, but is well past the +2.99 line at 5% / 0.1%.
    This shows alpha and beta really control when the rule stops.
    """
    loose = SPRTRule(alpha=0.01, beta=0.01)
    strict = SPRTRule(alpha=0.05, beta=0.001)

    assert loose.decide([("torque", 8.5)]) == "CONTINUE"
    assert strict.decide([("torque", 8.5)]) == "FAIL"

def test_good_unit_needs_a_second_reading():
    """At 1% / 1%, one perfect reading is not enough to pass a unit.

    A perfect reading scores about -4.5 on each test, just short of the
    -4.595 pass line, so the rule asks for another. A second perfect reading
    takes each test to about -9, past the line, and the unit passes. Bayes
    would pass this unit on one reading, which is a real difference between
    the two rules.
    """
    rule = SPRTRule()
    assert rule.decide(ALL_GOOD) == "CONTINUE"
    assert rule.decide(ALL_GOOD + ALL_GOOD) == "PASS"

def test_stops_at_the_first_line_crossed():
    """The rule stops as soon as a finish line is crossed and ignores later readings.

    A torque reading of 8.0 scores about +7.5, past the +4.595 fail line, so
    the test fails on the first reading. The two good readings after it would
    each score about -4.5 and, if they were added in, drag the total down to
    about -1.5 (CONTINUE). Getting FAIL proves the rule stopped early.
    """
    rule = SPRTRule()
    assert rule._judge_test([8.0, 10.0, 10.0], TEST_SPECS["torque"]) == "FAIL"

def test_parent_cannot_be_created_directly():
    """DecisionRule promises a _judge_test it does not write, so Python refuses to build one.

    Without this, a rule with no way of judging a test could be created and
    used by mistake.
    """
    with pytest.raises(TypeError):
        DecisionRule()

def test_fixed_threshold_direction_follows_the_specs():
    """The fixed line fails low torque but high backlash, so direction comes from TEST_SPECS."""
    rule = FixedThresholdRule()
    assert rule._judge_test([9.0], TEST_SPECS["torque"]) == "FAIL"     # below 9.25
    assert rule._judge_test([9.5], TEST_SPECS["torque"]) == "PASS"     # above 9.25
    assert rule._judge_test([2.5], TEST_SPECS["backlash"]) == "FAIL"   # above 2.0
    assert rule._judge_test([1.5], TEST_SPECS["backlash"]) == "PASS"   # below 2.0


def test_fixed_threshold_falsely_scraps_about_24_percent_of_good_units():
    """Each line is about 1.5 sigma from the good mean, so a good test fails 6.68% of the
    time and a good unit (4 tests) fails 1 - 0.9332^4 = 24.2% of the time."""
    rule, rng = FixedThresholdRule(), random.Random(3)
    n, scrapped = 20_000, 0
    for _ in range(n):
        readings = [(name, rng.gauss(s["good_mean"], s["sigma"])) for name, s in TEST_SPECS.items()]
        scrapped += rule.decide(readings) == "FAIL"
    assert scrapped / n == pytest.approx(0.242, abs=0.01)