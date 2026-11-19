"""Checks for the shared agreements in contracts.py."""

import pytest

from station.contracts import Reading, Verdict, make_reading


def test_verdict_has_three_outcomes():
    "A rule can only conclude pass, fail or continue (take another reading)"
    assert {v.name for v in Verdict} == {"PASS", "FAIL", "CONTINUE"}


def test_reading_is_a_name_value_pair():
    "A decision rule takes (test name, value) pairs, so a reading must unpack as one"
    name, value = Reading("torque", 9.2)
    assert (name, value) == ("torque", 9.2)


def test_reading_rejects_nan():
    "A Nan reading would poison every rule that uses it so its rejected at creation"
    with pytest.raises(ValueError):
        make_reading("torque", float("nan"))
    
def test_make_reading_rejects_a_test_not_in_the_table():
    """The rules look tests up by name, so an unknown name must fail where it is created."""
    with pytest.raises(ValueError):
        make_reading("thermal", 20.0)