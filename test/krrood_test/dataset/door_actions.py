"""
Mimics of a door and knowledge actions on it that state their precondition and effects
as plain Python values instead of query expressions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from krrood.knowledge_action import KnowledgeAction

# %% doors


@dataclass(kw_only=True, eq=False)
class HingedDoor:
    """
    A door that is open by some angle.

    Compared by identity, as a planning domain's objects are.
    """

    opening_angle: float = 0.0
    """
    The angle between the door and its frame, in radians.
    """


@dataclass(kw_only=True)
class OpeningAngleChange:
    """
    An effect that gives a door another opening angle.
    """

    door: HingedDoor
    """
    The door that moves.
    """

    new_opening_angle: float
    """
    The opening angle after the action, in radians.
    """


# %% knowledge actions


@dataclass(kw_only=True)
class OpenDoor(KnowledgeAction[bool, OpeningAngleChange]):
    """
    Opens a door further.
    """

    door: HingedDoor
    """
    The door that is opened.
    """

    target_opening_angle: float
    """
    The opening angle the door is brought to, in radians.
    """

    duration: float = field(init=False, default=1.0)
    """
    How long the opening takes, in seconds; a field that is no parameter.
    """

    def precondition(self) -> bool:
        return self.door.opening_angle < self.target_opening_angle

    def effects(self) -> list[OpeningAngleChange]:
        return [
            OpeningAngleChange(
                door=self.door, new_opening_angle=self.target_opening_angle
            )
        ]


@dataclass(kw_only=True, frozen=True)
class CloseDoor(KnowledgeAction[bool, OpeningAngleChange]):
    """
    Closes a door, as an action that cannot be changed once built.
    """

    door: HingedDoor
    """
    The door that is closed.
    """

    def precondition(self) -> bool:
        return self.door.opening_angle > 0.0

    def effects(self) -> list[OpeningAngleChange]:
        return [OpeningAngleChange(door=self.door, new_opening_angle=0.0)]
