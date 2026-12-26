"""
What a search for a plan did on one small problem, as it is saved and drawn.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from typing_extensions import Any, Self

# %% one state


@dataclass(kw_only=True, frozen=True)
class SearchedState:
    """
    One situation the search reached.
    """

    robot_room: int
    """
    The room the robot is in.
    """

    box_rooms: list[int]
    """
    The room of each box, -1 for one the robot carries.
    """

    steps: int
    """
    How many steps lead to it.
    """

    previous: int | None
    """
    The number of the state it was made from, None for the start.
    """

    reaches_goal: bool
    """
    Whether the goal holds in it.
    """


# %% the whole search


@dataclass(kw_only=True, frozen=True)
class SearchTrace:
    """
    Every state of one problem, in the order the search reached them.
    """

    seed: int
    """
    The seed the problem was drawn with.
    """

    weights: list[int]
    """
    The weight of each box.
    """

    load_limit: int
    """
    The most weight the robot can carry.
    """

    goal_rooms: list[list[int]]
    """
    Boxes, and the room each has to be in.
    """

    state_changes: int
    """
    How many states the whole search made, repeated ones included.
    """

    states_until_goal: int
    """
    How many different states were reached when the first plan was found.
    """

    plan: list[list[Any]]
    """
    The first plan found: the name of each step and the room or box it acts on.
    """

    states: list[SearchedState]
    """
    The states.
    """

    @classmethod
    def read_from(cls, *, path: Path) -> Self:
        """
        :param path: A saved search.
        :return: The search.
        """
        saved = json.loads(path.read_text())
        states = [SearchedState(**state) for state in saved.pop("states")]
        return cls(states=states, **saved)

    @property
    def goal_number(self) -> int:
        """
        :return: The number of the first state in which the goal holds.
        """
        return next(
            number for number, state in enumerate(self.states) if state.reaches_goal
        )

    @property
    def plan_numbers(self) -> list[int]:
        """
        :return: The states on the way from the start to the goal.
        """
        numbers = [self.goal_number]
        while (previous := self.states[numbers[-1]].previous) is not None:
            numbers.append(previous)
        return numbers[::-1]
