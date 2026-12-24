"""
Makes the end states of the tasks and saves them.

python build_states.py <task> <seed> <folder>
"""

from __future__ import annotations

import sys
from pathlib import Path

from kitchen import Kitchen, NoRoom
from recipes import Recipe, all_recipes
from situation import EndState, TaskStates


def build(*, recipe: Recipe, seed: int) -> TaskStates:
    """
    :param recipe: How the task is done.
    :param seed: Draws the kitchen.
    :return: The end states of the task in that kitchen.
    """
    kitchen = Kitchen(task=recipe.task, seed=seed)
    start = kitchen.situation()
    end_states, failures = [], []
    for variation in recipe.variations():
        kitchen.restart()
        try:
            for step in variation.steps:
                kitchen.do(step)
        except NoRoom as reason:
            failures.append(f"{variation.name}: {reason}")
            continue
        kitchen.settle(seconds=1.5)
        end_states.append(
            EndState(
                name=variation.name,
                kind=variation.kind,
                situation=kitchen.situation(),
                accepted=kitchen.is_accepted(),
                simulator_positions=[
                    round(float(value), 5)
                    for value in kitchen.environment.sim.data.qpos
                ],
            )
        )
        state = end_states[-1]
        print(
            recipe.task,
            "|",
            state.kind,
            "|",
            state.name,
            "|",
            state.accepted,
            state.situation.mishaps(),
            flush=True,
        )
    return TaskStates(
        task=recipe.task,
        seed=seed,
        instruction=kitchen.environment.get_ep_meta()["lang"],
        start=start,
        end_states=end_states,
        names=kitchen.words
        | {
            name: kitchen.furniture_words[fixture.name]
            for name, fixture in kitchen.references.items()
        },
        check=kitchen.check_source(),
        failures=failures,
    )


if __name__ == "__main__":
    task, seed, folder = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
    recipe = next(recipe for recipe in all_recipes() if recipe.task == task)
    states = build(recipe=recipe, seed=seed)
    folder.mkdir(parents=True, exist_ok=True)
    states.save(folder / f"{task}_{seed}.json")
    print("could not make:", states.failures)
