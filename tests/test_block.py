import pytest
from station.block import Block
def test_fields():
    """A new block remembers the id and the hidden truth we gave it."""
    block = Block(1, {"backlash"})
    assert block.id == 1
    assert block.faults == {"backlash"}
    assert block.is_bad is True


def test_default_position():
    """A block starts at the origin when no position is given."""
    block = Block(1)
    assert block.x == 0.0
    assert block.y == 0.0


def test_id_is_read_only():
    """The id can't be changed after the block is created."""
    block = Block(1)
    with pytest.raises(AttributeError):
        block.id = 5

def test_good_block_has_no_faults():
    """A block made with no faults is a good unit."""
    block = Block(2)
    assert block.faults == set()
    assert block.is_bad is False

def test_faults_are_read_only():
    """The hidden faults can't be changed from outside the block."""
    block = Block(1, {"backlash"})
    with pytest.raises(AttributeError):
        block.faults.add("torque")   # frozenset has no add
    with pytest.raises(AttributeError):
        block.faults = {"torque"}    # no setter, so it can't be replaced either
