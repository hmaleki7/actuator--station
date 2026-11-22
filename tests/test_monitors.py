import pytest
from station.monitors import EWMAMonitor, CusumMonitor

# On target for five batches, then the true average drops to 9.85 from batch 6.
BATCH_MEANS = [10.05, 9.95, 10.08, 9.92, 10.03, 9.90,
               9.78, 9.88, 9.83, 9.86, 9.82, 9.87]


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

def test_drift_upward_also_alarms():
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