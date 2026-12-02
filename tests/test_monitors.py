import pytest
from types import SimpleNamespace
from station.monitors import EWMAMonitor, CusumMonitor,  batch_means, first_alarm_batches

# On target for five batches, then the true average drops to 9.85 from batch 6.
BATCH_MEANS = [10.05, 9.95, 10.08, 9.92, 10.03, 9.90,
               9.78, 9.88, 9.83, 9.86, 9.82, 9.87]

def make_unit(torque):
    """Stand-in unit: any object with a .readings list works for batch_means."""
    return SimpleNamespace(readings=[("torque", torque)])

def test_alarm_band_follows_the_formula():
    """The band comes from the formula: about 0.112, tighter for a smoother average."""
    default = EWMAMonitor()
    assert default.limit == pytest.approx(0.112, abs=1e-3)

    smoother = EWMAMonitor(lam=0.1)
    assert smoother.limit == pytest.approx(0.077, abs=1e-3)

def test_story_alarms_at_batch_eleven():
    """A slow drift alarms after several batches, never before, and stays in alarm."""
    monitor = EWMAMonitor()
    alarms = []
    for x in BATCH_MEANS:
        alarms.append(monitor.update(x))
    assert alarms == [False] * 10 + [True, True]


def test_drift_upward_also_alarms():
    """A rise above the target alarms too, not only a drop."""
    monitor = EWMAMonitor()
    alarms = [monitor.update(10.3) for _ in range(5)]
    assert alarms == [False, False, True, True, True]


def test_reset_puts_the_monitor_back_on_target():
    """After an alarm, reset starts the monitor fresh, so a normal batch is fine."""
    monitor = EWMAMonitor()
    alarms = []
    for x in BATCH_MEANS:
        alarms.append(monitor.update(x))
    assert alarms[-1]                     # the drift put it in alarm
    monitor.reset()
    assert monitor.z == monitor.target
    assert monitor.update(10.0) is False      # a normal batch no longer alarms


def test_story_alarms_at_correct_batch():
    """A slow drift alarms after several batches, never before, and stays in alarm."""
    monitor = CusumMonitor()
    alarms = []
    for x in BATCH_MEANS:
        alarms.append(monitor.update(x))
    assert alarms == [False] * 10 + [True, True]


def test_sudden_udrop_alarms():
    """A Sudden big drop alarm fast, a bigger shortfall fills bucket faster"""
    monitor = CusumMonitor()
    alarms = [monitor.update(9.7) for _ in range(5)]
    assert alarms == [False, False, True, True, True]


def test_reset_empties_the_bucket():
    """After reset the bucket is empty, so a normal batch does not alarm."""
    monitor = CusumMonitor()
    alarms = [monitor.update(9.7) for _ in range(5)]
    assert alarms[-1]                # the drop filled the bucket and set off the alarm
    monitor.reset()
    assert monitor.S == 0.0          # bucket is empty again
    assert not monitor.update(10.0)  # a normal batch does not alarm


def test_batch_means_averages_full_batches():
    """Four units with batch_size=2 give two batch averages."""
    units = [make_unit(v) for v in (10.0, 9.0, 11.0, 10.0)]
    assert batch_means(units, batch_size=2) == [9.5, 10.5]


def test_batch_means_drops_incomplete_last_group():
    """Five units with batch_size=2 give two averages; the leftover unit is dropped."""
    units = [make_unit(v) for v in (10.0, 9.0, 11.0, 10.0, 0.0)]
    assert batch_means(units, batch_size=2) == [9.5, 10.5]


def test_batch_means_uses_only_first_torque():
    """A retested unit counts only its first torque; other readings are ignored."""
    retested = SimpleNamespace(readings=[("torque", 9.0), ("backlash", 1.1), ("torque", 5.0)])
    units = [make_unit(11.0), retested]
    assert batch_means(units, batch_size=2) == [10.0]


def test_first_alarm_batches_records_the_first_alarm():
    """Both monitors alarm at batch 11, and the alarm at batch 12 is not recorded."""
    monitors = {"EWMA": EWMAMonitor(), "CUSUM": CusumMonitor()}
    assert first_alarm_batches(BATCH_MEANS, monitors) == {"EWMA": 11, "CUSUM": 11}


def test_first_alarm_batches_is_none_when_nothing_alarms():
    """On target batches never alarm, so every monitor gets None."""
    monitors = {"EWMA": EWMAMonitor(), "CUSUM": CusumMonitor()}
    assert first_alarm_batches([10.0, 10.0, 10.0], monitors) == {"EWMA": None, "CUSUM": None}