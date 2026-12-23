"""
What a step of a plan is there for, as typed objects an entity query can range over.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from math import degrees

from cramph.node import StatechartNode
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.world_description.world_entity import Body

# %% steps


@dataclass(frozen=True, kw_only=True)
class PlanStep:
    """
    One step of a plan and its place in the order of steps.
    """

    position: int
    """
    How many steps come before it.
    """

    node: StatechartNode
    """
    The step itself.
    """

    def __str__(self) -> str:
        """
        :return: The position and the type of the step.
        """
        return f"step {self.position} ({type(self.node).__name__})"


# %% what a step is there for


@dataclass(frozen=True, kw_only=True)
class Purpose(ABC):
    """
    One thing that goes differently in a plan if a step is left out.
    """

    step: PlanStep
    """
    The step that is there for it.
    """

    @abstractmethod
    def __str__(self) -> str:
        """
        :return: What would happen without the step, as a sentence.
        """


@dataclass(frozen=True, kw_only=True)
class ServesLaterStep(Purpose, ABC):
    """
    Something that goes differently while a later step runs.
    """

    later_step: PlanStep
    """
    The first later step during which it shows.
    """


@dataclass(frozen=True, kw_only=True)
class MakesPossible(ServesLaterStep):
    """
    The later step does not come to its end without the step.
    """

    def __str__(self) -> str:
        return f"Without {self.step}, {self.later_step} does not succeed."


@dataclass(frozen=True, kw_only=True)
class KeepsClear(ServesLaterStep):
    """
    Something that moves would touch something else during the later step.
    """

    moving: AbstractRobot | Body
    """
    The robot, or a thing it holds.
    """

    obstacle: Body
    """
    What would be touched.
    """

    def __str__(self) -> str:
        return (
            f"Without {self.step}, {self.moving.name.name} touches "
            f"{self.obstacle.name.name} during {self.later_step}."
        )


@dataclass(frozen=True, kw_only=True)
class KeepsUpright(ServesLaterStep):
    """
    A held object would tilt during the later step.
    """

    held: Body
    """
    The object that would tilt.
    """

    added_tilt: float
    """
    How much further it would tilt, in radians.
    """

    def __str__(self) -> str:
        return (
            f"Without {self.step}, {self.held.name.name} tilts by "
            f"{degrees(self.added_tilt):.0f} degrees more during {self.later_step}."
        )


@dataclass(frozen=True, kw_only=True)
class BringsToPlace(Purpose):
    """
    An object would end somewhere else.
    """

    brought: Body
    """
    The object that would end somewhere else.
    """

    distance: float
    """
    How far from there it would end, in meters.
    """

    def __str__(self) -> str:
        return (
            f"Without {self.step}, {self.brought.name.name} ends "
            f"{self.distance:.2f} m from where it should."
        )
