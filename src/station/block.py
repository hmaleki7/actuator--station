"""Defines Block, one actuator travelling through the test station."""

from __future__ import annotations


class Block:
    """One actuator moving through the station.

    Each block carries a hidden truth, ``faults``: the set of tests it would
    actually fail, e.g. {"backlash"}. An empty set means the actuator is good.
    Decision code should never read it. Only the test bench (to simulate noisy
    readings) and the database (to score results, for example an escape is a bad
    block that passed and a false scrap is a good block that failed) may use it.

    The position (x, y) is in metres. The conveyor only changes x (distance
    along the belt, so it knows when the block reaches the end). The loader arm
    uses both x and y when it moves the block between the pick point, the test
    bench, the pass bin and the fail bin.

    Attributes:
        x: Position along the x axis, in metres.
        y: Position along the y axis, in metres.
    """

    def __init__(self, id: int, faults: set[str] | None = None,
                 x: float = 0.0, y: float = 0.0) -> None:
        """Creates a block at the given position.

        Args:
            id: Unique number identifying this block.
            faults: Hidden truth. Names of the tests this actuator would fail,
                e.g. {"backlash"}. Defaults to none (a good actuator).
            x: Starting x position in metres. Defaults to 0.0 (start of belt).
            y: Starting y position in metres. Defaults to 0.0.
        """
        self._id = id
        # A fresh set for each block; a shared default set would leak between blocks
        self._faults = set(faults) if faults else set()
        self.x = x
        self.y = y

    @property
    def id(self) -> int:
        """int: unique block number, read only."""
        return self._id

    @property
    def faults(self) -> frozenset[str]:
        """frozenset: hidden truth, the tests this block would fail. Read only."""
        return frozenset(self._faults)

    @property
    def is_bad(self) -> bool:
        """bool: True if the block has at least one fault. Hidden truth, read only."""
        return len(self._faults) > 0
    



