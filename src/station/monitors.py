"""Drift monitors that watch batch averages over time.

The decision rules judge one unit at a time. A monitor watches the average
reading of each batch (say 20 units) instead, so a small, lasting drift, such
as a supplier sending slightly weaker motors, shows up even though no single
unit looks alarming.
"""

from __future__ import annotations
import math


class EWMAMonitor:
    """Watch batch averages with an exponentially weighted moving average (EWMA).

    Keeps a running average that gives recent batches more weight than old ones,
    and raises an alarm when that running average leaves a band around the target.
    """

    def __init__(self, target: float = 10.0, sigma_batch: float = 0.112,
                 lam: float = 0.2, L: float = 3) -> None:
        """Set up the monitor.

        Args:
            target: the average a healthy batch should have (10.0 N·m for torque).
            sigma_batch: the noise of one batch average, sigma / sqrt(n).
                0.5 / sqrt(20) = 0.112 for torque in batches of 20.
            lam: how much weight a new batch gets, between 0 and 1. Small is
                smooth but slow to react, large is jumpy but quick.
            L: how many "wanders" of the running average the alarm band sits
                from the target. 3 means a false alarm is rare.
        """
        self.target = target
        self.sigma_batch = sigma_batch
        self.lam = lam
        self.L = L
        # Alarm band: the running average wanders by sigma_batch * sqrt(lam / (2 - lam)),
        # and the band sits L of those wanders from the target.
        self.limit = L * sigma_batch * math.sqrt(lam / (2 - lam))
        # The running average starts on target (we assume the line begins healthy).
        self.z = target
    def update(self, batch_mean: float) -> bool:
            """Take in one batch average and return True if the monitor is in alarm.
    
            Moves the running average z toward the new batch, then checks whether
            z has left the band around the target. This changes self.z, so the
            monitor remembers the batch for next time.
    
            Args:
                batch_mean: the average reading of the latest batch (e.g. 20 units).
    
            Returns:
                True if z is farther than the limit from the target (in either
                direction), False otherwise.
            """
            # Blend: lam of the vote goes to the new batch, the rest to the old z.
            self.z = self.lam * batch_mean + (1 - self.lam) * self.z
            # Alarm if z has drifted farther than the band allows, up or down.
            return abs(self.z - self.target) > self.limit        

    def reset(self)-> None:
         """Put the running average back on target.
        Use this after an alarm has been dealt with (for example, once a
        supplier problem is fixed) so the monitor starts fresh. Only the running
        average z changes. The settings and the alarm band stay as they were.
        """
         self.z = self.target


class CusumMonitor:
    """Watch batch averages with a cumulative sum (CUSUM) of shortfalls.

    Raise an alarm when batch averages keep coming in too low, lets say we have 
    an empty bucket each batch that is too low adds a little water, and each
    good batch lets a little drain out. One bad batch won't overflow it, but a
    long run of low batches will, and then the alarm goes off.
    It only watches for drops (weaker motors). Batches that are too high do nothing.
    """

    def __init__(self, target: float = 10.0, k: float = 0.5, h: float = 5.0 , sigma_batch: float = 0.112) -> None:
        """Set up the monitor.

        Args:
            target: what a healthy batch averages (10.0 N·m for torque).
            k: how much a batch can be low and still count as normal noise.
                The bucket only fills by the amount beyond this.
            h: how full the bucket can get before the alarm goes off.
            sigma_batch: how much one batch average normally wobbles (0.112).
        """
        self.target = target
        self.k = k
        self.h = h
        self.sigma_batch = sigma_batch
        self.S = 0.0

    def update(self, batch_mean: float) -> bool:
        """Add one batch to the bucket. Return True if the alarm is on.

        The lower the batch is below target, the more the bucket fills. A good
        batch drains it a little, but never below empty.

        Args:
            batch_mean: the average reading of the newest batch.

        Returns:
            True if the bucket is fuller than h, otherwise False.
        """
        score = (self.target - batch_mean)/self.sigma_batch - self.k
        self.S = max(0.0, self.S + score)
        return self.S > self.h

    def reset(self) -> None:
        """Empty the bucket, so the monitor starts fresh after an alarm."""
        self.S = 0


    
          

if __name__ == "__main__":
    monitor = EWMAMonitor()
    print("limit:", monitor.limit)                 # about 0.112
    print("band:", monitor.target - monitor.limit, "to",
          monitor.target + monitor.limit)           # about 9.888 to 10.112
    print("starts at:", monitor.z)                  # 10.0
    print("limit with lam=0.1:", EWMAMonitor(lam=0.1).limit)   # smaller, about 0.077
    # quick sim to see if all is working
    batch_means = [10.05, 9.95, 10.08, 9.92, 10.03, 9.90,
                   9.78, 9.88, 9.83, 9.86, 9.82, 9.87]
    for i, x in enumerate(batch_means, start=1):
        alarm = monitor.update(x)
        print(i, x, round(monitor.z, 3), alarm)

