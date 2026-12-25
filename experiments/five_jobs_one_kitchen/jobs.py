"""
How each job is done by hand: which things are put where. Needs no simulator.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent / "saying_what_we_mean"))

from recipes import Put  # noqa: E402

# %% steps


@dataclass(kw_only=True, frozen=True)
class PutBeside(Put):
    """
    Puts a long thing on a table to the left or right of another thing.
    """

    side: float
    """
    -1 for left and 1 for right, as seen from the stool.
    """


@dataclass(kw_only=True, frozen=True)
class Job:
    """
    One task of the benchmark and the steps that do it.
    """

    task: str
    """
    The benchmark's class.
    """

    steps: tuple[Put, ...]
    """
    What to do, in order, with the task's own names.
    """

    def steps_for(self, things: set[str]) -> list[Put]:
        """
        :param things: The task's things in this kitchen. Some tasks draw how many there
            are.
        :return: The steps whose thing is there.
        """
        return [step for step in self.steps if step.thing in things]


def renamed(*, step: Put, job: str) -> Put:
    """
    :param step: A step with the task's own names.
    :param job: The task.
    :return: The same step with the names of the shared kitchen.
    """
    return replace(
        step,
        thing=f"{job}__{step.thing}",
        onto=f"{job}__{step.onto}",
        near=None if step.near is None else f"{job}__{step.near}",
    )


# %% the jobs, in the order of the lot


def on_furniture(thing: str, furniture: str, **more) -> Put:
    """
    :param thing: What to put.
    :param furniture: Onto which furniture.
    :param more: Other fields of the step.
    :return: The step.
    """
    return Put(thing=thing, onto=furniture, onto_furniture=True, **more)


def all_jobs() -> dict[str, Job]:
    """
    :return: The five jobs by the benchmark's class, in the order they were drawn.
    """
    jobs = [
        Job(task="PickPlaceCoffee", steps=(on_furniture("obj", "counter"),)),
        Job(
            task="ClearCuttingBoard",
            steps=(
                on_furniture("non_vegetable", "counter"),
                Put(thing="vegetable1", onto="non_vegetable_container"),
                Put(thing="vegetable2", onto="non_vegetable_container"),
            ),
        ),
        Job(
            task="AlignSilverware",
            steps=tuple(
                PutBeside(
                    thing=thing,
                    onto="dining_counter",
                    onto_furniture=True,
                    near="plate",
                    side=side,
                )
                for thing, side in (("fork", -1.0), ("spoon", 1.0))
            ),
        ),
        Job(
            task="StackBowlsInSink",
            steps=(
                on_furniture("receptacle1", "sink", region="basin"),
                Put(thing="receptacle2", onto="receptacle1"),
            ),
        ),
        Job(
            task="BreadAndCheese",
            steps=(
                Put(thing="obj", onto="container"),
                Put(thing="obj2", onto="container"),
            ),
        ),
    ]
    return {job.task: job for job in jobs}
