"""Checks for the test steps against hand calculations."""

import random
import statistics

import pytest

from station.block import Block
from station.contracts import Reading, TestStep, TEST_SPECS
from station.steps import (
    BacklashStep,
    FrictionStep,
    GaussianStep,
    StepSpec,
    TemperatureStep,
    TorqueStep,
)

NO_NOISE = StepSpec(good_mean=10.0, bad_mean=8.5, sigma=0.0)


def test_torque_step_is_a_test_step():
    """A torque step counts as a TestStep."""
    assert isinstance(TorqueStep(), TestStep)


def test_without_noise_good_reads_good_mean():
    """with no noise, a good unit reads the good mean."""
    reading = TorqueStep(NO_NOISE).measure(Block(1), random.Random(0))
    assert reading == Reading("torque", 10.0)


def test_without_noise_faulty_reads_bad_mean():
    """with no noise, a unit faulty on torque reads the faulty mean"""
    reading = TorqueStep(NO_NOISE).measure(Block(2, {"torque"}), random.Random(0))
    assert reading.value == 8.5

def test_unit_faulty_on_another_test_reads_good_here():
    """A unit that is only faulty on backlash must still read normal on torque."""
    reading = TorqueStep(NO_NOISE).measure(Block(3, {"backlash"}), random.Random(0))
    assert reading.value == 10.0    

def test_noisy_readings_have_right_mean_and_spread():
    """10 0000 noisy readings average the good mean and have the right spread"""
    step, block, rng = TorqueStep(), Block(4), random.Random(42)
    values = [step.measure(block, rng).value for _ in range(10_000)]
    # Mean of 10 000 readings should be within about 3 * 0.5 / 100 = 0.015 of 10.0
    assert statistics.mean(values) == pytest.approx(10.0, abs=0.015)
    assert statistics.stdev(values) == pytest.approx(0.5, abs=0.02)


def test_same_seed_gives_same_readings():
    """The same random seed gives the same reading"""
    step, block = TorqueStep(), Block(5, {"torque"})
    rng_a, rng_b = random.Random(7), random.Random(7)
    a = [step.measure(block, rng_a).value for _ in range(5)]
    b = [step.measure(block, rng_b).value for _ in range(5)]
    assert a == b


def test_negative_sigma_rejected():
    """A negative sigma is rejected"""
    with pytest.raises(ValueError):
        StepSpec(good_mean=10.0, bad_mean=8.5, sigma=-0.1)

def test_gaussian_step_cannot_be_created_directly():
    """GaussianStep is abstravt, so it cannot be created directly."""
    with pytest.raises(TypeError):
        GaussianStep(NO_NOISE)

@pytest.mark.parametrize("step_class", [TorqueStep, BacklashStep, FrictionStep, TemperatureStep])
def test_each_step_without_noise_reads_the_agreed_means(step_class):
    """With no noise, every step reads exactly the good or faulty mean from TEST_SPECS."""
    spec = TEST_SPECS[step_class.name]
    step = step_class(StepSpec(spec["good_mean"], spec["bad_mean"], sigma=0.0))
    rng = random.Random(0)
    assert step.measure(Block(6), rng) == Reading(step_class.name, spec["good_mean"])
    assert step.measure(Block(7, {step_class.name}), rng).value == spec["bad_mean"]


def test_all_steps_used_the_same_way():
    """The station only knows it has a list of TestSteps: polymorphism."""
    steps: list[TestStep] = [TorqueStep(), BacklashStep(), FrictionStep(), TemperatureStep()]
    rng = random.Random(1)
    readings = [step.measure(Block(8), rng) for step in steps]
    assert [r.name for r in readings] == ["torque", "backlash", "friction", "temperature"]
