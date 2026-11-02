"""Decision rules that judge a unit's test readings as PASS, FAIL or CONTINUE.

Readings come from the test steps (Chris this is you). On a real bench a motor drives
the actuator against a brake and a torque sensor on the output shaft measures it;
in this simulation a random number from a bell curve stands in for that sensor.
(For now only the torque test is used, with placeholder numbers until we agree on the real table.)
"""

from __future__ import annotations
import math

# Torque test numbers (placeholders)
GOOD_MEAN = 10.0   # average reading of a good unit (N·m)
BAD_MEAN = 8.5     # average reading of a bad unit (N·m)
SIGMA = 0.5        # sensor noise: no sensor is perfect, so measuring the same unit twice
                   # gives slightly different numbers; sigma is how much readings typically
                   # wobble around the unit's true value (N·m)
PRIOR_BAD = 0.05   # factory's usual defect rate: 5% of units are bad before any testing


def normal_pdf(x: float, mean: float, sigma: float) -> float:
    """Return the normal (bell curve) probability density of reading x.

    Sensor error comes from many small random things added together (electrical
    noise, vibration, temperature, gripper position). Many small random errors
    almost always add up to a bell shape: most readings land near the true value,
    fewer land far away, and it is symmetric. That makes it the standard model
    for measurement noise.

    Args:
        x: the reading from the sensor.
        mean: the average reading we expect (good or bad unit).
        sigma: the sensor noise.

    Returns:
        A big number if x is close to mean, close to zero if it is far away.
    """
    scale = 1 / (sigma * math.sqrt(2 * math.pi))   # height of the bell's peak
    return scale * math.exp(-((x - mean) ** 2) / (2 * sigma ** 2))  # shrinks as x moves away