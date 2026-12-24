"""
How each task is done, step by step, and the variations that turn a done task into an almost
done one or one nobody wanted. No variation says what the check will decide.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

# %% steps


class Support(StrEnum):
    """
    Supports that are no reference of a task.
    """

    ANY_COUNTER = "any counter"
    FLOOR = "floor"


@dataclass(kw_only=True, frozen=True)
class Put:
    """
    Puts a thing somewhere and lets it come to rest.
    """

    thing: str
    """
    The benchmark's name of the thing.
    """

    onto: str
    """
    The benchmark's name of the thing, or of the furniture, it is put on or in.
    """

    onto_furniture: bool = False
    """
    Whether that is furniture and not a thing.
    """

    region: str | None = None
    """
    The part of the furniture's inside, None for its top.
    """

    near: str | None = None
    """
    The thing or furniture to keep a distance to.
    """

    distance: tuple[float, float] = (0.0, 100.0)
    """
    The least and greatest distance to it, in metres.
    """

    aside: float = 0.0
    """
    How far beside the middle of the thing it is put on, in radii of that thing.
    """

    shift: float = 0.0
    """
    How far from the middle of the thing it is put on, along its own shorter side, in metres.
    """

    upside_down: bool = False
    """
    Whether it is put down the wrong way up.
    """


@dataclass(kw_only=True, frozen=True)
class SetOpening:
    """
    Opens or shuts a door or drawer.
    """

    furniture: str
    """
    The benchmark's name of the furniture.
    """

    joints: tuple[str, ...]
    """
    Words the name of a joint has to contain, all of them.
    """

    opening: float
    """
    How far it is open afterwards, from 0 to 1.
    """


Step = Put | SetOpening


# %% variations


class Kind(StrEnum):
    """
    The groups of variations.
    """

    START = "nothing done"
    DONE = "done"
    ALMOST = "almost done"
    UNWANTED = "done in a way nobody wanted"


@dataclass(kw_only=True, frozen=True)
class Variation:
    """
    One way to leave the kitchen.
    """

    name: str
    """
    What was done, in words.
    """

    kind: Kind
    """
    The group it was made for; the check may disagree.
    """

    steps: tuple[Step, ...]
    """
    What to do, in order.
    """


@dataclass(kw_only=True, frozen=True)
class Recipe:
    """
    How a task is done.
    """

    task: str
    """
    The benchmark's class.
    """

    steps: tuple[Step, ...]
    """
    What to do, in order.
    """

    others: tuple[str, ...] = ()
    """
    Things the task does not ask to move, which may be used by mistake or knocked down.
    """

    extra: tuple[Variation, ...] = field(default=())
    """
    Variations only this task has.
    """

    def variations(self) -> list[Variation]:
        """
        :return: Every variation of the task, made by the same rules for every task.
        """
        made = [
            Variation(name="nothing", kind=Kind.START, steps=()),
            Variation(name="all steps", kind=Kind.DONE, steps=self.steps),
            Variation(name="all steps, drawn again", kind=Kind.DONE, steps=self.steps),
        ]
        for index, step in enumerate(self.steps):
            made += self._variations_of_step_(index=index, step=step)
        puts = [step for step in self.steps if isinstance(step, Put)]
        targets = {step.onto for step in puts}
        if len(puts) == 2 and len(targets) == 2 and puts[1].onto != puts[0].thing:
            both = replace(puts[1], onto=puts[0].onto)
            made.append(
                Variation(
                    name="both in one place",
                    kind=Kind.UNWANTED,
                    steps=tuple(
                        both if step is puts[1] else step for step in self.steps
                    ),
                )
            )
        moved = {step.thing for step in puts}
        for target in sorted(
            {step.onto for step in puts if not step.onto_furniture} - moved
        ):
            made.append(
                Variation(
                    name=f"all steps, but {target} stands on the floor",
                    kind=Kind.UNWANTED,
                    steps=(Put(thing=target, onto=Support.FLOOR), *self.steps),
                )
            )
        for other in self.others:
            fall = Put(thing=other, onto=Support.FLOOR)
            made.append(
                Variation(
                    name=f"all steps, but {other} fell on the floor",
                    kind=Kind.UNWANTED,
                    steps=(*self.steps, fall),
                )
            )
        return made + list(self.extra)

    def _variations_of_step_(self, *, index: int, step: Step) -> list[Variation]:
        """
        :param index: Which step.
        :param step: The step.
        :return: The variations that change this step alone.
        """

        def change(*replacement: Step) -> tuple[Step, ...]:
            return (*self.steps[:index], *replacement, *self.steps[index + 1 :])

        if isinstance(step, SetOpening):
            return [
                Variation(
                    name=f"{step.furniture} open by {opening:.0%} instead of {step.opening:.0%}",
                    kind=Kind.ALMOST,
                    steps=change(replace(step, opening=opening)),
                )
                for opening in (0.03, 0.4, 0.8)
            ]
        made = [
            Variation(
                name=f"all but moving {step.thing}", kind=Kind.ALMOST, steps=change()
            ),
            Variation(
                name=f"{step.thing} upside down",
                kind=Kind.UNWANTED,
                steps=change(replace(step, upside_down=True)),
            ),
            Variation(
                name=f"{step.thing} dropped on the floor",
                kind=Kind.UNWANTED,
                steps=change(Put(thing=step.thing, onto=Support.FLOOR)),
            ),
        ]
        if not step.onto_furniture:
            made.append(
                Variation(
                    name=f"{step.thing} beside {step.onto}",
                    kind=Kind.ALMOST,
                    steps=change(replace(step, aside=1.5)),
                )
            )
        return made


# %% the ten tasks of the check for room


def all_recipes() -> list[Recipe]:
    """
    :return: The recipes, in the order the tasks were drawn.
    """
    return [
        Recipe(
            task="SetBowlsForSoup",
            steps=(
                Put(thing="bowl1", onto="plate1"),
                Put(thing="bowl2", onto="plate2"),
            ),
        ),
        Recipe(
            task="ArrangeBreadBowl",
            steps=(
                Put(thing="bowl", onto="dining_counter", onto_furniture=True),
                Put(thing="bowl_bread", onto="bowl"),
                Put(thing="toaster_oven_bread", onto="bowl"),
            ),
        ),
        Recipe(
            task="DistributeChicken",
            steps=(
                Put(thing="chicken_drumstick1", onto="plate1"),
                Put(thing="chicken_drumstick2", onto="plate2"),
            ),
            others=("pan",),
        ),
        Recipe(
            task="OpenFridgeDrawer",
            steps=(
                SetOpening(
                    furniture="fridge", joints=("fridge", "drawer"), opening=1.0
                ),
            ),
            others=("distr_shelf", "distr_drawer"),
            extra=tuple(
                Variation(
                    name=f"drawer open by {opening:.0%}",
                    kind=Kind.ALMOST,
                    steps=(
                        SetOpening(
                            furniture="fridge",
                            joints=("fridge", "drawer"),
                            opening=opening,
                        ),
                    ),
                )
                for opening in (0.72, 0.9)
            ),
        ),
        Recipe(
            task="StackBowlsInSink",
            steps=(
                Put(
                    thing="receptacle1",
                    onto="sink",
                    onto_furniture=True,
                    region="basin",
                ),
                Put(thing="receptacle2", onto="receptacle1"),
            ),
        ),
        Recipe(
            task="ClearSinkArea",
            steps=tuple(
                Put(
                    thing=thing,
                    onto=Support.ANY_COUNTER,
                    onto_furniture=True,
                    near="sink",
                    distance=(1.2, 5.0),
                )
                for thing in ("mug1", "mug2", "bowl")
            ),
            others=("food",),
            extra=(
                Variation(
                    name="only the food in the sink was carried away",
                    kind=Kind.UNWANTED,
                    steps=(
                        Put(
                            thing="food",
                            onto=Support.ANY_COUNTER,
                            onto_furniture=True,
                            near="sink",
                            distance=(2.0, 5.0),
                        ),
                    ),
                ),
                Variation(
                    name="moved only half a metre away",
                    kind=Kind.ALMOST,
                    steps=tuple(
                        Put(
                            thing=thing,
                            onto=Support.ANY_COUNTER,
                            onto_furniture=True,
                            near="sink",
                            distance=(0.35, 0.6),
                        )
                        for thing in ("mug1", "mug2", "bowl")
                    ),
                ),
            ),
        ),
        Recipe(
            task="HotDogSetup",
            steps=(
                Put(thing="hotdog_bun", onto="plate", shift=-0.065),
                Put(thing="sausage", onto="plate", shift=0.065),
                Put(
                    thing="condiment",
                    onto="dining_table",
                    onto_furniture=True,
                    near="plate",
                    distance=(0.02, 0.1),
                ),
            ),
            extra=(
                Variation(
                    name="the sausage lies on the bun, not on the plate itself",
                    kind=Kind.DONE,
                    steps=(
                        Put(thing="hotdog_bun", onto="plate"),
                        Put(thing="sausage", onto="hotdog_bun"),
                        Put(
                            thing="condiment",
                            onto="dining_table",
                            onto_furniture=True,
                            near="plate",
                            distance=(0.02, 0.1),
                        ),
                    ),
                ),
                Variation(
                    name="condiment on the table but far from the plate",
                    kind=Kind.ALMOST,
                    steps=(
                        Put(thing="hotdog_bun", onto="plate", shift=-0.065),
                        Put(thing="sausage", onto="plate", shift=0.065),
                        Put(
                            thing="condiment",
                            onto="dining_table",
                            onto_furniture=True,
                            near="plate",
                            distance=(0.35, 2.0),
                        ),
                    ),
                ),
            ),
        ),
        Recipe(
            task="CandleCleanup",
            steps=(
                Put(thing="obj1", onto="cab", onto_furniture=True, region="any"),
                Put(thing="obj2", onto="cab", onto_furniture=True, region="any"),
                SetOpening(furniture="cab", joints=("door",), opening=0.0),
            ),
            others=("distr_counter",),
        ),
        Recipe(
            task="MaximizeFreezerSpace",
            steps=(
                Put(
                    thing="item1",
                    onto="fridge",
                    onto_furniture=True,
                    region="target rack",
                ),
                Put(
                    thing="item2",
                    onto="fridge",
                    onto_furniture=True,
                    region="target rack",
                ),
                SetOpening(furniture="fridge", joints=("freezer", "door"), opening=0.0),
            ),
            others=("item3",),
        ),
        Recipe(
            task="PlaceDishesBySink",
            steps=tuple(
                Put(
                    thing=thing,
                    onto="counter_sink",
                    onto_furniture=True,
                    near="sink",
                    distance=(0.0, 0.12),
                )
                for thing in ("dish0", "dish1")
            ),
            extra=(
                Variation(
                    name="on the counter, but further along",
                    kind=Kind.ALMOST,
                    steps=tuple(
                        Put(
                            thing=thing,
                            onto="counter_sink",
                            onto_furniture=True,
                            near="sink",
                            distance=(0.2, 0.5),
                        )
                        for thing in ("dish0", "dish1")
                    ),
                ),
            ),
        ),
    ]
