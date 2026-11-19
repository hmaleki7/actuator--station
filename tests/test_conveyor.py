"""Test for Conveyor"""
import pytest
from station.conveyor import Conveyor
from station.block import Block

def test_fields():
    """An empty conveyor has no block to take off, so pop ready should return None"""
    conveyor = Conveyor()
    assert conveyor.pop_ready() is None



def test_block_arrival_time():
    """A block needs length / speed = 5 s (1/0.2) to reach the end: not ready at 4.9 s, ready at 5.0 s."""
    conveyor = Conveyor()
    block = Block(1, False)
    conveyor.put(block)
    for i in range(49): # 49 ticks of 0.1 s = 4.9 s
        conveyor.tick(0.1)
    assert conveyor.pop_ready() is None
    conveyor.tick(0.1) #now 5.0 s
    assert conveyor.pop_ready() is block

def test_blocks_never_overlap():
    """Two blocks on the belt never get closer than spacing, even once they queue at the end."""
    conveyor = Conveyor()
    block1 = Block(1, False)
    conveyor.put(block1)
    for _ in range(10):   # after 1 second block 1 is at 0.2 m
        conveyor.tick(0.1)
    block2 = Block(2, False)
    conveyor.put(block2)
    for _ in range(100):
        conveyor.tick(0.1)
        p1 =  conveyor.blocks[0].x
        p2 = conveyor.blocks[1].x
        gap = p1-p2
        assert gap >= conveyor.spacing - 1e-9

def test_blocks_remain_inorder():
    """Blocks should come off like FIFO"""
    conveyor = Conveyor()
    block1 = Block(1, False)
    conveyor.put(block1)
    for _ in range(100):   # after 10 seconds, block 1 is at the end of the belt
        conveyor.tick(0.1)
    block2 = Block(2, False)
    conveyor.put(block2)
    for _ in range(120):   # after 12 seconds block 2 has queued behind block 1
        conveyor.tick(0.1)
    assert conveyor.pop_ready() is block1  #block one was put on first so it should be first one out
    for _ in range(10):    # block 2 travels the distance it needs to travel to get to the end of the convyor (0.15m)
        conveyor.tick(0.1)
    assert conveyor.pop_ready() is block2

def  test_blocks_cantGo_pass_belt():
    """A block stops at the end of the belt, and the block behind it stops one spacing back."""
    conveyor = Conveyor()
    block1 = Block(1, False)
    conveyor.put(block1)
    for _ in range(200):   # 20 s, far longer than what is needed to reach the end (5s)
        conveyor.tick(0.1)
        assert block1.x <= conveyor.length + 1e-9
    block2 = Block(2, False)
    conveyor.put(block2)
    for _ in range(200):   # block 2 has time to catch up
        conveyor.tick(0.1)
        # block 2 never passes the spot one spacing behind block 1
        assert block2.x <= conveyor.length + 1e-9 

    assert block1.x == pytest.approx(conveyor.length)  # block 1 is still at the end
    assert block2.x == pytest.approx(0.85)  # block 2 queued behind it (1.0 - 0.15)        



### A test for two blocks should never over lap each other
### Blocks should stay in order
### a block never goes past the end of the belt
### Pop ready returns none while the front block is still moving with a block, say 0.5m
### put alwyas places a bloc at x =00 even if the block has  a different x before