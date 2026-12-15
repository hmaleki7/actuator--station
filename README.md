# Actuator End-of-Line Test Station Simulator

MECH 524 term project, Chris K Vattath and Hirad Maleki. A Python simulation of a
test cell for robot joint actuators: units arrive on a conveyor, a two-link arm
loads each one onto a test bench, four noisy test steps measure it, a decision
rule says PASS, FAIL or test again, the arm sorts it into a bin, and every unit
is recorded so the rules can be compared on cost, errors and speed.

## Quick start

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # Windows PowerShell
pip install pytest matplotlib
pytest                              # run all tests (from the project folder)
cd src
python -m station.run               # compare the three decision rules on 500 units
python -m station.plots             # make the report figures (saved as .png files)
python -m station.arm_demo          # animation of the loader arm
```

## How a run works

```
run_station(n_units, rule, seed)                         run.py
  Feeder ── puts a new Block on the belt every 4 s        run.py
    └─ UnitGenerator makes Blocks with hidden faults      generator.py
  Conveyor ── moves Blocks to the pick point              conveyor.py
  StationController ── state machine, one step per dt     controller.py
     IDLE ──► LOADING ──► TESTING ──► DECIDING ──► SORTING ──► IDLE
              Arm moves    each TestStep  DecisionRule   Arm to pass
              to bench     measures once  PASS / FAIL /  or fail bin,
                                          CONTINUE=retest UnitResult saved
  returns every UnitResult ──► compute_kpis()             kpis.py
                           ──► count_outcomes(), total_cost()  cost.py
                           ──► EWMA / CUSUM drift monitors     monitors.py
                           ──► report figures                  plots.py
```

`run.py` is the entry point: it builds every part with one seed (one random
generator for the units, a separate one for sensor noise, so every rule is judged
on the same units), runs the controller until N units are sorted, and returns
their records. Run as a script, it prints a KPI table for all three rules.

## Where polymorphism is used

- **Test steps:** `TestStep` (abstract, `measure()`) → `GaussianStep` →
  `TorqueStep`, `BacklashStep`, `FrictionStep`, `TemperatureStep`.
- **Decision rules:** `DecisionRule` (abstract, `_judge_test()`) →
  `FixedThresholdRule`, `BayesianRule`, `SPRTRule`. The base class combines the
  four per-test verdicts the same way for every rule.
- The controller holds a `list[TestStep]` and one `DecisionRule` and only calls
  `measure()` and `decide()`, so any step or rule can be swapped in without
  changing the controller. `run.py` uses this to run all three rules in a loop.

## Files (`src/station/`)

| File | What it does |
|---|---|
| `contracts.py` | Shared agreements: `Verdict`, `Reading(name, value)`, `TestStep` base class, the `TEST_SPECS` numbers table, defect-rate priors |
| `block.py` | One actuator unit: id, position, hidden set of faults |
| `generator.py` | `UnitGenerator`: seeded blocks, each test faulty with about 1.27% chance (about 5% of units) |
| `conveyor.py` | Belt that carries blocks to the pick point with a minimum gap |
| `arm.py` | Two-link arm: forward/inverse kinematics, reach check, timed joint motion |
| `steps.py` | The four test steps: good or faulty mean plus Gaussian sensor noise |
| `rules.py` | Fixed-threshold, Bayesian and SPRT decision rules |
| `controller.py` | `StationController` state machine, `StationLayout`, `UnitResult` record |
| `run.py` | `Feeder`, `run_station()`, and the rule comparison script |
| `kpis.py` | `compute_kpis()`: yield, escapes, false scraps, retests, cycle time, throughput |
| `cost.py` | Scores the verdicts against the hidden truth (caught, escape, false scrap, good pass) and prices the mistakes; the base for the cost model and ROC curve |
| `monitors.py` | `EWMAMonitor` and `CusumMonitor`: watch the average reading of each batch of units, so a small lasting supplier drift shows up even when no single unit looks bad; `first_alarm_batches()` |
| `plots.py` | Report figures: each rule's cost per unit as the price of an escape changes, and monitor drift detection |
| `arm_demo.py` | Matplotlib animation of the arm (visual check only) |

Tests for each file are in `tests/`, checked against hand calculations.

Code was written with AI assistance; both authors reviewed, ran and tested it.
