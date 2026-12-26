"""
Measures how the time of the planning backend grows with the problem, and how many
states breadth-first search has to visit for tasks the size of a kitchen's.

The plain Python search counts the states. The backend searches for a limited time;
where that is not enough, its time for each successor state gives an estimate of the
rest.
"""

from __future__ import annotations

import argparse
import heapq
import itertools
import math
import time
from collections import deque
from dataclasses import dataclass
from multiprocessing import Pool

from krrood.entity_query_language.factories import a

from plan_search.planning_backend import Plan, PlanningBackend
from plan_search.problems import (
    DerivedStackingProblem,
    PlanningProblem,
    StackingProblem,
    TransportProblem,
)
from plan_search.reference_search import (
    ReferenceProblem,
    ReferenceStacking,
    ReferenceTransport,
    ReferenceTransportWithDoors,
)

# %% problems that grow


def tower_to_turn_over(*, blocks: int) -> ReferenceStacking:
    """
    :param blocks: The height of the tower.
    :return: The problem of building the same tower upside down.
    """
    return ReferenceStacking(
        supports=tuple(range(-1, blocks - 1)),
        goal_supports=tuple((block, block + 1) for block in range(blocks - 1)),
        goal_free_blocks=(),
    )


def boxes_to_move(*, boxes: int) -> ReferenceTransport:
    """
    :param boxes: How many boxes there are.
    :return: The problem of bringing every box to the other of two rooms, two at a time.
    """
    return ReferenceTransport(
        number_of_rooms=2,
        robot_room=0,
        box_rooms=(0,) * boxes,
        weights=(1,) * boxes,
        load_limit=2,
        goal_room_of_every_box=1,
    )


def kitchen(
    *,
    objects: int,
    moved_objects: int,
    load_limit: int,
    rooms_with_door: tuple[int, ...] = (),
) -> ReferenceTransport:
    """
    :param objects: How many objects lie in the kitchen, spread over four places.
    :param moved_objects: How many of them have to go to the next place.
    :param load_limit: How many the robot can carry at a time.
    :param rooms_with_door: The places that are closed at the start.
    :return: The problem of moving them.
    """
    places = 4
    transport = ReferenceTransport(
        number_of_rooms=places,
        robot_room=0,
        box_rooms=tuple(position % places for position in range(objects)),
        weights=(1,) * objects,
        load_limit=load_limit,
        goal_rooms=tuple(
            (position, (position + 1) % places) for position in range(moved_objects)
        ),
    )
    if not rooms_with_door:
        return transport
    return ReferenceTransportWithDoors(
        rooms_with_door=rooms_with_door, **vars(transport)
    )


# %% measuring


@dataclass(kw_only=True)
class SearchSize:
    """
    What breadth-first search visits before it finds the first plan.
    """

    plan_length: int | None
    """
    The length of that plan, or ``None`` where the count was given up before.
    """

    states: int
    """
    The distinct states reached.
    """

    successors: int
    """
    The states made, repeated ones included, on which the time depends.
    """

    @classmethod
    def from_problem(
        cls, *, problem: ReferenceProblem, most_states: int = 1_000_000
    ) -> SearchSize:
        """
        :param problem: The problem to search in plain Python.
        :param most_states: How many states to reach before giving up.
        :return: What the search visits.
        """
        distances = {problem.start: 0}
        frontier = deque([problem.start])
        successors = 0
        while frontier and len(distances) < most_states:
            state = frontier.popleft()
            for _, successor in problem.successors(state=state):
                successors += 1
                if successor in distances:
                    continue
                distances[successor] = distances[state] + 1
                if problem.satisfies_goal(state=successor):
                    return cls(
                        plan_length=distances[successor],
                        states=len(distances),
                        successors=successors,
                    )
                frontier.append(successor)
        return cls(plan_length=None, states=len(distances), successors=successors)

    @classmethod
    def from_guided_search(
        cls, *, problem: ReferenceProblem, weight: int = 5
    ) -> SearchSize:
        """
        :param problem: The problem to search in plain Python.
        :param weight: How many actions one unmet goal condition counts for.
        :return: What a search visits that goes on from the state with the fewest
            actions and unmet goal conditions. Its plan may not be the shortest.
        """
        distances = {problem.start: 0}
        order = itertools.count()
        frontier = [(0, next(order), problem.start)]
        expanded = set()
        successors = 0
        while frontier:
            _, _, state = heapq.heappop(frontier)
            if problem.satisfies_goal(state=state):
                return cls(
                    plan_length=distances[state],
                    states=len(distances),
                    successors=successors,
                )
            if state in expanded:
                continue
            expanded.add(state)
            distance = distances[state] + 1
            for _, successor in problem.successors(state=state):
                successors += 1
                if distance >= distances.get(successor, math.inf):
                    continue
                distances[successor] = distance
                unmet = problem.unmet_goal_conditions(state=successor)
                heapq.heappush(
                    frontier, (distance + weight * unmet, next(order), successor)
                )
        return cls(plan_length=None, states=len(distances), successors=successors)


def measure(
    problem_class: type[PlanningProblem],
    reference: ReferenceProblem,
    reuses_queries: bool,
    seconds: float,
) -> str:
    """
    :param problem_class: The domain.
    :param reference: The problem.
    :param reuses_queries: Whether the backend builds the query of an action once.
    :param seconds: How long the backend may search.
    :return: A table row on the problem.
    """
    size = SearchSize.from_problem(problem=reference)
    problem = problem_class(reference=reference)
    backend = PlanningBackend(
        action_types=problem.action_types, reuses_queries=reuses_queries
    )
    # Every state answers a query without a goal, so the search can be stopped between
    # any two of them.
    states = a(Plan).evaluate(backend=backend, state=problem.start_state())
    start = time.perf_counter()
    for _ in states:
        elapsed = time.perf_counter() - start
        if elapsed > seconds or backend.statistics.states == size.states:
            break
    statistics = backend.statistics
    is_finished = statistics.states == size.states
    per_successor = elapsed / statistics.successors
    total = elapsed if is_finished else per_successor * size.successors
    timed = sum(statistics.seconds.values())
    shares = sorted(statistics.seconds.items(), key=lambda item: -item[1])
    return " | ".join(
        [
            problem_class.__name__.removesuffix("Problem"),
            "reused" if reuses_queries else "new",
            f"{reference.number_of_objects}",
            f"{size.plan_length}",
            f"{size.states}",
            f"{size.successors}",
            f"{total:.1f} s" + ("" if is_finished else " (estimated)"),
            f"{1000 * per_successor:.1f} ms",
            ", ".join(f"{part} {100 * spent / timed:.0f}%" for part, spent in shares),
        ]
    )


def main() -> None:
    """
    Prints how the search grows and what tasks the size of a kitchen's take.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=10, help="for each problem")
    parser.add_argument("--processes", type=int, default=4)
    arguments = parser.parse_args()
    problems = [
        *(
            (problem_class, tower_to_turn_over(blocks=blocks))
            for problem_class in (StackingProblem, DerivedStackingProblem)
            for blocks in range(4, 9)
        ),
        *((TransportProblem, boxes_to_move(boxes=boxes)) for boxes in range(4, 9)),
        *(
            (
                TransportProblem,
                kitchen(objects=objects, moved_objects=moved_objects, load_limit=2),
            )
            for objects in (5, 10, 15)
            for moved_objects in (2, 3)
        ),
    ]
    print(
        "domain | queries | objects | plan length | states | successors | time"
        " | per successor | shares"
    )
    with Pool(arguments.processes, maxtasksperchild=1) as pool:
        for row in pool.starmap(
            measure,
            [
                (*problem, reuses_queries, arguments.seconds)
                for problem, reuses_queries in itertools.product(
                    problems, (False, True)
                )
            ],
            chunksize=1,
        ):
            print(row)
    print("counted in plain Python only: breadth-first, then guided by unmet goals")
    print("problem | objects | plan length | successors | plan length | successors")
    problems = {
        **{
            f"kitchen with two closed places, {moved_objects} moved": kitchen(
                objects=15,
                moved_objects=moved_objects,
                load_limit=2,
                rooms_with_door=(1, 2),
            )
            for moved_objects in (1, 2, 3)
        },
        "kitchen, 3 moved": kitchen(objects=10, moved_objects=3, load_limit=2),
        "tower to turn over": tower_to_turn_over(blocks=8),
        "every box to the other room": boxes_to_move(boxes=8),
    }
    for name, problem in problems.items():
        breadth_first = SearchSize.from_problem(problem=problem)
        guided = SearchSize.from_guided_search(problem=problem)
        print(
            name,
            problem.number_of_objects,
            breadth_first.plan_length,
            breadth_first.successors,
            guided.plan_length,
            guided.successors,
            sep=" | ",
        )


if __name__ == "__main__":
    main()
