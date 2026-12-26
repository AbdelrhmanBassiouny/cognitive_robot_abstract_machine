"""
Checks the planning backend against the plain Python search on random small problems.

For each problem it compares the number of reachable states and the length of the
shortest plan to every state that satisfies the goal, and replays every plan in plain
Python. A problem is unsolvable where neither search finds a plan.
"""

from __future__ import annotations

import argparse
import random
import time
from collections import Counter
from dataclasses import dataclass
from multiprocessing import Pool

from plan_search.planning_backend import PlanningBackend
from plan_search.problems import (
    DerivedStackingProblem,
    PlanningProblem,
    StackingProblem,
    TransportProblem,
)
from plan_search.reference_search import ReferenceStacking, ReferenceTransport

# %% random problems


def random_stacking(*, random_numbers: random.Random, blocks: int) -> ReferenceStacking:
    """
    :param random_numbers: The source of random numbers.
    :param blocks: How many blocks there are.
    :return: Random towers, with a goal that may ask for the impossible.
    """
    order = random_numbers.sample(range(blocks), blocks)
    supports = [-1] * blocks
    for below, above in zip(order, order[1:]):
        if random_numbers.random() < 0.5:
            supports[above] = below
    goal_blocks = random_numbers.sample(
        range(blocks), random_numbers.randint(1, blocks)
    )
    return ReferenceStacking(
        supports=tuple(supports),
        goal_supports=tuple(
            (
                block,
                random_numbers.choice(
                    [-1, *(other for other in range(blocks) if other != block)]
                ),
            )
            for block in goal_blocks
        ),
        goal_free_blocks=tuple(
            block for block in range(blocks) if random_numbers.random() < 0.25
        ),
    )


def random_transport(*, random_numbers: random.Random) -> ReferenceTransport:
    """
    :param random_numbers: The source of random numbers.
    :return: One to three boxes, some of them perhaps too heavy, with a goal on single
        boxes, on every box or on some box, and perhaps on the final load.
    """
    rooms = random_numbers.randint(2, 3)
    boxes = random_numbers.randint(1, 3 if rooms == 2 else 2)
    goal = random_numbers.choice(["single boxes", "every box", "some box"])
    room = random_numbers.randrange(rooms)
    return ReferenceTransport(
        number_of_rooms=rooms,
        robot_room=random_numbers.randrange(rooms),
        box_rooms=tuple(random_numbers.randrange(rooms) for _ in range(boxes)),
        weights=tuple(random_numbers.randint(1, 5) for _ in range(boxes)),
        load_limit=random_numbers.randint(3, 7),
        goal_rooms=(
            tuple(
                (box, random_numbers.randrange(rooms))
                for box in range(boxes)
                if random_numbers.random() < 0.7
            )
            if goal == "single boxes"
            else ()
        ),
        goal_room_of_every_box=room if goal == "every box" else None,
        goal_room_of_some_box=room if goal == "some box" else None,
        goal_minimum_load=random_numbers.choice([0, 0, 0, 2, 4]),
    )


# %% comparing


@dataclass(kw_only=True)
class Comparison:
    """
    What the two searches say about one problem.
    """

    domain: str
    """
    The name of the domain.
    """

    seed: int
    """
    The seed the problem was drawn with.
    """

    plan_lengths: list[int]
    """
    The lengths of the backend's plans, in order.
    """

    reference_plan_lengths: list[int]
    """
    The distances of the states that satisfy the goal in the plain Python search.
    """

    states: int
    """
    The states the backend reached.
    """

    reference_states: int
    """
    The states the plain Python search reached.
    """

    plans_reach_goal: bool
    """
    Whether every plan, replayed in plain Python, leads to the goal, each to another
    state.
    """

    @property
    def agrees(self) -> bool:
        """
        :return: Whether the two searches agree in everything.
        """
        return (
            self.plan_lengths == self.reference_plan_lengths
            and self.states == self.reference_states
            and self.plans_reach_goal
        )


def compare(problem_class: type[PlanningProblem], seed: int) -> Comparison:
    """
    :param problem_class: The domain.
    :param seed: What to draw the problem with.
    :return: What both searches say about the problem.
    """
    random_numbers = random.Random(seed)
    if problem_class is TransportProblem:
        reference = random_transport(random_numbers=random_numbers)
    else:
        blocks = 4 if seed % 10 == 0 else random_numbers.randint(2, 3)
        reference = random_stacking(random_numbers=random_numbers, blocks=blocks)
    problem = problem_class(
        reference=reference, objects_start_elsewhere=random_numbers.random() < 0.5
    )
    backend = PlanningBackend(
        action_types=problem.action_types, reuses_queries=seed % 2 == 0
    )
    plans = problem.query().tolist(backend=backend, state=problem.start_state())
    reached = list(reference.states_by_distance())
    final_states = [
        reference.state_after(
            actions=[problem.reference_action(action=step) for step in plan.steps]
        )
        for plan in plans
    ]
    return Comparison(
        domain=problem_class.__name__,
        seed=seed,
        plan_lengths=[len(plan.steps) for plan in plans],
        reference_plan_lengths=[
            distance
            for distance, state in reached
            if reference.satisfies_goal(state=state)
        ],
        states=backend.statistics.states,
        reference_states=len(reached),
        plans_reach_goal=len(set(final_states)) == len(final_states)
        and all(reference.satisfies_goal(state=state) for state in final_states),
    )


def main() -> None:
    """
    Compares the searches on every domain and prints each difference.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problems", type=int, default=240, help="for each domain")
    parser.add_argument("--processes", type=int, default=4)
    arguments = parser.parse_args()
    start = time.perf_counter()
    with Pool(arguments.processes) as pool:
        comparisons = pool.starmap(
            compare,
            [
                (problem_class, seed)
                for problem_class in (
                    StackingProblem,
                    DerivedStackingProblem,
                    TransportProblem,
                )
                for seed in range(arguments.problems)
            ],
        )
    for comparison in comparisons:
        if not comparison.agrees:
            print("DIFFERENCE", comparison)
    for domain in dict.fromkeys(comparison.domain for comparison in comparisons):
        of_domain = [c for c in comparisons if c.domain == domain]
        shortest = Counter(
            c.reference_plan_lengths[0] if c.reference_plan_lengths else "unsolvable"
            for c in of_domain
        )
        print(
            f"{domain}: {sum(c.agrees for c in of_domain)} of {len(of_domain)} agree,",
            f"{shortest['unsolvable']} unsolvable, at most",
            f"{max(c.reference_states for c in of_domain)} states;",
            "problems by shortest plan length:",
            dict(sorted(shortest.items(), key=lambda item: str(item[0]))),
        )
    print(f"{time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
