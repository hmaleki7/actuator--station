"""Checks for the KPI function against a hand-made run."""

import pytest

from station.controller import UnitResult
from station.kpis import compute_kpis


def record(block_id: int, faults: set[str], verdict: str, retests: int = 0,
           started: float = 0.0, finished: float = 2.0) -> UnitResult:
    """A hand-made record, so the KPIs can be checked against known answers."""
    return UnitResult(block_id, frozenset(faults), verdict, (), retests, started, finished)


HAND_MADE_RUN = (
    record(1, set(), "PASS"),                        # good, passed: correct
    record(2, set(), "FAIL", retests=1),             # good, failed: false scrap
    record(3, {"torque"}, "FAIL", retests=1),        # faulty, failed: correct
    record(4, {"backlash"}, "PASS", finished=4.0),   # faulty, passed: escape
)


def test_counts():
    k = compute_kpis(HAND_MADE_RUN)
    assert (k.units, k.passed, k.failed) == (4, 2, 2)
    assert (k.faulty_units, k.escapes, k.false_scraps) == (2, 1, 1)
    assert k.retests == 2


def test_rates():
    k = compute_kpis(HAND_MADE_RUN)
    assert k.yield_rate == pytest.approx(0.5)  # 2 of 4 passed
    assert k.escape_rate == pytest.approx(0.5)  # 1 of 2 faulty units passed
    assert k.false_scrap_rate == pytest.approx(0.5)  # 1 of 2 good units failed
    assert k.retests_per_unit == pytest.approx(0.5)  # 2 retests over 4 units


def test_times():
    k = compute_kpis(HAND_MADE_RUN)
    assert k.mean_cycle_time == pytest.approx((2 + 2 + 2 + 4) / 4)  # 2.5 s
    assert k.run_time == pytest.approx(4.0)  # last unit sorted at 4 s
    assert k.throughput_per_hour == pytest.approx(4 / 4.0 * 3600)  # 3600 units/h


def test_no_faulty_units_gives_zero_escape_rate():
    k = compute_kpis((record(1, set(), "PASS"),))
    assert k.escape_rate == 0.0


def test_empty_run_rejected():
    with pytest.raises(ValueError):
        compute_kpis(())