"""
Leaves the kitchen of a drawn task in every way of one half and saves what every check
says.

Runs in the simulator's Python environment: PYTHONPATH=. python
second_check/build_ways.py <task> <1 for scored, 2 for asked> <folder>
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from robocasa.models.fixtures import Fixture

from drawn_recipes import WideRecipe, drawn_recipes
from hidden_changes import ChangeKind, HiddenChange, every_change
from kitchen import Kitchen, NoRoom
from recipes import Kind, Put, SetOpening, Step
from situation import EndState
from ways import House

# %% a kitchen that knows more parts


@dataclass(kw_only=True)
class NoDoor(Exception):
    """
    Raised when the furniture of this house has no such door.
    """

    step: SetOpening
    """
    The step that could not be done.
    """

    def __str__(self) -> str:
        """
        :return: What is missing.
        """
        return f"{self.step.furniture} has no {' '.join(self.step.joints)}"


@dataclass(kw_only=True)
class NoThing(Exception):
    """
    Raised when a way needs a thing this house does not have.
    """

    step: Put
    """
    The step that could not be done.
    """

    def __str__(self) -> str:
        """
        :return: What is missing.
        """
        return f"there is no {self.step.thing}"


@dataclass(kw_only=True)
class DrawnKitchen(Kitchen):
    """
    A kitchen of a drawn task, which may lack some things and doors of its recipe.
    """

    def do(self, step: Step) -> None:
        """
        As :meth:`Kitchen.do`, for houses that may lack what a way needs.

        :param step: The step.
        :raises NoThing: If there is no such thing.
        :raises NoDoor: If the furniture has no such door.
        """
        if isinstance(step, Put) and step.thing not in self.environment.objects:
            raise NoThing(step=step)
        if isinstance(step, SetOpening):
            furniture = self.references[step.furniture]
            names = [
                joint.lower().replace(furniture.name.lower(), "")
                for joint in furniture._joint_infos
            ]
            if not any(all(word in name for word in step.joints) for name in names):
                raise NoDoor(step=step)
        super().do(step)

    def _regions_(self, *, furniture: Fixture, wanted: str) -> list[str]:
        """
        As :meth:`Kitchen._regions_`, with the two racks of a refrigerator a task names.

        :param furniture: The furniture.
        :param wanted: Which of its parts.
        :return: The names of these parts.
        """
        if wanted not in ("source rack", "destination rack"):
            return super()._regions_(furniture=furniture, wanted=wanted)
        environment = self.environment
        index = (
            environment.source_rack_index
            if wanted == "source rack"
            else environment.dest_rack_index
        )
        return list(
            furniture.get_reset_regions(
                environment, compartment="fridge", rack_index=index
            )
        )

    def judge(self, changes: list[HiddenChange]) -> list[bool]:
        """
        :param changes: Changed checks.
        :return: What each of them says of the kitchen now.
        """
        original = type(self.environment)
        verdicts = []
        for change in changes:
            self.environment.__class__ = self.changed_class(change=change)
            verdicts.append(bool(self.environment._check_success()))
            self.environment.__class__ = original
        return verdicts


# %% building


def open_house(*, recipe: WideRecipe, first_seed: int, tries: int = 12) -> DrawnKitchen:
    """
    :param recipe: How the task is done.
    :param first_seed: The first seed to try, 1 for a scored house and 2 for one to ask about;
        then every second one.
    :param tries: How many to try.
    :return: The first house that has everything the steps need, else the last one.
    """
    needed = {step.thing for step in recipe.steps if isinstance(step, Put)}
    for seed in range(first_seed, first_seed + 2 * tries, 2):
        kitchen = DrawnKitchen(task=recipe.task, seed=seed)
        if needed <= set(kitchen.environment.objects):
            break
    return kitchen


def build(*, recipe: WideRecipe, half: int, most: int = 7) -> House:
    """
    :param recipe: How the task is done.
    :param half: 1 for the scored half of the ways, 2 for those that can be asked about.
    :param most: The most right ways, and the most other ways, that are made.
    :return: The kitchen and the ways it was left.
    """
    kitchen = open_house(recipe=recipe, first_seed=half)
    start = kitchen.situation()
    changes = [
        change
        for change in every_change(kitchen.check_source())
        if change.kind is ChangeKind.NUMBER
    ]
    end_states, failures, verdicts = [], [], []
    for way in recipe.halves()[half - 1]:
        alike = [
            state
            for state in end_states
            if (state.kind == Kind.DONE) is (way.kind is Kind.DONE)
        ]
        if len(alike) >= most:
            continue
        kitchen.restart()
        try:
            for step in way.steps:
                kitchen.do(step)
        except (NoRoom, NoDoor, NoThing) as reason:
            failures.append(f"{way.name}: {reason}")
            continue
        kitchen.settle(seconds=1.5)
        state = EndState(
            name=way.name,
            kind=way.kind,
            situation=kitchen.situation(),
            accepted=kitchen.is_accepted(),
            simulator_positions=kitchen.environment.sim.data.qpos.tolist(),
        )
        end_states.append(state)
        verdicts.append(kitchen.judge(changes))
        found = state.situation.mishaps()
        print(
            recipe.task,
            half,
            "|",
            way.kind,
            "|",
            way.name,
            "|",
            state.accepted,
            found,
            flush=True,
        )
    return House(
        task=recipe.task,
        seed=kitchen.seed,
        instruction=kitchen.environment.get_ep_meta()["lang"],
        start=start,
        end_states=end_states,
        names=kitchen.words
        | {
            name: kitchen.furniture_words[fixture.name]
            for name, fixture in kitchen.references.items()
        },
        check=kitchen.check_source(),
        other_numbers={
            change.words: [row[number] for row in verdicts]
            for number, change in enumerate(changes)
        },
        failures=failures,
    )


if __name__ == "__main__":
    task, number, folder = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
    drawn = next(recipe for recipe in drawn_recipes() if recipe.task == task)
    house = build(recipe=drawn, half=number)
    house.save(folder / f"{task}_{number}.json.gz")
    print("could not make:", house.failures)
