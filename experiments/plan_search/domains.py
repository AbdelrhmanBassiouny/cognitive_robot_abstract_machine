"""
The planning domains the search is tried on, next to the blocks world of the planning
tests: the same blocks world with a derived fact, and a robot that carries boxes between
rooms up to a load limit.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.factories import (
    ConditionType,
    and_,
    exists,
    not_,
    variable,
)
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.effect import Assignment, Effect
from krrood.symbol_graph.symbol_graph import Symbol

from test.krrood_test.dataset.stacking_blocks import StackingBlock, StackingTable

# %% a blocks world whose clear blocks are derived


def nothing_rests_on(block: StackingBlock) -> ConditionType:
    """
    :param block: A block, or an expression for one.
    :return: The condition that no block rests on it, read from what blocks rest on.
    """
    other = variable(StackingBlock)
    return not_(exists(other, other.support == block))


@dataclass(kw_only=True)
class StackOnFreeBlock(AssertiveKnowledgeAction):
    """
    Moves a block nothing rests on onto another one.
    """

    block: StackingBlock
    """
    The block that moves.
    """

    target: StackingBlock
    """
    The block it is put on.
    """

    def precondition(self) -> ConditionType:
        return and_(
            self.block != self.target,
            nothing_rests_on(self.block),
            nothing_rests_on(self.target),
        )

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.block.support == self.target)]


@dataclass(kw_only=True)
class PutFreeBlockOnTable(AssertiveKnowledgeAction):
    """
    Moves a block nothing rests on from another block onto the table.
    """

    block: StackingBlock
    """
    The block that moves.
    """

    table: StackingTable
    """
    The table it is put on.
    """

    def precondition(self) -> ConditionType:
        return and_(self.block.support != self.table, nothing_rests_on(self.block))

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.block.support == self.table)]


# %% a robot that carries boxes


@dataclass(kw_only=True, eq=False)
class BoxPlace(Symbol):
    """
    Where a box can be.
    """

    name: str
    """
    The name of the place.
    """


@dataclass(kw_only=True, eq=False)
class Room(BoxPlace):
    """
    A room the robot can drive to.
    """


@dataclass(kw_only=True, eq=False)
class CarryingRobot(BoxPlace):
    """
    A robot that carries boxes up to a load limit.
    """

    room: Room
    """
    The room the robot is in.
    """

    load: int
    """
    The weight of what the robot carries.
    """

    load_limit: int
    """
    The most weight the robot can carry.
    """


@dataclass(kw_only=True, eq=False)
class Box(Symbol):
    """
    A box in a room or on the robot.
    """

    name: str
    """
    The name of the box.
    """

    weight: int
    """
    The weight of the box.
    """

    place: BoxPlace
    """
    Where the box is.
    """


@dataclass(kw_only=True)
class Drive(AssertiveKnowledgeAction):
    """
    Drives the robot to another room.
    """

    robot: CarryingRobot
    """
    The robot that drives.
    """

    room: Room
    """
    The room it drives to.
    """

    def precondition(self) -> ConditionType:
        return self.robot.room != self.room

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.robot.room == self.room)]


@dataclass(kw_only=True)
class PickUp(AssertiveKnowledgeAction):
    """
    Loads a box of the robot's room that keeps the load within the limit.
    """

    robot: CarryingRobot
    """
    The robot that takes the box.
    """

    box: Box
    """
    The box.
    """

    def precondition(self) -> ConditionType:
        return and_(
            self.box.place == self.robot.room,
            self.robot.load + self.box.weight <= self.robot.load_limit,
        )

    def effects(self) -> list[Effect]:
        return [
            Assignment(fact=self.box.place == self.robot),
            Assignment(fact=self.robot.load == self.robot.load + self.box.weight),
        ]


@dataclass(kw_only=True)
class PutDown(AssertiveKnowledgeAction):
    """
    Leaves a carried box in the robot's room.
    """

    robot: CarryingRobot
    """
    The robot that carries the box.
    """

    box: Box
    """
    The box.
    """

    def precondition(self) -> ConditionType:
        return self.box.place == self.robot

    def effects(self) -> list[Effect]:
        return [
            Assignment(fact=self.box.place == self.robot.room),
            Assignment(fact=self.robot.load == self.robot.load - self.box.weight),
        ]
