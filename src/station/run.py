"""Run the whole station for a number of units.

A Feeder puts a new block from the UnitGenerator onto the belt every few seconds,
like units arriving from the assembly line. run_station() builds every part, runs
until the requested number of units has been sorted, and returns their records.

Run from the src folder:   python -m station.run
"""

from __future__ import annotations

import random

from station.arm import Arm, ArmParams
from station.controller import StationController, UnitResult
from station.conveyor import Conveyor
from station.generator import UnitGenerator
from station.kpis import compute_kpis
from station.rules import BayesianRule, DecisionRule, FixedThresholdRule, SPRTRule
from station.steps import BacklashStep, FrictionStep, TemperatureStep, TorqueStep
from station.cost import count_outcomes, total_cost


class Feeder:
    """Puts a new block on the conveyor every `interval` seconds, the first at t = 0."""

    def __init__(self, conveyor: Conveyor, generator: UnitGenerator, interval: float,
                 max_units: int) -> None:
        """Set up the feeder.

        Args:
            conveyor: the belt to put blocks on.
            generator: where new blocks come from.
            interval: seconds between blocks.
            max_units: stop after this many blocks.

        Raises:
            ValueError: if interval is not positive.
        """
        if interval <= 0:
            raise ValueError("interval must be positive")
        self._conveyor = conveyor
        self._generator = generator
        self._interval = interval
        self._max_units = max_units
        self._fed = 0  # blocks put on the belt so far

    @property
    def fed(self) -> int:
        """How many blocks have been put on the belt so far (read-only)."""
        return self._fed

    def update(self, now: float) -> None:
        """Put on every block that is due by time `now` (block k is due at k * interval)."""
        # The small 1e-9 stops rounding (e.g. 3.9999999) from delaying a block by a step
        while self._fed < self._max_units and now >= self._fed * self._interval - 1e-9:
            self._conveyor.put(self._generator.next_block())
            self._fed += 1


def run_station(n_units: int, rule: DecisionRule, seed: int = 1, interval: float = 4.0,
                dt: float = 0.1, time_limit: float = 100_000.0,
                max_retests: int = 1) -> tuple[UnitResult, ...]:
    """Run the station until n_units have been sorted and return their records.

    Args:
        n_units: how many units to run through.
        rule: the decision rule to use.
        seed: random seed, so the same seed gives exactly the same run.
        interval: seconds between units arriving on the belt.
        dt: simulation time step in seconds.
        time_limit: give up after this much simulated time, in case something is stuck.
        max_retests: how many extra rounds of testing a unit may get before it is failed.

    Raises:
        RuntimeError: if the units are not all sorted within time_limit.
    """
    # Two separate random generators: one decides which units are faulty, the other makes
    # the sensor noise. Rules that retest draw more noise, but the units stay the same,
    # so every rule is judged on exactly the same units for a given seed.
    unit_rng = random.Random(seed)
    noise_rng = random.Random(seed + 10_000)
    conveyor = Conveyor()
    steps = [TorqueStep(), BacklashStep(), FrictionStep(), TemperatureStep()]
    station = StationController(conveyor, Arm(ArmParams()), steps, rule, noise_rng, max_retests= max_retests)
    feeder = Feeder(conveyor, UnitGenerator(unit_rng), interval, n_units)

    while len(station.results) < n_units:
        if station.time > time_limit:
            raise RuntimeError(f"only {len(station.results)} of {n_units} units done "
                               f"after {time_limit} s")
        feeder.update(station.time)
        station.step(dt)
    return station.results


if __name__ == "__main__":
    N_UNITS, SEED = 5000, 1
    print(f"{N_UNITS} units, seed {SEED}, same units for every rule\n")
    print(f"{'rule':<20}{'max retests':>12}{'yield':>7}{'escapes':>9}{'false scraps':>15}"
          f"{'retests/unit':>14}{'cost':>8}{'cost/unit':>11}{'cycle s':>9}")
    for max_retests in (1,2,3,4):
        for rule in (FixedThresholdRule(), BayesianRule(), SPRTRule()):
            results = run_station(N_UNITS, rule, seed=SEED, max_retests=max_retests)
            k = compute_kpis(results)
            cost = total_cost(count_outcomes(results))
            print(f"{type(rule).__name__:<20}{max_retests:>12}{k.yield_rate:>7.1%}"
                f"{k.escapes:>4} of {k.faulty_units:<2}"
                f"{k.false_scraps:>7} ({k.false_scrap_rate:5.1%})"
                f"{k.retests_per_unit:>14.2f}{cost:>8.0f}{cost / N_UNITS:>11.2f}"
                f"{k.mean_cycle_time:>9.2f}")