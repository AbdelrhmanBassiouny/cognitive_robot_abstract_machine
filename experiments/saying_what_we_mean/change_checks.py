"""
Draws one change of a task's hidden check and saves its end states under the changed
check.

python change_checks.py <task> <folder> <changed folder> <seed> [<other folder> <changed
folder> <seed>]

The change is drawn for the first folder; the others get the same change.
"""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

from hidden_changes import ChangeKind, HiddenChange, every_change, unchanged
from kitchen import Kitchen, reopen
from recipes import Put, all_recipes
from situation import TaskStates

# %% deciding again


@dataclass(kw_only=True)
class SecondLook:
    """
    Puts changed checks to end states that were saved before.
    """

    states: TaskStates
    """
    The end states.
    """

    kitchen: Kitchen = field(init=False)
    """
    The same kitchen, opened again.
    """

    def __post_init__(self) -> None:
        """
        Opens the kitchen.
        """
        self.kitchen = reopen(states=self.states)

    @property
    def moved(self) -> frozenset[str]:
        """
        :return: The everyday names of the things the task asks to move.
        """
        recipe = next(
            recipe for recipe in all_recipes() if recipe.task == self.states.task
        )
        return frozenset(
            self.states.names[step.thing]
            for step in recipe.steps
            if isinstance(step, Put)
        )

    def decide(self, changes: list[HiddenChange]) -> list[list[bool]]:
        """
        :param changes: Changed checks.
        :return: For each of them, what it says of each end state.
        """
        environment = self.kitchen.environment
        original = type(environment)
        classes = [self._changed_class_(change) for change in changes]
        verdicts: list[list[bool]] = [[] for _ in changes]
        for state in self.states.end_states:
            environment.sim.data.qpos[:] = state.simulator_positions
            environment.sim.data.qvel[:] = 0
            environment.sim.forward()
            self.kitchen.settle(seconds=0.1)
            for change, changed_class, said in zip(
                changes, classes, verdicts, strict=True
            ):
                environment.__class__ = changed_class
                met = change.added.is_met(situation=state.situation, moved=self.moved)
                said.append(met and bool(environment._check_success()))
                environment.__class__ = original
        return verdicts

    def _changed_class_(self, change: HiddenChange) -> type:
        """
        :param change: A changed check.
        :return: The task's class with the changed check in place of its own.
        """
        original = type(self.kitchen.environment)
        space = dict(vars(sys.modules[original.__module__]))
        before = set(space)
        exec(compile(change.source, "changed check", "exec"), space)
        methods = {name: value for name, value in space.items() if name not in before}
        return type("Changed", (original,), methods)


def fitting_changes(*, look: SecondLook, least: int = 2) -> list[HiddenChange]:
    """
    :param look: The task's end states.
    :param least: How many verdicts a change has to turn.
    :return: The changes that turn that many and leave both verdicts possible.
    """
    accepted = [state.accepted for state in look.states.end_states]
    changes = [unchanged(look.states.check), *every_change(look.states.check)]
    again, *others = look.decide(changes)
    print("verdicts that did not repeat:", sum(a != b for a, b in zip(again, accepted)))
    fitting = []
    for change, verdicts in zip(changes[1:], others, strict=True):
        turned = sum(a != b for a, b in zip(verdicts, again))
        if turned >= least and len(set(verdicts)) == 2:
            fitting.append(change)
            print("  fits:", change.kind, "|", change.words, "| turns", turned)
    return fitting


def draw_change(*, look: SecondLook, seed: int) -> HiddenChange:
    """
    :param look: The task's end states.
    :param seed: The lot.
    :return: One of the fitting changes; first its kind is drawn, then the change.
    """
    by_kind: dict[ChangeKind, list[HiddenChange]] = {}
    for change in fitting_changes(look=look):
        by_kind.setdefault(change.kind, []).append(change)
    dice = random.Random(f"{seed} {look.states.task}")
    return dice.choice(by_kind[dice.choice(sorted(by_kind))])


if __name__ == "__main__":
    task = sys.argv[1]
    change = None
    for start in range(2, len(sys.argv), 3):
        source, target, number = (
            Path(sys.argv[start]),
            Path(sys.argv[start + 1]),
            sys.argv[start + 2],
        )
        states = TaskStates.load(source / f"{task}_{number}.json")
        look = SecondLook(states=states)
        if change is None:
            change = draw_change(look=look, seed=20261225)
            print(task, "DRAWN:", change.kind, "|", change.words)
        [verdicts] = look.decide([change])
        ends = [
            replace(state, accepted=verdict)
            for state, verdict in zip(states.end_states, verdicts, strict=True)
        ]
        target.mkdir(parents=True, exist_ok=True)
        replace(states, end_states=ends, check=change.describe()).save(
            target / f"{task}_{number}.json"
        )
        print(task, number, "accepted now", sum(verdicts), "of", len(verdicts))
