"""Figures for the report: cost against escape price, and monitor drift."""
"""Figures for the report: cost against escape price, and monitor drift."""

import random

import matplotlib.pyplot as plt

from station.cost import count_outcomes, total_cost
from station.monitors import CusumMonitor, EWMAMonitor, first_alarm_batches
from station.rules import BayesianRule, FixedThresholdRule, SPRTRule
from station.run import run_station


def plot_cost_vs_escape_price(n_units: int = 1000, seed: int = 1, max_retests: int = 3,
                              out_file: str = "cost_vs_escape_price.png") -> None:
    """Plot each rule's cost per unit as the price of an escape changes.

    Each rule runs once on the same units. Its outcome counts are then priced
    with many escape costs, so the lines show which rule is cheapest at which
    price. A false scrap always costs the default scrap price.

    Args:
        n_units: how many units to run per rule.
        seed: random seed, so the plot can be repeated exactly.
        max_retests: extra rounds of testing each unit may get.
        out_file: where to save the picture.
    """
    rules = [FixedThresholdRule(), BayesianRule(), SPRTRule()]

    counts_by_rule = {}
    for rule in rules:
        results = run_station(n_units, rule, seed=seed, max_retests=max_retests)
        counts_by_rule[type(rule).__name__] = count_outcomes(results)

    escape_prices = list(range(0, 201, 5))
    for name, counts in counts_by_rule.items():
        cost_per_unit = [total_cost(counts, escape_cost=price) / n_units
                         for price in escape_prices]
        plt.plot(escape_prices, cost_per_unit, label=name)

    plt.xlabel("price of an escape")
    plt.ylabel("cost per unit")
    plt.title(f"Cost per unit vs escape price ({n_units} units, max retests {max_retests})")
    plt.legend()
    plt.savefig(out_file, dpi=150)
    plt.close()


def plot_monitor_drift(n_batches: int = 60, drift_start: int = 30,
                       drift_per_batch: float = 0.02, sigma_batch: float = 0.112,
                       seed: int = 1, out_file: str = "monitor_drift.png") -> None:
    """Plot synthetic batch means with a slow torque drop and the first alarms.

    The first batches are on target (torque 10.0). After drift_start the true
    mean falls by drift_per_batch each batch. Both monitors read the same batch
    means, and a dashed line marks the batch where each one first alarms.

    Args:
        n_batches: how many batch means to make.
        drift_start: the number of on-target batches before the drop begins.
        drift_per_batch: how much the true mean falls each batch once drifting.
        sigma_batch: spread of one batch mean (0.5 / sqrt(20) for batches of 20).
        seed: random seed, so the plot can be repeated exactly.
        out_file: where to save the picture.
    """
    rng = random.Random(seed)
    means = []
    for i in range(n_batches):
        drop = max(0, i - drift_start) * drift_per_batch
        means.append(rng.gauss(10.0 - drop, sigma_batch))

    alarms = first_alarm_batches(means, {"EWMA": EWMAMonitor(), "CUSUM": CusumMonitor()})

    plt.plot(range(1, n_batches + 1), means, "o-", color="gray", label="batch mean torque")
    plt.axvline(drift_start + 1, linestyle=":", color="black", label="drift starts")
    styles = {"EWMA": ("tab:blue", "-", 3), "CUSUM": ("tab:red", "--", 1.5)}
    for name, batch in alarms.items():
        if batch is not None:
            color, linestyle, width = styles[name]
            plt.axvline(batch, color=color, linestyle=linestyle, linewidth=width,
                        label=f"{name} first alarm (batch {batch})")

    plt.xlabel("batch number")
    plt.ylabel("mean torque")
    plt.title("EWMA and CUSUM on a slow torque drop")
    plt.legend()
    plt.savefig(out_file, dpi=150)
    plt.close()


if __name__ == "__main__":
    plot_cost_vs_escape_price(n_units=5000, max_retests=3)
    plot_monitor_drift(drift_per_batch=0.02)