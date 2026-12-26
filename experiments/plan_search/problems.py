"""
The problems of the plain Python search as objects, actions, a start state and a goal of
the planning backend.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from typing_extensions import Any

from krrood.entity_query_language.factories import (
    ConditionType,
    a,
    exists,
    for_all,
    literal,
    variable,
)
from krrood.entity_query_language.query.match import Match
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.state import State
from krrood.symbol_graph.symbol_graph import SymbolGraph

from plan_search.domains import (
    Box,
    CarryingRobot,
    Drive,
    PickUp,
    PutDown,
    PutFreeBlockOnTable,
    Room,
    StackOnFreeBlock,
    nothing_rests_on,
)
from plan_search.planning_backend import Plan
from plan_search.reference_search import (
    ReferenceProblem,
    ReferenceStacking,
    ReferenceTransport,
)
from test.krrood_test.dataset.stacking_blocks import (
    MoveToTable,
    Stack,
    StackingBlock,
    StackingTable,
)

# %% any domain


@dataclass(kw_only=True)
class PlanningProblem(ABC):
    """
    A problem for the backend that is built from a plain Python one.

    Building it forgets the objects of every problem built before, over which the
    parameters of actions would range too.
    """

    reference: ReferenceProblem
    """
    The plain Python problem.
    """

    objects_start_elsewhere: bool = False
    """
    Whether the live objects are in another situation than the start state, which then
    states the difference.
    """

    def __post_init__(self) -> None:
        SymbolGraph.clear()
        self.build_objects()

    @abstractmethod
    def build_objects(self) -> None:
        """
        Builds the objects of the problem.
        """

    @property
    @abstractmethod
    def action_types(self) -> tuple[type[AssertiveKnowledgeAction], ...]:
        """
        :return: The actions of the domain.
        """

    @abstractmethod
    def start_facts(self) -> list[ConditionType]:
        """
        :return: The facts that hold at the start.
        """

    @abstractmethod
    def goal(self) -> list[ConditionType]:
        """
        :return: The conditions that have to hold in the end.
        """

    @abstractmethod
    def reference_action(self, *, action: Any) -> tuple:
        """
        :param action: A ground action of the backend.
        :return: The plain Python problem's tuple for it.
        """

    def start_state(self) -> State:
        """
        :return: The state to start in.
        """
        if self.objects_start_elsewhere:
            return State().add_facts(*self.start_facts())
        return State()

    def query(self) -> Match[Plan]:
        """
        :return: The query of the plans that reach the goal.
        """
        goal = self.goal()
        return a(Plan).where(*goal) if goal else a(Plan)


# %% the blocks world


@dataclass(kw_only=True)
class StackingProblem(PlanningProblem):
    """
    A blocks world whose blocks store whether they are clear.
    """

    reference: ReferenceStacking
    table: StackingTable = field(init=False)
    """
    The table.
    """

    blocks: list[StackingBlock] = field(init=False)
    """
    The blocks, in the order of the plain Python problem.
    """

    def build_objects(self) -> None:
        self.table = StackingTable(name="table")
        self.blocks = [
            StackingBlock(name=f"block {position}", support=self.table)
            for position in range(len(self.reference.supports))
        ]
        if self.objects_start_elsewhere:
            return
        for block, support in zip(self.blocks, self.reference.supports):
            block.support = self.surface(position=support)
            block.support.clear = support == -1

    def surface(self, *, position: int) -> StackingBlock | StackingTable:
        """
        :param position: The position of a block, or -1.
        :return: That block, or the table.
        """
        return self.table if position == -1 else self.blocks[position]

    @property
    def action_types(self) -> tuple[type[AssertiveKnowledgeAction], ...]:
        return Stack, MoveToTable

    def start_facts(self) -> list[ConditionType]:
        supports = self.reference.supports
        return [
            literal(block).support == self.surface(position=support)
            for block, support in zip(self.blocks, supports)
        ] + [
            literal(block).clear == (position not in supports)
            for position, block in enumerate(self.blocks)
        ]

    def goal(self) -> list[ConditionType]:
        return [
            literal(self.blocks[block]).support == self.surface(position=support)
            for block, support in self.reference.goal_supports
        ] + [
            literal(self.blocks[block]).clear == True
            for block in self.reference.goal_free_blocks
        ]

    def reference_action(self, *, action: Any) -> tuple:
        if isinstance(action, (MoveToTable, PutFreeBlockOnTable)):
            return self.blocks.index(action.block), -1
        return self.blocks.index(action.block), self.blocks.index(action.target)


@dataclass(kw_only=True)
class DerivedStackingProblem(StackingProblem):
    """
    A blocks world in which a block is clear where nothing rests on it.
    """

    @property
    def action_types(self) -> tuple[type[AssertiveKnowledgeAction], ...]:
        return StackOnFreeBlock, PutFreeBlockOnTable

    def start_facts(self) -> list[ConditionType]:
        return super().start_facts()[: len(self.blocks)]

    def goal(self) -> list[ConditionType]:
        free_blocks = self.reference.goal_free_blocks
        stored = super().goal()
        return stored[: len(stored) - len(free_blocks)] + [
            nothing_rests_on(literal(self.blocks[block])) for block in free_blocks
        ]


# %% the robot that carries boxes


@dataclass(kw_only=True)
class TransportProblem(PlanningProblem):
    """
    A robot that carries boxes between rooms.
    """

    reference: ReferenceTransport
    rooms: list[Room] = field(init=False)
    """
    The rooms.
    """

    robot: CarryingRobot = field(init=False)
    """
    The robot.
    """

    boxes: list[Box] = field(init=False)
    """
    The boxes, in the order of the plain Python problem.
    """

    def build_objects(self) -> None:
        problem = self.reference
        self.rooms = [
            Room(name=f"room {position}") for position in range(problem.number_of_rooms)
        ]
        self.robot = CarryingRobot(
            name="robot", room=self.rooms[0], load=0, load_limit=problem.load_limit
        )
        self.boxes = [
            Box(name=f"box {position}", weight=weight, place=self.rooms[0])
            for position, weight in enumerate(problem.weights)
        ]
        if self.objects_start_elsewhere:
            return
        self.robot.room = self.rooms[problem.robot_room]
        self.robot.load = problem.load(box_rooms=problem.box_rooms)
        for box, room in zip(self.boxes, problem.box_rooms):
            box.place = self.robot if room == -1 else self.rooms[room]

    @property
    def action_types(self) -> tuple[type[AssertiveKnowledgeAction], ...]:
        return Drive, PickUp, PutDown

    def start_facts(self) -> list[ConditionType]:
        problem = self.reference
        return [
            literal(self.robot).room == self.rooms[problem.robot_room],
            literal(self.robot).load == problem.load(box_rooms=problem.box_rooms),
            *(
                literal(box).place == (self.robot if room == -1 else self.rooms[room])
                for box, room in zip(self.boxes, problem.box_rooms)
            ),
        ]

    def goal(self) -> list[ConditionType]:
        problem = self.reference
        box = variable(Box)
        conditions = [
            literal(self.boxes[position]).place == self.rooms[room]
            for position, room in problem.goal_rooms
        ]
        if problem.goal_room_of_every_box is not None:
            room = self.rooms[problem.goal_room_of_every_box]
            conditions.append(for_all(box, box.place == room))
        if problem.goal_room_of_some_box is not None:
            room = self.rooms[problem.goal_room_of_some_box]
            conditions.append(exists(box, box.place == room))
        if problem.goal_minimum_load:
            conditions.append(literal(self.robot).load >= problem.goal_minimum_load)
        return conditions

    def reference_action(self, *, action: Any) -> tuple:
        if isinstance(action, Drive):
            return "Drive", self.rooms.index(action.room)
        return type(action).__name__, self.boxes.index(action.box)
