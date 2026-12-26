"""
Searches one small random problem with the experiment's own program and saves every
state in the order it was reached.

python -m experiment_videos.worked_examples.trace_plan_search trace.json

Run it in the checkout of the branch ``experiment/plan-search-design``.
"""

from __future__ import annotations

import json
import random
from argparse import ArgumentParser
from dataclasses import asdict
from pathlib import Path

from krrood.entity_query_language.factories import a
from plan_search.compare_with_reference import random_transport
from plan_search.planning_backend import Plan, PlanningBackend
from plan_search.problems import TransportProblem
from plan_search.reference_search import ReferenceTransport

from experiment_videos.exceptions import NoSuitableProblem
from experiment_videos.search_trace import SearchedState, SearchTrace

# %% which problem is shown


def draw_shown_seed(*, fewest_steps: int = 3, most_states: int = 20) -> int:
    """
    :param fewest_steps: How many steps the shortest plan has at least.
    :param most_states: How many states can be reached at most, so that all fit on a
        picture.
    :return: The first seed of the comparison whose box problem is like this.
    """
    for seed in range(240):
        problem = random_transport(random_numbers=random.Random(seed))
        reached = list(problem.states_by_distance())
        lengths = [
            distance
            for distance, state in reached
            if problem.satisfies_goal(state=state)
        ]
        if lengths and lengths[0] >= fewest_steps and len(reached) <= most_states:
            return seed
    raise NoSuitableProblem()


# %% the search


def trace_search(*, problem: ReferenceTransport, seed: int) -> SearchTrace:
    """
    :param problem: The problem.
    :param seed: The seed it was drawn with.
    :return: What the planning backend did on it.
    """
    built = TransportProblem(reference=problem)
    backend = PlanningBackend(action_types=built.action_types, reuses_queries=True)
    # without a goal, the backend answers one plan for each state, in search order
    every_plan = a(Plan).tolist(backend=backend, state=built.start_state())
    changes = backend.statistics.successors
    actions = [
        [built.reference_action(action=step) for step in plan.steps]
        for plan in every_plan
    ]
    states = [problem.state_after(actions=steps) for steps in actions]
    first_plan = built.query().first(backend=backend, state=built.start_state())
    return SearchTrace(
        seed=seed,
        weights=list(problem.weights),
        load_limit=problem.load_limit,
        goal_rooms=[list(goal) for goal in problem.goal_rooms],
        state_changes=changes,
        states_until_goal=backend.statistics.states,
        plan=[list(built.reference_action(action=step)) for step in first_plan.steps],
        states=[
            SearchedState(
                robot_room=state[0],
                box_rooms=list(state[1]),
                steps=len(steps),
                previous=(
                    states.index(problem.state_after(actions=steps[:-1]))
                    if steps
                    else None
                ),
                reaches_goal=problem.satisfies_goal(state=state),
            )
            for steps, state in zip(actions, states)
        ],
    )


# %% the command


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    shown_seed = draw_shown_seed()
    trace = trace_search(
        problem=random_transport(random_numbers=random.Random(shown_seed)),
        seed=shown_seed,
    )
    options.output.write_text(json.dumps(asdict(trace), indent=1))
