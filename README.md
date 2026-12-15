# Actuator End-of-Line Test Station Simulator

A Python simulation of the last station on a production line for robot joint actuators. Units ride a conveyor to a test bench, get measured, and a decision rule judges whether each one passes or fails.

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install pytest
```

Requires Python 3.9 or newer and pytest 7 or newer.

## Running the tests

From the project root, with the venv active:

```
pytest
```

`pytest.ini` points pytest at `src/`, so the tests can import the `station` package.

## Project structure

```
actuator--station/
  pytest.ini
  src/station/
    __init__.py
    block.py        # one actuator unit
    conveyor.py     # belt that moves units to the bench
    rules.py        # decision rules (in progress)
  tests/
    test_block.py
    test_conveyor.py
```

## How it works

### Block (`block.py`)

One actuator unit travelling through the station.

| Field | Meaning |
| --- | --- |
| `id` | Unit number (read only) |
| `is_bad` | Hidden truth: whether the unit is defective (read only). Only the test steps use it to produce readings; the decision rules never see it. |
| `x`, `y` | Position in metres |

### Conveyor (`conveyor.py`)

A belt of fixed length that moves blocks along `x` at a constant speed.

- `put(block)` places a block at the start of the belt (`x = 0`).
- `tick(dt)` moves every block forward by `speed × dt`. A block stops at the end of the belt, and blocks behind it queue up, always keeping at least `spacing` between them.
- `pop_ready()` hands over the front block once it reaches the end of the belt, otherwise returns `None`.

Blocks are kept in arrival order: index 0 is the front of the belt.

Default settings: length 1.0 m, speed 0.2 m/s, spacing 0.15 m. A block put on an empty belt reaches the end after 5 s.

### Decision rules (`rules.py`)

Judges a unit's test readings as PASS, FAIL or CONTINUE (test again). In progress; currently uses the torque test only.

**Sensor noise and the bell curve.** No sensor is perfect: measuring the same unit twice gives slightly different numbers. That error comes from many small random effects added together (electrical noise, vibration, temperature, gripper position), and many small random errors add up to a bell-shaped (normal) distribution. Most readings land near the unit's true value, fewer land far away, and the spread is symmetric. This is the standard model for measurement noise.

The spread is set by sigma (σ). For any bell curve, about 68% of readings fall within ±1σ of the true value, 95% within ±2σ, and 99.7% within ±3σ.

**`normal_pdf(x, mean, sigma)`** returns the probability density of a reading `x`:

```
pdf(x) = 1 / (σ·√(2π)) · exp(−(x − μ)² / (2σ²))
```

It is large when `x` is close to `mean` and near zero when it is far away. The rule calls it twice per reading, once with the good-unit mean and once with the bad-unit mean, to see which kind of unit the reading fits better.

**Placeholder numbers (torque test):**

| Constant | Value | Meaning |
| --- | --- | --- |
| `GOOD_MEAN` | 10.0 N·m | Average reading of a good unit |
| `BAD_MEAN` | 8.5 N·m | Average reading of a bad unit |
| `SIGMA` | 0.5 N·m | Sensor noise |
| `PRIOR_BAD` | 0.05 | Share of units that are bad before testing (5%) |

**Worked example.** A reading of 9.0 N·m:

| | Distance from mean | pdf |
| --- | --- | --- |
| Good unit (10.0) | 2σ | 0.108 |
| Bad unit (8.5) | 1σ | 0.484 |

The reading fits a bad unit about 4.5 times better than a good one. A reading of 9.25 sits exactly halfway, scores the same on both, and tells us nothing, so the unit would be tested again.

## Tests

| File | What it checks |
| --- | --- |
| `test_block.py` | Fields are stored, default position is (0, 0), `id` is read only |
| `test_conveyor.py` | Empty belt returns `None`, arrival time, blocks never overlap, blocks stay in order, blocks stop at the end and queue |

Current status: 8 passed.
