"""Checks for the shared types in contracts.py."""

import dataclasses

import pytest

from station.contracts import Reading, Verdict


def test_verdict_has_three_outcomes():
    assert {v.name for v in Verdict} == {"PASS", "FAIL", "CONTINUE"}


def test_reading_stores_its_values():
    r = Reading(step="torque", value=9.2, unit="N·m")
    assert (r.step, r.value, r.unit) == ("torque", 9.2, "N·m")


def test_reading_cannot_be_changed():
    r = Reading(step="torque", value=9.2, unit="N·m")
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.value = 10.0


def test_reading_rejects_nan():
    with pytest.raises(ValueError):
        Reading(step="torque", value=float("nan"), unit="N·m")


def test_reading_rejects_empty_step():
    with pytest.raises(ValueError):
        Reading(step="", value=9.2, unit="N·m")