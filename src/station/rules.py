"""Decision rules that judge a unit's test readings as PASS, FAIL or CONTINUE.

Readings come from the test steps (Chris's code). On a real bench a motor drives
the actuator against a brake and a torque sensor on the output shaft measures it;
in this simulation a random number from a bell curve stands in for that sensor.

Each test (torque, backlash, friction, temperature) is judged on its own, because
an actuator can be faulty on one test and fine on the others. If any single test
looks faulty, the whole unit is scrapped.
"""

from __future__ import annotations
import math


# Agreed numbers for each test (see the workflow doc). Will move to contracts.py later.
TEST_SPECS = {
    "torque":      {"good_mean": 10.0, "bad_mean": 8.5,  "sigma": 0.5},   # N·m, bad reads lower
    "backlash":    {"good_mean": 1.0,  "bad_mean": 3.0,  "sigma": 0.67},  # arcmin, bad reads higher
    "friction":    {"good_mean": 0.30, "bad_mean": 0.60, "sigma": 0.10},  # N·m, bad reads higher
    "temperature": {"good_mean": 20.0, "bad_mean": 30.0, "sigma": 3.3},   # °C rise, bad reads higher
}
PRIOR_BAD = 0.05   # chance a unit has at least one fault (agreed assumption)
# Chance a unit is faulty on one test. A unit is fault-free only if all four tests
# are fine, so (1 - q)^4 = 0.95, which gives q = 1 - 0.95^(1/4) ≈ 0.0127.
PRIOR_PER_TEST = 1 - (1 - PRIOR_BAD) ** (1 / 4)


def normal_pdf(x: float, mean: float, sigma: float) -> float:
    """Return the normal (bell curve) probability density of reading x.

    Sensor error comes from many small random things added together (electrical
    noise, vibration, temperature, gripper position). Many small random errors
    almost always add up to a bell shape: most readings land near the true value,
    fewer land far away, and it is symmetric. That makes it the standard model
    for measurement noise.

    Args:
        x: the reading from the sensor.
        mean: the average reading we expect (good or bad unit).
        sigma: the sensor noise.

    Returns:
        A big number if x is close to mean, close to zero if it is far away.
    """
    scale = 1 / (sigma * math.sqrt(2 * math.pi))   # height of the bell's peak
    return scale * math.exp(-((x - mean) ** 2) / (2 * sigma ** 2))  # shrinks as x moves away


class BayesianRule:
    """Decide PASS, FAIL or CONTINUE from a unit's readings using Bayes' rule.

    For each test separately, compares how well its readings fit a good unit versus
    a faulty one, weighs that by how rare faults are (the prior), and turns it into
    the chance that test is faulty. One faulty test fails the unit; the unit only
    passes once all four tests are clearly fine. Anything in between means "not
    sure yet", so the rule asks for another reading instead of guessing.
    """

    def __init__(self, prior_bad: float = PRIOR_PER_TEST, fail_above: float = 0.95,
                 pass_below: float = 0.05) -> None:
        """Set up the rule.

        Args:
            prior_bad: chance a unit is faulty on any one test, before testing.
            fail_above: FAIL once the chance a test is faulty goes above this.
            pass_below: a test counts as clear once its chance drops below this.
        """
        self.prior_bad = prior_bad
        self.fail_above = fail_above
        self.pass_below = pass_below

    def p_bad_for(self, values: list[float], spec: dict) -> float:
        """Return the chance that one test is faulty, given its readings.

        Args:
            values: the readings from one test only, e.g. [9.8, 9.6].
            spec: that test's numbers from TEST_SPECS (good_mean, bad_mean, sigma).
        """
        # How well all the readings together fit a good unit and a faulty unit.
        # Start at 1.0 because we multiply (like a sum starts at 0).
        like_good = 1.0
        like_bad = 1.0
        for x in values:
            like_good *= normal_pdf(x, spec["good_mean"], spec["sigma"])
            like_bad *= normal_pdf(x, spec["bad_mean"], spec["sigma"])
        # Bayes' rule: weigh each fit by how common that kind of unit is,
        # then take the faulty share of the total.
        p_bad = (self.prior_bad * like_bad) / (
            self.prior_bad * like_bad + (1 - self.prior_bad) * like_good
        )
        return p_bad

    def decide(self, readings: list[tuple[str, float]]) -> str:
        """Return PASS, FAIL or CONTINUE for one unit's readings.

        Args:
            readings: (test name, value) pairs taken so far for this unit,
                e.g. [("torque", 9.8), ("friction", 0.31)].

        Returns:
            "FAIL" if any test looks faulty, "PASS" if all four tests look fine,
            otherwise "CONTINUE" (take more readings).
        """
        # Sort the mixed readings into one list per test,
        # e.g. {"torque": [9.8, 9.6], "backlash": [1.2]}
        by_test = {}
        for name, x in readings:
            by_test.setdefault(name, []).append(x)

        # Chance each test is faulty, judged only on that test's own readings
        chances = []
        for name, values in by_test.items():
            p_per_test = self.p_bad_for(values, TEST_SPECS[name])
            chances.append(p_per_test)

        # One faulty test is enough to scrap the unit
        if any(p > self.fail_above for p in chances):
            return "FAIL"
        # Pass only when all four tests have been read and every one is clearly fine
        elif all(p < self.pass_below for p in chances) and len(by_test) == len(TEST_SPECS):
            return "PASS"
        # Otherwise not sure yet: take more readings
        else:
            return "CONTINUE"
        


