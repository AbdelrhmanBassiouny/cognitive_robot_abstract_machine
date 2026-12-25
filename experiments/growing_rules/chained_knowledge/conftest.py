"""
What the tests of the chained knowledge share.
"""

from __future__ import annotations

import pytest

from chained_lots import ChainedLot


@pytest.fixture(scope="session")
def practice_lot() -> ChainedLot:
    """
    :return: A practice lot as it was saved; it is never counted.
    """
    return ChainedLot.load(lot_number=101)
