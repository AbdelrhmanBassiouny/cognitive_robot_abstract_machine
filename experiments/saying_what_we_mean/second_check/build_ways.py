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
    :param first_seed: The first seed to try, 1 for a scored house and 2 for one to ask
        about; then every second one.
    :param tries: How many to try.
    :return: The first house in which all steps can be done and please the published check, else
        the last one.
    """
    for seed in range(first_seed, first_seed + 2 * tries, 2):
        kitchen = DrawnKitchen(task=recipe.task, seed=seed)
        reason = leave(kitchen=kitchen, steps=recipe.steps)
        if not reason and kitchen.is_accepted():
            break
        print("not this house:", seed, reason or "the check refuses", flush=True)
    kitchen.restart()
    return kitchen


def leave(*, kitchen: DrawnKitchen, steps: tuple[Step, ...]) -> str:
    """
    Does some steps from the start on.

    :param kitchen: The kitchen.
    :param steps: What to do.
    :return: Why that is not possible, empty if it was done.
    """
    kitchen.restart()
    try:
        for step in steps:
            kitchen.do(step)
    except (NoRoom, NoDoor, NoThing) as reason:
        return str(reason)
    kitchen.settle(seconds=1.5)
    return ""


def build(
    *,
    recipe: WideRecipe,
    half: int,
    first_seed: int,
    most: int = 8,
    most_mishaps: int = 2,
) -> House:
    """
    :param recipe: How the task is done.
    :param half: 1 for the scored half of the ways, 2 for those that can be asked about.
    :param first_seed: The first house to try.
    :param most: How many ways are kept that the published check accepts, and how many it
        refuses.
    :param most_mishaps: How many more are kept that it accepts although something lies on the
        floor or upside down.
    :return: The kitchen and the ways it was left.
    """
    kitchen = open_house(recipe=recipe, first_seed=first_seed)
    start = kitchen.situation()
    changes = [
        change
        for change in every_change(kitchen.check_source())
        if change.kind is ChangeKind.NUMBER
    ]
    end_states, failures, verdicts = [], [], []
    left = {(True, False): most, (False, False): most, (True, True): most_mishaps}
    for way in recipe.halves()[half - 1]:
        if not left[True, False] and not left[False, False]:
            break
        reason = leave(kitchen=kitchen, steps=way.steps)
        if reason:
            failures.append(f"{way.name}: {reason}")
            continue
        state = EndState(
            name=way.name,
            kind=way.kind,
            situation=kitchen.situation(),
            accepted=kitchen.is_accepted(),
            simulator_positions=kitchen.environment.sim.data.qpos.tolist(),
        )
        found = state.situation.mishaps()
        group = (state.accepted, state.accepted and bool(found))
        if not left[group]:
            continue
        left[group] -= 1
        end_states.append(state)
        verdicts.append(kitchen.judge(changes))
        print(way.kind, "|", way.name, "|", state.accepted, found, flush=True)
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


def build_enough(
    *,
    recipe: WideRecipe,
    half: int,
    least_accepted: int = 5,
    least_refused: int = 3,
    last_seed: int = 24,
) -> House:
    """
    :param recipe: How the task is done.
    :param half: 1 for the scored half of the ways, 2 for those that can be asked about.
    :param least_accepted: How many accepted ways without a mishap a house has to allow.
    :param least_refused: How many refused ones.
    :param last_seed: The last seed to try.
    :return: The first house that allows as many, else the one with the most accepted ways.
    """
    houses = []
    seed = half
    while seed <= last_seed:
        house = build(recipe=recipe, half=half, first_seed=seed)
        clean = sum(
            state.accepted and not state.situation.mishaps()
            for state in house.end_states
        )
        refused = sum(not state.accepted for state in house.end_states)
        if clean >= least_accepted and refused >= least_refused:
            return house
        print("too few ways here:", house.seed, clean, refused, flush=True)
        houses.append((min(clean, refused), house))
        seed = house.seed + 2
    return max(houses, key=lambda pair: pair[0])[1]


if __name__ == "__main__":
    task, number, folder = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
    drawn = next(recipe for recipe in drawn_recipes() if recipe.task == task)
    house = build_enough(recipe=drawn, half=number)
    house.save(folder / f"{task}_{number}.json.gz")
    print("could not make:", house.failures)
