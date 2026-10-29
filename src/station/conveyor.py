"""Defines Conveyor, belt that carries blocks to the loader arm."""
from __future__ import annotations
from station.block import Block


class Conveyor:
    """A one-dimensional belt that moves blocks from x = 0 to the end of the conveyor (x = length).

    Blocks enters at the start of the belt and travels to the end at a constant
    speed. The block at the end stops and waits to get picked up by the arm, and every block
    behind it queues up, keeping a minimum safe gap (spacing) so they don't overlap.

    Attributes:
        length: Length of the belt in metres.
        speed: Belt speed in metres per second.
        spacing: Minimum gap between two blocks in metres.
        blocks: Blocks currently on the belt. Index 0 is the front block
            (furthest along), since the first block put on is the first in the line.
    """

    def __init__(self, length: float = 1.0, speed: float = 0.2, spacing: float = 0.15) -> None:
        """Creates an empty conveyor.

        Args:
            length: Belt length in metres. Defaults to 1.0.
            speed: Belt speed in metres per second. Defaults to 0.2.
            spacing: Minimum gap between blocks in metres. Defaults to 0.15.
        """
        self.length = length
        self.speed = speed
        self.spacing = spacing
        self.blocks: list[Block] = []  # empty belt, front block is index 0, it holds Block objects

    def put(self, block: Block) -> None:
        """Places a block at the start of the belt.

        Args:
            block: The block to put on the belt.
        """
        block.x = 0.0  # every block enters at the start position x = 0.0 of the belt
        self.blocks.append(block)  # newest block goes to the back of the queue

    def tick(self, dt: float) -> None:
        """Advances every block along the belt by one time step.

        Each block moves by speed * dt, but never past the end of the belt and
        never closer than spacing to the block in front of it.

        Args:
            dt: Time step in seconds.
        """
        # The front block can go as far as the end of the belt.
        limit = self.length
        for block in self.blocks:  # front of the belt first, then each block behind
            wanted_position = block.x + self.speed * dt  # old position plus distance moved
            block.x = min(wanted_position, limit)  # stop at the limit if we would pass it
            # The next block behind can go as far as this one minus the gap.
            limit = block.x - self.spacing

    def pop_ready(self) -> Block | None:
        """Removes and returns the front block if it has reached the end.

        Returns:
            The front block if it has reached the end of the belt, or None if
            the belt is empty or the front block is still travelling.
        """
        if not self.blocks:  # nothing on the belt
            return None
        front_block = self.blocks[0]  # the block furthest along the belt
        if front_block.x >= self.length:  # it has reached the end
            return self.blocks.pop(0)  # take it off the belt and give it over
        return None  # still travelling
        
        

        
                
         
