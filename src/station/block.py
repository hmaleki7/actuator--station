"""Defines Block, one actuator travelling through the test station."""

class Block:
    """One actuator moving through the station.

    Each block carries a hidden truth, ``is_bad``, which says whether the
    actuator is actually defective. Decision code should never read it. Only the
    test bench (to simulate noisy readings) and the database (to score results,
    for example an escape is a bad block that passed and a false scrap is a good
    block that failed) may use it.

    The position (x, y) is in metres. The conveyor only changes x (distance
    along the belt, so it knows when the block reaches the end). The loader arm
    uses both x and y when it moves the block between the pick point, the test
    bench, the pass bin and the fail bin.

    Attributes:
        x: Position along the x axis, in metres.
        y: Position along the y axis, in metres.
    """
    def __init__(self, id: int, is_bad: bool, x: float = 0.0, y: float = 0.0):
        """Creates a block at the given position.

            Args:
                id: Unique number identifying this block.
                is_bad: Hidden truth. True if the actuator is actually defective.
                x: Starting x position in metres. Defaults to 0.0 (start of belt).
                y: Starting y position in metres. Defaults to 0.0.
        """
        self._id = id
        self._is_bad = is_bad
        self.x = x
        self.y = y

    @property
    def id(self) -> int:
        """int: unique block numnber, read only"""
        return self._id
    @property
    def is_bad(self) -> bool:
        """bool: hidden truth, only test bench and the data base may read it"""
        return self._is_bad

   
    



