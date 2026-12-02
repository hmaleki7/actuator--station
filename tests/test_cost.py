"""Tests for the outcome counting in cost.py.

The units here are simple stand-ins with only the two attributes the code
reads (.faults and .verdict), so no controller is needed.
"""

from types import SimpleNamespace

from station.cost import count_outcomes


def make_unit(bad, verdict):
    """Stand-in unit: bad=True gives it a hidden fault, verdict is "PASS" or "FAIL"."""
    return SimpleNamespace(faults=frozenset({"torque"}) if bad else frozenset(), verdict=verdict)


def test_count_outcomes_puts_each_unit_in_its_group():
    """One unit of each kind gives one count in each of the four groups."""
    units = [
        make_unit(bad=True, verdict="FAIL"),
        make_unit(bad=True, verdict="PASS"),
        make_unit(bad=False, verdict="FAIL"),
        make_unit(bad=False, verdict="PASS"),
    ]
    assert count_outcomes(units) == {
        "caught": 1, "escape": 1, "false_scrap": 1, "good_pass": 1}