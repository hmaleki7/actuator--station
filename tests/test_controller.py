"""Checks for the station controller."""

import random

import pytest

from station.arm import Arm, ArmParams
from station.block import Block
from station.controller import State, StationController, StationLayout
from station.conveyor import Conveyor
from station.rules import BayesianRule, DecisionRule
from station.contracts import TEST_SPECS
from station.steps import (
    BacklashStep,
    FrictionStep,
    StepSpec,
    TemperatureStep,
    TorqueStep,
)

def make_station() -> StationController:
    """A station with default parts and a fixed seed."""
    steps = [TorqueStep(), BacklashStep(), FrictionStep(), TemperatureStep()]
    return StationController(Conveyor(), Arm(ArmParams()), steps, BayesianRule(), random.Random(1))


def test_starts_idle_at_time_zero():
    station = make_station()
    assert station.state == State.IDLE
    assert station.time == 0.0


def test_step_advances_time():
    station = make_station()
    for _ in range(10):
        station.step(0.1)
    assert station.time == pytest.approx(1.0)


def test_step_moves_the_belt():
    conveyor = Conveyor(speed=0.2)
    block = Block(1)
    conveyor.put(block)
    station = StationController(conveyor, Arm(ArmParams()), [TorqueStep()], BayesianRule(),
                                random.Random(1))
    station.step(0.1)
    assert block.x == pytest.approx(0.02)  # 0.2 m/s * 0.1 s


def test_negative_dt_rejected():
    with pytest.raises(ValueError):
        make_station().step(-0.1)



def run_until(station: StationController, state: State, dt: float = 0.1, limit: float = 60.0) -> None:
    """Step the station until it reaches the given state (or give up after limit seconds)."""
    while station.state != state and station.time < limit:
        station.step(dt)


def test_arm_goes_to_pick_point_at_start():
    arm = Arm(ArmParams())
    station = StationController(Conveyor(), arm, [TorqueStep()], BayesianRule(), random.Random(1))
    for _ in range(20):  # 2 s, plenty for the 0.72 s move
        station.step(0.1)
    assert arm.position == pytest.approx((0.7, -0.3), abs=1e-9)


def test_stays_idle_with_empty_belt():
    station = make_station()
    for _ in range(100):
        station.step(0.1)
    assert station.state == State.IDLE
    assert station.current_block is None


def test_block_at_end_of_belt_starts_loading():
    conveyor = Conveyor(length=1.0, speed=0.2)
    block = Block(7)
    conveyor.put(block)
    arm = Arm(ArmParams())
    station = StationController(conveyor, arm, [TorqueStep()], BayesianRule(), random.Random(1))
    run_until(station, State.LOADING)
    # 1.0 m at 0.2 m/s = 5.0 s; the station notices within one step
    assert station.time == pytest.approx(5.0, abs=0.1)
    assert station.current_block is block
    assert arm.is_moving  # on its way to the bench


def test_unreachable_layout_rejected():
    with pytest.raises(ValueError):
        StationController(Conveyor(), Arm(ArmParams()), [TorqueStep()], BayesianRule(),
                          random.Random(1), StationLayout(bench=(2.0, 0.0)))



def no_noise_steps() -> list:
    """The four steps with sigma = 0, so readings are exactly the good or faulty mean."""
    classes = [TorqueStep, BacklashStep, FrictionStep, TemperatureStep]
    return [c(StepSpec(TEST_SPECS[c.name]["good_mean"], TEST_SPECS[c.name]["bad_mean"], 0.0))
            for c in classes]


def station_with_one_block(block: Block, arm: Arm) -> StationController:
    """A station with one block on the belt and noise-free test steps."""
    conveyor = Conveyor(length=1.0, speed=0.2)
    conveyor.put(block)
    return StationController(conveyor, arm, no_noise_steps(), BayesianRule(), random.Random(1))


def test_arm_at_bench_starts_testing():
    arm = Arm(ArmParams())
    station = station_with_one_block(Block(1), arm)
    run_until(station, State.TESTING)
    # Loading starts at 5.0 s; pick -> bench turns the shoulder 1.647 rad at 2 rad/s
    # = 0.82 s, which is 9 steps of 0.1 s, so testing starts at about 5.9 s
    assert station.time == pytest.approx(5.9, abs=0.1)
    assert arm.position == pytest.approx((0.2, 0.7), abs=1e-9)


def test_good_block_gets_one_good_reading_per_step():
    station = station_with_one_block(Block(2), Arm(ArmParams()))
    run_until(station, State.DECIDING)
    assert station.readings == (("torque", 10.0), ("backlash", 1.0),
                                ("friction", 0.30), ("temperature", 20.0))


def test_faulty_block_reads_bad_only_on_its_faulty_test():
    station = station_with_one_block(Block(3, {"friction"}), Arm(ArmParams()))
    run_until(station, State.DECIDING)
    assert dict(station.readings) == {"torque": 10.0, "backlash": 1.0,
                                      "friction": 0.60, "temperature": 20.0}



class AlwaysUnsure(DecisionRule):
    """A stand-in rule for testing: it never makes up its mind."""

    def _judge_test(self, values: list[float], spec: dict) -> str:
        return "CONTINUE"


def test_good_block_passes_first_time():
    arm = Arm(ArmParams())
    station = station_with_one_block(Block(4), arm)
    run_until(station, State.SORTING)
    assert station.verdict == "PASS"
    assert station.retests == 0
    assert station.time == pytest.approx(6.1, abs=0.1)  # deciding at 6.0, sorting one step later
    assert arm.is_moving  # on its way to the pass bin


def test_faulty_block_needs_a_retest_then_fails():
    # One friction reading at the faulty mean gives P(faulty) of about 54%: not sure,
    # so the Bayesian rule asks again. After two such readings it is about 99%: FAIL.
    station = station_with_one_block(Block(5, {"friction"}), Arm(ArmParams()))
    run_until(station, State.SORTING)
    assert station.retests == 1
    assert len(station.readings) == 8  # two rounds of four tests
    assert station.verdict == "FAIL"


def test_still_unsure_after_retest_is_failed():
    conveyor = Conveyor()
    conveyor.put(Block(6))
    station = StationController(conveyor, Arm(ArmParams()), no_noise_steps(), AlwaysUnsure(),
                                random.Random(1))
    run_until(station, State.SORTING)
    assert station.retests == StationController.MAX_RETESTS
    assert station.verdict == "FAIL"



def test_sorted_unit_is_logged_and_station_goes_back_to_idle():
    station = station_with_one_block(Block(8), Arm(ArmParams()))
    run_until(station, State.SORTING)
    run_until(station, State.IDLE)
    (result,) = station.results  # exactly one record
    assert result.block_id == 8
    assert result.verdict == "PASS"
    assert result.correct
    assert len(result.readings) == 4
    # picked up at 5.0 s; bench -> pass bin turns the shoulder 1.305 rad = 0.65 s,
    # so it lands at about 6.1 + 0.7 = 6.8 s
    assert result.started == pytest.approx(5.0, abs=0.1)
    assert result.finished == pytest.approx(6.8, abs=0.1)
    assert station.current_block is None


def test_three_units_end_to_end():
    """Milestone 1: units flow from the belt through testing into the right bins."""
    conveyor = Conveyor()
    blocks = [Block(1), Block(2, {"torque"}), Block(3)]
    station = StationController(conveyor, Arm(ArmParams()), no_noise_steps(), BayesianRule(),
                                random.Random(1))
    fed = 0
    while len(station.results) < 3 and station.time < 120:
        # feed a new block every 4 s, like units arriving from the line
        if fed < len(blocks) and station.time >= 4.0 * fed:
            conveyor.put(blocks[fed])
            fed += 1
        station.step(0.1)
    assert [r.block_id for r in station.results] == [1, 2, 3]
    assert [r.verdict for r in station.results] == ["PASS", "FAIL", "PASS"]
    assert [r.retests for r in station.results] == [0, 1, 0]
    assert all(r.correct for r in station.results)