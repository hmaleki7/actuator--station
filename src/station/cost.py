"""Scoring for the test station: how good were its verdicts?

Each finished unit carries a hidden truth (its faults, kept only for scoring)
and the verdict the decision rule gave it. Comparing the two puts every unit
in one of four groups:

    caught       bad unit, FAIL     the station did its job
    escape       bad unit, PASS     a bad actuator ships to a customer
    false_scrap  good unit, FAIL    a good unit is thrown away
    good_pass    good unit, PASS    the station did its job

Only escapes and false scraps are mistakes, and they do not cost the same.
The counts here are the base for the cost model and the ROC curve, which
compare decision rules and settings with one number.

The functions only read .faults and .verdict, so any object with those two
attributes works (the controller's UnitResult, or a simple stand-in in tests).
"""

from __future__ import annotations
def count_outcomes(results) -> dict:
    """Count how the station's verdicts compare with the hidden truth.

    A unit is bad if it has any hidden fault. Each unit lands in exactly
    one of four groups: caught, escape, false_scrap or good_pass.

    Args:
        results: units, each with .faults (empty if good) and .verdict
            ("PASS" or "FAIL").

    Returns:
        group name -> number of units in it.
    """
    counts = {"caught": 0, "escape": 0, "false_scrap": 0, "good_pass": 0}
    for unit in results:
        is_bad = bool(unit.faults)
        was_failed = unit.verdict == "FAIL"
        if is_bad and was_failed:
            counts["caught"] += 1
        elif is_bad and not was_failed:
            counts["escape"] += 1
        elif not is_bad and was_failed:
            counts["false_scrap"] += 1
        else:
            counts["good_pass"] += 1
    return counts
def total_cost(counts: dict, escape_cost: float = 100.0, scrap_cost: float = 10.0) -> float:
    """Turn the outcome counts into one cost number.

    Only the two mistakes cost anything. An escape (a bad unit shipped) is
    much more expensive than a false scrap (a good unit thrown away). The
    default prices are just assumptions.

    Args:
        counts: group name -> number of units, as made by count_outcomes.
        escape_cost: cost of one bad unit that was passed.
        scrap_cost: cost of one good unit that was failed.

    Returns:
        The total cost over all the units counted.
    """
    return counts["escape"]*escape_cost + counts["false_scrap"]*scrap_cost

        