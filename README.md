# Actuator End-of-Line Test Station Simulator
# Hirad Maleki (#46175600) – GitHub: hmaleki7
# Chris Vattathichirayil (#87106605) – GitHub: chriskvattath
A discrete-time Python simulator of an end-of-line (EOL) test station for robot joint actuators. Units arrive on a conveyor, a two-link planar arm loads each one onto a test bench, and four test steps (torque, backlash, friction, thermal) return noisy measurements of each unit’s hidden condition. A decision rule classifies the unit as pass, fail or retest, the arm sorts it into a bin, and every result is logged to a database. Drift monitors detect a supplier shift, and repeated simulation runs compare the decision rules on cost, bench time and error rates. The system combines robotics, sensing, sequential control and statistical decision-making in one mechatronic application.

## How to run

```
python -m venv .venv
.venv\Scripts\Activate.ps1          
pip install pytest matplotlib
pytest                              # run all tests (from the project folder)
cd src
python -m station.run               # compare the three decision rules on 5000 units
python -m station.plots             # make the report figures 
```

## How a run works

`run.py` is the entry point: it builds every part with one seed (one random
generator for the units, a separate one for sensor noise, so every rule is judged
on the same units), runs the controller until N units are sorted, and returns
their records. 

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

| `contracts.py` | Shared agreements: `Verdict`, `Reading(name, value)`, `TestStep` base class, the `TEST_SPECS` numbers table |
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

Tests for each file are in `tests/`.

# Expected output
5000 units, seed 1, same units for every rule

rule                 max retests  yield  escapes   false scraps  retests/unit    cost  cost/unit  cycle s
FixedThresholdRule             1  71.6%  10 of 271   1159 (24.5%)          0.00   12590       2.52     1.71
BayesianRule                   1  93.9%  36 of 271     68 ( 1.4%)          0.13    4280       0.86     1.81
SPRTRule                       1  51.2%   1 of 271   2168 (45.8%)          0.91   21780       4.36     1.84
FixedThresholdRule             2  71.6%  10 of 271   1159 (24.5%)          0.00   12590       2.52     1.71
BayesianRule                   2  95.1%  37 of 271     13 ( 0.3%)          0.16    3830       0.77     1.82
SPRTRule                       2  81.4%   0 of 271    657 (13.9%)          1.35    6570       1.31     2.01
FixedThresholdRule             3  71.6%  10 of 271   1159 (24.5%)          0.00   12590       2.52     1.71
BayesianRule                   3  95.3%  39 of 271      2 ( 0.0%)          0.17    3920       0.78     1.82
SPRTRule                       3  90.9%   1 of 271    184 ( 3.9%)          1.46    1940       0.39     2.07
FixedThresholdRule             4  71.6%  10 of 271   1159 (24.5%)          0.00   12590       2.52     1.71
BayesianRule                   4  95.2%  34 of 271      2 ( 0.0%)          0.17    3420       0.68     1.82

