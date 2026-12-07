"""Key performance indicators (KPIs) for a run of the station.

The controller keeps a UnitResult record for every unit it sorts. compute_kpis()
turns a run's records into the numbers a production line reports: how many units
passed, how many mistakes were made (escapes and false scraps), how much retesting
was needed, and how fast the station works.
"""

from __future__ import annotations

from dataclasses import dataclass

from station.controller import UnitResult
from station.cost import count_outcomes

@dataclass(frozen=True)
class Kpis:
    """The headline numbers for one run of the station."""

    units: int
    passed: int
    faulty_units: int  # units that really had a fault (hidden truth)
    escapes: int  # faulty units that were passed: the costly mistake
    false_scraps: int  # good units that were failed: wasted product
    retests: int  # extra rounds of testing, over all units
    mean_cycle_time: float  # average seconds from pick-up to landing in a bin
    run_time: float  # seconds from the start of the run until the last unit was sorted

    @property
    def yield_rate(self) -> float:
        """Share of units that were passed."""
        return self.passed / self.units

    @property
    def escape_rate(self) -> float:
        """Share of faulty units that were passed (0 if there were none)."""
        return self.escapes / self.faulty_units if self.faulty_units else 0.0

    @property
    def false_scrap_rate(self) -> float:
        """Share of good units that were failed (0 if there were none)."""
        good_units = self.units - self.faulty_units
        return self.false_scraps / good_units if good_units else 0.0
  
    @property
    def failed(self) -> int:
        """Number of units that were failed."""
        return self.units - self.passed
    
    @property
    def retests_per_unit(self) -> float:
        """Average extra rounds of testing per unit."""
        return self.retests / self.units

    @property
    def throughput_per_hour(self) -> float:
        """Units sorted per hour over the whole run."""
        return self.units / self.run_time * 3600 if self.run_time > 0 else 0.0


def compute_kpis(results: tuple[UnitResult, ...]) -> Kpis:
    """Count up a run's records into its KPIs.

    Raises:
        ValueError: if there are no records.
    """
    if not results:
        raise ValueError("no results to compute KPIs from")
    counts = count_outcomes(results)
    return Kpis(
        units=len(results),
        passed=counts["good_pass"] + counts["escape"],
        faulty_units=counts["caught"] + counts["escape"],
        escapes=counts["escape"],
        false_scraps=counts["false_scrap"],
        retests=sum(r.retests for r in results),
        mean_cycle_time=sum(r.finished - r.started for r in results) / len(results),
        run_time=max(r.finished for r in results),
    )