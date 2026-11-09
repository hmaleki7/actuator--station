"""Checks for the test steps against hand calculations."""

import random
import statistics

import pytest

from station.block import Block
from station.contracts import Reading, TestStep
from station.steps import (
    BacklashStep,
    FrictionStep,
    GaussianStep,
    StepSpec,
    ThermalStep,
    TorqueStep,
)

NO_NOISE = StepSpec(good_mean=10.0, bad_mean=8.5, sigma=0.0)


def test_torque_step_is_a_test_step():
    assert isinstance(TorqueStep(), TestStep)


def test_without_noise_good_reads_good_mean():
    reading = TorqueStep(NO_NOISE).measure(Block(1, is_bad=False), random.Random(0))
    assert reading == Reading(step="torque", value=10.0, unit="N·m")


def test_without_noise_bad_reads_bad_mean():
    reading = TorqueStep(NO_NOISE).measure(Block(2, is_bad=True), random.Random(0))
    assert reading.value == 8.5


def test_noisy_readings_have_right_mean_and_spread():
    step, block, rng = TorqueStep(), Block(3, is_bad=False), random.Random(42)
    values = [step.measure(block, rng).value for _ in range(10_000)]
    # Mean of 10 000 readings should be within about 3 * 0.5 / 100 = 0.015 of 10.0
    assert statistics.mean(values) == pytest.approx(10.0, abs=0.015)
    assert statistics.stdev(values) == pytest.approx(0.5, abs=0.02)


def test_same_seed_gives_same_readings():
    step, block = TorqueStep(), Block(4, is_bad=True)
    rng_a, rng_b = random.Random(7), random.Random(7)
    a = [step.measure(block, rng_a).value for _ in range(5)]
    b = [step.measure(block, rng_b).value for _ in range(5)]
    assert a == b


def test_negative_sigma_rejected():
    with pytest.raises(ValueError):
        StepSpec(good_mean=10.0, bad_mean=8.5, sigma=-0.1)

def test_gaussian_step_cannot_be_created_directly():
    with pytest.raises(TypeError):
        GaussianStep(NO_NOISE)

def test_backlash_without_noise():
    step = BacklashStep(StepSpec(good_mean=0.20, bad_mean=0.50, sigma=0.0))
    rng = random.Random(0)
    assert step.measure(Block(5, is_bad=False), rng) == Reading("backlash", 0.20, "deg")
    assert step.measure(Block(6, is_bad=True), rng).value == 0.50


def test_friction_without_noise():
    step = FrictionStep(StepSpec(good_mean=0.05, bad_mean=0.12, sigma=0.0))
    rng = random.Random(0)
    assert step.measure(Block(7, is_bad=False), rng) == Reading("friction", 0.05, "N·m")
    assert step.measure(Block(8, is_bad=True), rng).value == 0.12


def test_all_steps_used_the_same_way():
    """The station only knows it has a list of TestSteps: polymorphism."""
    steps: list[TestStep] = [TorqueStep(), BacklashStep(), FrictionStep()]
    rng = random.Random(1)
    readings = [step.measure(Block(9, is_bad=False), rng) for step in steps]
    assert [r.step for r in readings] == ["torque", "backlash", "friction"]
    assert [r.unit for r in readings] == ["N·m", "deg", "N·m"]


THERMAL_NO_NOISE = StepSpec(good_mean=15.0, bad_mean=25.0, sigma=0.0)


def test_thermal_first_test_reads_mean():
    step = ThermalStep(THERMAL_NO_NOISE)
    reading = step.measure(Block(10, is_bad=False), random.Random(0))
    assert reading == Reading("thermal", 15.0, "°C")


def test_thermal_retest_reads_higher():
    step, block, rng = ThermalStep(THERMAL_NO_NOISE, carryover=0.3), Block(11, False), random.Random(0)
    values = [step.measure(block, rng).value for _ in range(3)]
    # 15, then 15 + 0.3*15 = 19.5, then 15 + 0.3*19.5 = 20.85
    assert values == pytest.approx([15.0, 19.5, 20.85])


def test_thermal_units_dont_share_heat():
    step, rng = ThermalStep(THERMAL_NO_NOISE), random.Random(0)
    step.measure(Block(12, is_bad=False), rng)
    assert step.measure(Block(13, is_bad=False), rng).value == 15.0


def test_thermal_bad_carryover_rejected():
    with pytest.raises(ValueError):
        ThermalStep(carryover=1.0)