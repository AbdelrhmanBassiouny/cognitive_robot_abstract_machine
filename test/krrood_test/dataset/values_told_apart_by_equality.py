"""
Classes whose fields hold values with a hash or an equality that is easily confused:
enum members of the same hash, and objects that compare only with their own kind.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

# %% enum members of the same hash


class Rotation(enum.IntEnum):
    """
    A rotation in quarter turns, where Python gives the first two the same hash.
    """

    RIGHT = -1
    BACK = -2
    LEFT = 1


@dataclass(kw_only=True)
class TurnOnTheSpot:
    """
    A turn a robot makes without driving.
    """

    rotation: Rotation
    """
    How far the robot turns.
    """

    duration: float
    """
    How long the turn takes, in seconds.
    """


# %% objects that compare only with their own kind


@dataclass(kw_only=True, eq=False)
class GridCell:
    """
    A cell of a grid, which raises when it is compared with anything but a cell.
    """

    row: int
    """
    The row of the cell.
    """

    column: int
    """
    The column of the cell.
    """

    def __eq__(self, other: GridCell) -> bool:
        return self.row == other.row and self.column == other.column

    def __hash__(self) -> int:
        return hash((self.row, self.column))
