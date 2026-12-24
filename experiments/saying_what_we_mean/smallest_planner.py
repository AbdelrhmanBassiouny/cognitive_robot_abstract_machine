"""
The smallest sound planner for a goal written in EQL: breadth-first search over the states
``krrood.planning`` already has. A trial of its speed, not a proposal for the library.

    python smallest_planner.py
"""

from __future__ import annotations

import sys
import time
from collections import deque
from dataclasses import dataclass, field

from krrood.entity_query_language.factories import (
    ConditionType,
    and_,
    evaluate_condition,
    literal,
)
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.effect import Assignment, Effect
from krrood.planning.state import State
from krrood.symbol_graph.symbol_graph import Symbol

# %% a kitchen in words


@dataclass(kw_only=True, eq=False)
class Spot(Symbol):
    """
    A place things can be in or on.
    """

    name: str
    """
    Its name.
    """

    reachable: bool = True
    """
    Whether a hand can get in: false for a shut cabinet.
    """


@dataclass(kw_only=True, eq=False)
class Cabinet(Spot):
    """
    A place with a door.
    """


@dataclass(kw_only=True, eq=False)
class Item(Symbol):
    """
    A thing that can be carried.
    """

    name: str
    """
    Its name.
    """

    spot: Spot
    """
    Where it is; the hand is a spot too.
    """


@dataclass(kw_only=True, eq=False)
class Hand(Spot):
    """
    The robot's only hand.
    """

    empty: bool = True
    """
    Whether it holds nothing.
    """


@dataclass(kw_only=True)
class PickUp(AssertiveKnowledgeAction):
    """
    Takes a thing into the hand.
    """

    item: Item
    """
    The thing.
    """

    hand: Hand
    """
    The hand.
    """

    def precondition(self) -> ConditionType:
        return and_(
            self.hand.empty == True,
            self.item.spot.reachable == True,
        )

    def effects(self) -> list[Effect]:
        return [
            Assignment(fact=self.item.spot == self.hand),
            Assignment(fact=self.hand.empty == False),
        ]


@dataclass(kw_only=True)
class PutDown(AssertiveKnowledgeAction):
    """
    Puts the thing in the hand somewhere.
    """

    item: Item
    """
    The thing.
    """

    hand: Hand
    """
    The hand.
    """

    spot: Spot
    """
    Where it goes.
    """

    def precondition(self) -> ConditionType:
        return and_(
            self.item.spot == self.hand,
            self.spot != self.hand,
            self.spot.reachable == True,
        )

    def effects(self) -> list[Effect]:
        return [
            Assignment(fact=self.item.spot == self.spot),
            Assignment(fact=self.hand.empty == True),
        ]


@dataclass(kw_only=True)
class OpenDoor(AssertiveKnowledgeAction):
    """
    Opens a cabinet with an empty hand.
    """

    cabinet: Cabinet
    """
    The cabinet.
    """

    hand: Hand
    """
    The hand.
    """

    def precondition(self) -> ConditionType:
        return and_(self.hand.empty == True, self.cabinet.reachable == False)

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.cabinet.reachable == True)]


@dataclass(kw_only=True)
class CloseDoor(AssertiveKnowledgeAction):
    """
    Shuts a cabinet with an empty hand.
    """

    cabinet: Cabinet
    """
    The cabinet.
    """

    hand: Hand
    """
    The hand.
    """

    def precondition(self) -> ConditionType:
        return and_(self.hand.empty == True, self.cabinet.reachable == True)

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.cabinet.reachable == False)]


# %% the planner


@dataclass(kw_only=True)
class BreadthFirstPlanner:
    """
    Tries all sequences of actions, shortest first. Sound because every state comes from
    applying an action whose precondition held, and the goal is evaluated in the last one.
    """

    actions: list[type[AssertiveKnowledgeAction]]
    """
    The kinds of action.
    """

    expanded: int = field(default=0, init=False)
    """
    How many states it looked behind.
    """

    def find_plan(
        self, *, goal: ConditionType, seconds: float = 60.0
    ) -> list[AssertiveKnowledgeAction] | None:
        """
        :param goal: The condition the last state has to satisfy.
        :param seconds: When to give up.
        :return: A shortest plan, None where there is none.
        :raises TimeoutError: If it gave up.
        """
        started = time.time()
        waiting = deque([(State(), [])])
        seen = {self._identity_(state=State())}
        while waiting:
            state, plan = waiting.popleft()
            if evaluate_condition(goal, state=state):
                return plan
            if time.time() - started > seconds:
                raise TimeoutError(f"{self.expanded} states looked behind")
            self.expanded += 1
            for kind in self.actions:
                for action in kind.applicable_actions().tolist(state=state):
                    after = state.apply_action(action=action)
                    identity = self._identity_(state=after)
                    if identity not in seen:
                        seen.add(identity)
                        waiting.append((after, [*plan, action]))
        return None

    @staticmethod
    def _identity_(*, state: State) -> frozenset:
        """
        :param state: A state.
        :return: What it changes for real, so that undone changes do not count.
        """
        return frozenset(
            (term, id(value))
            for term, value in state.assignments.items()
            if term.live_term_value().value is not value
        )


# %% trying it


def report(*, things: int, spots: int, stored: int, seconds: float = 45.0) -> None:
    """
    Puts things into a shut cabinet, shuts it, and prints how long planning takes.

    :param things: How many things there are.
    :param spots: How many open places they are spread over.
    :param stored: How many of the things have to go into the cabinet.
    :param seconds: When to give up.
    """
    hand = Hand(name="hand")
    cabinet = Cabinet(name="cabinet", reachable=False)
    places = [Spot(name=f"place {number}") for number in range(spots)]
    items = [
        Item(name=f"cup {number}", spot=places[number % spots])
        for number in range(things)
    ]
    wanted = [literal(item).spot == cabinet for item in items[:stored]]
    goal = and_(*wanted, literal(cabinet).reachable == False)
    planner = BreadthFirstPlanner(actions=[PickUp, PutDown, OpenDoor, CloseDoor])
    started = time.time()
    try:
        ending = f"{len(planner.find_plan(goal=goal, seconds=seconds))} steps"
    except TimeoutError:
        ending = "no plan yet"
    print(
        f"{things} things, {spots} places, {stored} to store: {ending},",
        f"{planner.expanded} states, {time.time() - started:.1f} s",
    )


if __name__ == "__main__":
    report(things=int(sys.argv[1]), spots=int(sys.argv[2]), stored=int(sys.argv[3]))
