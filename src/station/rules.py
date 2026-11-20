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
from abc import ABC, abstractmethod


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

class DecisionRule(ABC):
    """Shared routine for every decision rule.
 
    A rule judges each test on its own, then combines those verdicts into one
    verdict for the whole unit. The combining is the same for every rule, so it
    is written once here. The only step that differs between rules is how one
    test is judged, which each rule supplies in _judge_test.
    """
 
    def decide(self, readings: list[tuple[str, float]]) -> str:
        """Return PASS, FAIL or CONTINUE for one unit's readings.
 
        Args:
            readings: (test name, value) pairs taken so far for this unit,
                e.g. [("torque", 9.8), ("friction", 0.31)].
 
        Returns:
            "FAIL" if any test is judged faulty, "PASS" if all four tests are
            judged fine, otherwise "CONTINUE" (take more readings).
        """
        # Sort the mixed readings into one list per test,
        # e.g. {"torque": [9.8, 9.6], "backlash": [1.2]}
        by_test = {}
        for name, x in readings:
            by_test.setdefault(name, []).append(x)
 
        # Judge each test on its own readings. How a test is judged depends on
        # the rule (Bayes or SPRT), so this calls the child's _judge_test.
        verdicts = []
        for name, values in by_test.items():
            verdicts.append(self._judge_test(values, TEST_SPECS[name]))
 
        # Combine: one faulty test scraps the unit; PASS needs all four clear.
        if any(v == "FAIL" for v in verdicts):
            return "FAIL"
        elif all(v == "PASS" for v in verdicts) and len(by_test) == len(TEST_SPECS):
            return "PASS"
        else:
            return "CONTINUE"
        
    @abstractmethod
    def _judge_test(self, values: list[float], spec: dict) -> str:
        """Return PASS, FAIL or CONTINUE for one test, given its readings.

        Each rule judges in its own way. The caller only needs the verdict.
        """ 
        ...
        
class BayesianRule(DecisionRule):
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
    def _judge_test(self, values: list[float], spec: dict) -> str:
        """Return PASS, FAIL or CONTINUE for one test, given its readings.

        Works out the chance this test is faulty from all its readings so far,
        then compares it with the two lines.

        Args:
            values: the readings taken so far for this one test, in order.
            spec: this test's row of TEST_SPECS (good_mean, bad_mean, sigma).

        Returns:
            "FAIL" if the chance it is faulty is above fail_above, "PASS" if it
            is below pass_below, "CONTINUE" if it is in between (read again).
        """
        p = self.p_bad_for(values, spec)
        if p > self.fail_above:
            return "FAIL"
        elif p < self.pass_below:
            return "PASS"
        return "CONTINUE"
    
        
class SPRTRule(DecisionRule):
    """Decide PASS, FAIL or CONTINUE with a sequential probability ratio test.

    Each reading adds points to a running score for its test: positive points
    if the reading fits a faulty unit better, negative if it fits a good unit
    better. The test stops the moment the score crosses one of two finish
    lines, which are set by the mistake rates we are willing to accept.
    """

    def __init__(self, alpha: float = 0.01, beta: float = 0.01) -> None:
        """Set up the rule.

        Args:
            alpha: chance of failing a good test (a false scrap). 0.01 means
                1 good test in 100 is scrapped by mistake.
            beta: chance of passing a faulty test (an escape). 0.01 means
                1 faulty test in 100 gets through.

        Example: alpha=0.05, beta=0.001 protects the customer harder, since
        escapes become rare, at the price of more false scraps.
        """
        self.alpha = alpha
        self.beta = beta
        # Score at or above this line means FAIL (positive).
        self.fail_line = math.log((1 - beta) / alpha)
        # Score at or below this line means PASS (negative).
        self.pass_line = math.log(beta / (1 - alpha))

    def _score(self, x: float, spec: dict) -> float:
        """Return the points one reading adds to a test's running score.

        The score is the log of how much better the reading fits a faulty
        unit than a good one. Positive means it looks faulty, negative means
        it looks good, and 0 means it fits both equally (9.25 for torque).
        Logs turn "evidence multiplies" into "points add", so the scores of
        separate readings can simply be summed.

        Args:
            x: the reading from the sensor.
            spec: this test's row of TEST_SPECS (good_mean, bad_mean, sigma).

        Returns:
            The score, e.g. about +1.5 for a torque reading of 9.0.
        """
        # How well the reading fits a good unit and a faulty unit.
        fit_good = normal_pdf(x, spec["good_mean"], spec["sigma"])
        fit_bad = normal_pdf(x, spec["bad_mean"], spec["sigma"])
        # Log of the ratio: faulty over good, so "looks faulty" is positive.
        return math.log(fit_bad / fit_good)

    def _judge_test(self, values: list[float], spec: dict) -> str:
        """Return PASS, FAIL or CONTINUE for one test, given its readings.

        Adds up the score reading by reading and stops as soon as the total
        crosses a finish line, so the test never reads more than it needs to.

        Args:
            values: the readings taken so far for this one test, in order.
            spec: this test's row of TEST_SPECS.

        Returns:
            "FAIL" if the total reaches the fail line, "PASS" if it reaches
            the pass line, "CONTINUE" if neither line was reached yet.
        """
        running_total = 0.0   # every test starts with no evidence either way
        for x in values:
            running_total += self._score(x, spec)
            # Check after every reading so we can stop early.
            if running_total <= self.pass_line:
                return "PASS"
            elif running_total >= self.fail_line:
                return "FAIL"
        return "CONTINUE"   # out of readings and still between the lines
 
class FixedThresholdRule(DecisionRule):
    """Baseline rule: one reading per test, compared with a fixed line.

    The line sits halfway between the good and faulty means. A reading on the
    faulty side of the line fails that test; otherwise the test passes. It never
    asks for another reading, so it is fast but makes more mistakes than the
    Bayesian or SPRT rules. That makes it the baseline to compare them against.

    Halfway lines from TEST_SPECS: torque 9.25 N·m (faulty reads lower),
    backlash 2.0 arcmin, friction 0.45 N·m, temperature 25 °C (faulty reads higher).
    """

    def threshold_for(self, spec: dict) -> float:
        """Return the pass/fail line for one test: halfway between the two means."""
        return (spec["good_mean"] + spec["bad_mean"]) / 2

    def _judge_test(self, values: list[float], spec: dict) -> str:
        """Return PASS or FAIL for one test from its latest reading.

        Args:
            values: the readings taken so far for this one test; only the last is used.
            spec: this test's row of TEST_SPECS (good_mean, bad_mean, sigma).

        Returns:
            "FAIL" if the reading is on the faulty side of the line, else "PASS".
        """
        x = values[-1]
        line = self.threshold_for(spec)
        if spec["bad_mean"] < spec["good_mean"]:
            # Faulty units read lower (torque)
            return "FAIL" if x < line else "PASS"
        # Faulty units read higher (backlash, friction, temperature)
        return "FAIL" if x > line else "PASS"
                

if __name__ == "__main__":
    rule = SPRTRule()
    ALL_GOOD = [("torque", 10.0), ("backlash", 1.0), ("friction", 0.30), ("temperature", 20.0)]


    print("score 9.25:", rule._score(9.25, TEST_SPECS["torque"]))     # about 0
    print("score 8.5:", rule._score(8.5, TEST_SPECS["torque"]))       # about +4.5
    print("score 9.0:", rule._score(9.0, TEST_SPECS["torque"]))       # about +1.5
    print("score backlash 3.0:", rule._score(3.0, TEST_SPECS["backlash"]))  # about +4.455

    print("judge [8.5, 8.5]:", rule._judge_test([8.5, 8.5], TEST_SPECS["torque"]))     # FAIL
    print("judge [10.0, 10.0]:", rule._judge_test([10.0, 10.0], TEST_SPECS["torque"])) # PASS
    print("judge [8.5]:", rule._judge_test([8.5], TEST_SPECS["torque"]))               # CONTINUE
    print("judge [8.0]:", rule._judge_test([8.0], TEST_SPECS["torque"]))               # FAIL

    print("unit all good:", rule.decide(ALL_GOOD))                                     # PASS
    print("unit two low torque:", rule.decide([("torque", 8.5), ("torque", 8.5)]))     # FAIL
    print("unit torque only:", rule.decide([("torque", 10.0)]))                        # CONTINUE