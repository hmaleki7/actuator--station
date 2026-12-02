"""Run the whole station for a number of units.

A Feeder puts a new block from the UnitGenerator onto the belt every few seconds,
like units arriving from the assembly line. run_station() builds every part, runs
until the requested number of units has been sorted, and returns their records.

Run from the src folder:   python -m station.run
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from station.arm import Arm, ArmParams
from station.controller import StationController, UnitResult
from station.conveyor import Conveyor
from station.generator import UnitGenerator
from station.rules import BayesianRule, DecisionRule, FixedThresholdRule, SPRTRule
from station.steps import BacklashStep, FrictionStep, TemperatureStep, TorqueStep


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
                dt: float = 0.1, time_limit: float = 10_000.0) -> tuple[UnitResult, ...]:
    """Run the station until n_units have been sorted and return their records.

    Args:
        n_units: how many units to run through.
        rule: the decision rule to use.
        seed: random seed, so the same seed gives exactly the same run.
        interval: seconds between units arriving on the belt.
        dt: simulation time step in seconds.
        time_limit: give up after this much simulated time, in case something is stuck.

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
    station = StationController(conveyor, Arm(ArmParams()), steps, rule, noise_rng)
    feeder = Feeder(conveyor, UnitGenerator(unit_rng), interval, n_units)

    while len(station.results) < n_units:
        if station.time > time_limit:
            raise RuntimeError(f"only {len(station.results)} of {n_units} units done "
                               f"after {time_limit} s")
        feeder.update(station.time)
        station.step(dt)
    return station.results


@dataclass(frozen=True)
class RunSummary:
    """The headline numbers for one run of the station."""

    units: int
    passed: int
    failed: int
    faulty_units: int  # units that really had a fault (hidden truth)
    escapes: int  # faulty units that were passed: the costly mistake
    false_scraps: int  # good units that were failed: wasted product
    retests: int  # extra rounds of testing, over all units
    mean_cycle_time: float  # average seconds from pick-up to landing in a bin

    @property
    def escape_rate(self) -> float:
        """Share of faulty units that were passed (0 if there were none)."""
        return self.escapes / self.faulty_units if self.faulty_units else 0.0

    @property
    def false_scrap_rate(self) -> float:
        """Share of good units that were failed (0 if there were none)."""
        good_units = self.units - self.faulty_units
        return self.false_scraps / good_units if good_units else 0.0


def summarize(results: tuple[UnitResult, ...]) -> RunSummary:
    """Count up a run's records into a RunSummary."""
    if not results:
        raise ValueError("no results to summarize")
    return RunSummary(
        units=len(results),
        passed=sum(r.verdict == "PASS" for r in results),
        failed=sum(r.verdict == "FAIL" for r in results),
        faulty_units=sum(bool(r.faults) for r in results),
        escapes=sum(bool(r.faults) and r.verdict == "PASS" for r in results),
        false_scraps=sum(not r.faults and r.verdict == "FAIL" for r in results),
        retests=sum(r.retests for r in results),
        mean_cycle_time=sum(r.finished - r.started for r in results) / len(results),
    )


if __name__ == "__main__":
    N_UNITS, SEED = 500, 1
    print(f"{N_UNITS} units, seed {SEED}, same units for every rule\n")
    print(f"{'rule':<20}{'pass':>6}{'fail':>6}{'faulty':>8}{'escapes':>9}"
          f"{'false scraps':>14}{'retests':>9}{'cycle s':>9}")
    for rule in (FixedThresholdRule(), BayesianRule(), SPRTRule()):
        s = summarize(run_station(N_UNITS, rule, seed=SEED))
        print(f"{type(rule).__name__:<20}{s.passed:>6}{s.failed:>6}{s.faulty_units:>8}"
              f"{s.escapes:>9}{s.false_scraps:>8} ({s.false_scrap_rate:5.1%})"
              f"{s.retests:>9}{s.mean_cycle_time:>9.2f}")