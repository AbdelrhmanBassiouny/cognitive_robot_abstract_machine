"""
The same planning problems written and searched in plain Python, without krrood, to
check the backend against.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Hashable, Iterator

# %% searching


@dataclass(frozen=True, kw_only=True)
class ReferenceProblem(ABC):
    """
    A planning problem whose states are plain tuples and whose actions are tuples of a
    name and of the positions of the objects they act on.
    """

    @property
    @abstractmethod
    def start(self) -> Hashable:
        """
        :return: The state to start in.
        """

    @property
    @abstractmethod
    def number_of_objects(self) -> int:
        """
        :return: How many objects the actions move.
        """

    @abstractmethod
    def successors(self, *, state: Any) -> Iterator[tuple[tuple, Hashable]]:
        """
        :param state: The state to act in.
        :return: Every applicable action with the state it makes.
        """

    @abstractmethod
    def satisfies_goal(self, *, state: Any) -> bool:
        """
        :param state: A state.
        :return: Whether the goal holds in it.
        """

    @abstractmethod
    def unmet_goal_conditions(self, *, state: Any) -> int:
        """
        :param state: A state.
        :return: How many of the conditions the goal joins do not hold in it.
        """

    def states_by_distance(
        self, *, maximum_distance: int | None = None
    ) -> Iterator[tuple[int, Any]]:
        """
        :param maximum_distance: The most actions to take, ``None`` for no limit.
        :return: Every state that can be reached, nearest first, with the number of
            actions it takes.
        """
        level, known, distance = [self.start], {self.start}, 0
        while level:
            yield from ((distance, state) for state in level)
            if distance == maximum_distance:
                return
            next_level = []
            for state in level:
                for _, successor in self.successors(state=state):
                    if successor not in known:
                        known.add(successor)
                        next_level.append(successor)
            level, distance = next_level, distance + 1

    def state_after(self, *, actions: list[tuple]) -> Any:
        """
        :param actions: Actions to take one after the other.
        :return: The state they lead to; a missing key names an action that is not
            applicable where it is taken.
        """
        state = self.start
        for action in actions:
            state = dict(self.successors(state=state))[action]
        return state


# %% the blocks world


@dataclass(frozen=True, kw_only=True)
class ReferenceStacking(ReferenceProblem):
    """
    A state holds the position of the block each block rests on, -1 for the table.
    """

    supports: tuple[int, ...]
    """
    What each block rests on at the start.
    """

    goal_supports: tuple[tuple[int, int], ...]
    """
    Blocks and what each has to rest on.
    """

    goal_free_blocks: tuple[int, ...]
    """
    Blocks nothing may rest on in the end.
    """

    @property
    def start(self) -> tuple[int, ...]:
        return self.supports

    @property
    def number_of_objects(self) -> int:
        return len(self.supports)

    def successors(self, *, state: tuple[int, ...]) -> Iterator[tuple[tuple, tuple]]:
        free = [block for block in range(len(state)) if block not in state]
        for block in free:
            for support in (-1, *free):
                if support == block or support == state[block]:
                    continue
                yield (
                    (block, support),
                    state[:block] + (support,) + state[block + 1 :],
                )

    def unmet_goal_conditions(self, *, state: tuple[int, ...]) -> int:
        return sum(
            state[block] != support for block, support in self.goal_supports
        ) + sum(block in state for block in self.goal_free_blocks)

    def satisfies_goal(self, *, state: tuple[int, ...]) -> bool:
        return all(
            state[block] == support for block, support in self.goal_supports
        ) and not any(block in state for block in self.goal_free_blocks)


# %% the robot that carries boxes


@dataclass(frozen=True, kw_only=True)
class ReferenceTransport(ReferenceProblem):
    """
    A state holds the room of the robot and the room of each box, -1 for a carried one.

    The load is not part of it, since the carried boxes determine it.
    """

    number_of_rooms: int
    """
    How many rooms there are.
    """

    robot_room: int
    """
    Where the robot starts.
    """

    box_rooms: tuple[int, ...]
    """
    Where each box starts.
    """

    weights: tuple[int, ...]
    """
    The weight of each box.
    """

    load_limit: int
    """
    The most weight the robot can carry.
    """

    goal_rooms: tuple[tuple[int, int], ...] = ()
    """
    Boxes and the room each has to be in.
    """

    goal_room_of_every_box: int | None = None
    """
    The room every box has to be in, if any.
    """

    goal_room_of_some_box: int | None = None
    """
    The room at least one box has to be in, if any.
    """

    goal_minimum_load: int = 0
    """
    The least weight the robot has to carry in the end.
    """

    @property
    def start(self) -> tuple[int, tuple[int, ...]]:
        return self.robot_room, self.box_rooms

    @property
    def number_of_objects(self) -> int:
        return len(self.box_rooms)

    def load(self, *, box_rooms: tuple[int, ...]) -> int:
        """
        :param box_rooms: Where each box is.
        :return: The weight of the carried boxes.
        """
        return sum(w for w, room in zip(self.weights, box_rooms) if room == -1)

    def successors(
        self, *, state: tuple[int, tuple[int, ...]]
    ) -> Iterator[tuple[tuple, tuple]]:
        robot_room, box_rooms = state
        for room in range(self.number_of_rooms):
            if room != robot_room:
                yield ("Drive", room), (room, box_rooms)
        load = self.load(box_rooms=box_rooms)
        for box, room in enumerate(box_rooms):
            before, after = box_rooms[:box], box_rooms[box + 1 :]
            if room == -1:
                yield ("PutDown", box), (robot_room, (*before, robot_room, *after))
            elif room == robot_room and load + self.weights[box] <= self.load_limit:
                yield ("PickUp", box), (robot_room, (*before, -1, *after))

    def unmet_goal_conditions(self, *, state: tuple[int, tuple[int, ...]]) -> int:
        """
        Counts the conditions on single boxes; one on every or some box counts once.
        """
        box_rooms = state[1]
        of_single_boxes = sum(box_rooms[box] != room for box, room in self.goal_rooms)
        return max(of_single_boxes, not self.satisfies_goal(state=state))

    def satisfies_goal(self, *, state: tuple[int, tuple[int, ...]]) -> bool:
        _, box_rooms = state
        return (
            all(box_rooms[box] == room for box, room in self.goal_rooms)
            and (
                self.goal_room_of_every_box is None
                or all(room == self.goal_room_of_every_box for room in box_rooms)
            )
            and (
                self.goal_room_of_some_box is None
                or self.goal_room_of_some_box in box_rooms
            )
            and self.load(box_rooms=box_rooms) >= self.goal_minimum_load
        )


@dataclass(frozen=True, kw_only=True)
class ReferenceTransportWithDoors(ReferenceTransport):
    """
    A transport problem in which some rooms, such as cupboards, have a door that must be
    open to take a box out or put one in. Only its states are counted; the backend is
    never run on it.

    A state also holds whether each door is open, all being closed at the start.
    """

    rooms_with_door: tuple[int, ...]
    """
    The rooms with a door.
    """

    @property
    def start(self) -> tuple[int, tuple[int, ...], frozenset[int]]:
        return self.robot_room, self.box_rooms, frozenset()

    def successors(
        self, *, state: tuple[int, tuple[int, ...], frozenset[int]]
    ) -> Iterator[tuple[tuple, tuple]]:
        robot_room, box_rooms, open_doors = state
        has_door = robot_room in self.rooms_with_door
        if has_door:
            yield (
                ("TurnDoor", robot_room),
                (robot_room, box_rooms, open_doors ^ {robot_room}),
            )
        for action, successor in super().successors(state=(robot_room, box_rooms)):
            if action[0] == "Drive" or not has_door or robot_room in open_doors:
                yield action, (*successor, open_doors)

    def satisfies_goal(
        self, *, state: tuple[int, tuple[int, ...], frozenset[int]]
    ) -> bool:
        return super().satisfies_goal(state=state[:2])
