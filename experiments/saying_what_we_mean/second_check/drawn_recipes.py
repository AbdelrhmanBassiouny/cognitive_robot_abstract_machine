"""
How the twenty drawn tasks are done, and the many ways each kitchen is left: right ones
that differ in what the order leaves open, almost right ones and unwanted ones.

No way says what a check will decide.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from itertools import zip_longest

from recipes import Kind, Put, Recipe, SetOpening, Step, Support, Variation

# %% ways


@dataclass(kw_only=True, frozen=True)
class WideRecipe(Recipe):
    """
    A recipe with about twice as many ways to leave the kitchen.
    """

    surface: str = Support.ANY_COUNTER
    """
    The furniture on which the things stand that the others are put on or next to.
    """

    free_doors: tuple[SetOpening, ...] = ()
    """
    Doors whose position the order leaves open.
    """

    distances: tuple[tuple[float, float], ...] = ()
    """
    Other distances to try where a thing is put next to another one.
    """

    also_right: tuple[tuple[Step, ...], ...] = ()
    """
    Other steps that carry the order out just as well.
    """

    @property
    def targets(self) -> list[str]:
        """
        :return: The things the others are put on or next to, which are not moved
            themselves.
        """
        puts = [step for step in self.steps if isinstance(step, Put)]
        named = [step.onto for step in puts if not step.onto_furniture]
        named += [step.near for step in puts if step.near is not None]
        return sorted(set(named) - {step.thing for step in puts})

    def variations(self) -> list[Variation]:
        return [
            *super().variations(),
            *(way for pair in self.right_pairs() for way in pair),
            *self.other_distances(),
            *self.wrong_places(),
        ]

    def right_pairs(
        self, *, number: int = 14, seed: int = 20261230, tries: int = 300
    ) -> list[tuple[Variation, Variation]]:
        """
        :param number: How many pairs to draw.
        :param tries: How many draws to make at most; one that repeats a way is not kept.
        :param seed: The lot.
        :return: Ways to carry the order out in which everything it leaves open is settled by
            lot. The second of a pair settles each of these things the other way.
        """
        dice = random.Random(f"{seed} {self.task}")
        puts = [step for step in self.steps if isinstance(step, Put)]
        can_turn = len(puts) > 1 and not (
            {step.thing for step in puts} & {step.onto for step in puts}
        )
        idle = (*self.targets, *self.others)
        pairs: list[tuple[Variation, Variation]] = []
        drawn = {self.steps}
        for _ in range(tries):
            if len(pairs) == number:
                break
            moved = {thing for thing in idle if dice.random() < 0.5}
            is_turned = can_turn and dice.random() < 0.5
            mains = dice.sample((self.steps, self.steps, *self.also_right), 2)
            offs = dice.sample((-0.03, 0.0, 0.03), 2)
            is_shut = [dice.random() < 0.5 for _ in self.free_doors]
            is_near = dice.random() < 0.5
            middle = dice.uniform(0.35, 0.65)
            ways = [
                self._settle_(
                    name=f"all steps, free way {len(pairs) + 1}{letter}",
                    moves=self._draw_moves_(
                        things=[
                            thing for thing in idle if (thing in moved) is not is_second
                        ],
                        dice=dice,
                    ),
                    main=main[::-1]
                    if can_turn and is_turned is not is_second
                    else main,
                    off=off,
                    part=(0.0, middle) if is_near is not is_second else (middle, 1.0),
                    openings=[
                        0.0
                        if shut is not is_second
                        else round(dice.uniform(0.4, 1.0), 2)
                        for shut in is_shut
                    ],
                )
                for letter, is_second, main, off in zip(
                    "ab", (False, True), mains, offs, strict=True
                )
            ]
            steps = {way.steps for way in ways}
            if len(steps) < 2 or steps & drawn:
                continue
            drawn |= steps
            pairs.append((ways[0], ways[1]))
        return pairs

    def _settle_(
        self,
        *,
        name: str,
        moves: list[Put],
        main: tuple[Step, ...],
        off: float,
        part: tuple[float, float],
        openings: list[float],
    ) -> Variation:
        """
        :param name: What to call the way.
        :param moves: Which things are moved first, and how.
        :param main: The steps that carry the order out.
        :param off: How far from the middle things are put on others, in metres.
        :param part: Which part of the right distances is used where a thing is put next to
            another one, from 0 to 1.
        :param openings: How far each free door is open at the end.
        :return: The way.
        """
        steps: list[Step] = [*moves]
        steps += [
            replace(
                step,
                shift=step.shift if step.onto_furniture else step.shift + off,
                distance=step.distance
                if step.near is None
                else tuple(
                    step.distance[0] + share * (step.distance[1] - step.distance[0])
                    for share in part
                ),
            )
            if isinstance(step, Put)
            else step
            for step in main
        ]
        steps += [
            replace(door, opening=opening)
            for door, opening in zip(self.free_doors, openings, strict=True)
        ]
        return Variation(name=name, kind=Kind.DONE, steps=tuple(steps))

    def _draw_moves_(self, *, things: list[str], dice: random.Random) -> list[Put]:
        """
        :param things: Things the order does not ask to move.
        :param dice: The lot.
        :return: A step for each that moves it a little, further or far, each by its own lot.
        """
        moves = []
        for thing in things:
            low, width = dice.choice(((0.12, 0.13), (0.25, 0.2), (0.5, 1.5)))
            low += round(dice.uniform(0.0, 0.05), 3)
            moves.append(
                Put(
                    thing=thing,
                    onto=self.surface if thing in self.targets else Support.ANY_COUNTER,
                    onto_furniture=True,
                    near=thing,
                    distance=(low, low + width),
                )
            )
        return moves

    def other_distances(self) -> list[Variation]:
        """
        :return: All steps, with everything that is put next to something put at another
            distance.
        """
        return [
            Variation(
                name=f"all steps, but {low:g} to {high:g} m away",
                kind=Kind.ALMOST,
                steps=tuple(
                    replace(step, distance=(low, high))
                    if isinstance(step, Put) and step.near is not None
                    else step
                    for step in self.steps
                ),
            )
            for low, high in self.distances
        ]

    def wrong_places(self) -> list[Variation]:
        """
        :return: All steps, with one thing put on some counter instead, or on a counter beside
            the furniture it belongs in; everything put on some counter or on the floor; and, of
            three steps or more, one step alone.
        """
        ways = [
            Variation(
                name=f"everything put on {words}",
                kind=Kind.UNWANTED,
                steps=tuple(
                    Put(thing=step.thing, onto=support, onto_furniture=True)
                    for step in self.steps
                    if isinstance(step, Put)
                ),
            )
            for words, support in (
                ("some counter", Support.ANY_COUNTER),
                ("the floor", Support.FLOOR),
            )
        ]
        for index, step in enumerate(self.steps):
            if isinstance(step, Put):
                lost = Put(
                    thing=step.thing, onto=Support.ANY_COUNTER, onto_furniture=True
                )
                ways.append(
                    Variation(
                        name=f"{step.thing} put on some counter instead",
                        kind=Kind.ALMOST,
                        steps=(*self.steps[:index], lost, *self.steps[index + 1 :]),
                    )
                )
            if isinstance(step, Put) and step.region is not None:
                close = beside(
                    thing=step.thing,
                    near=step.onto,
                    onto=Support.ANY_COUNTER,
                    far=(0.0, 0.4),
                )
                ways.append(
                    Variation(
                        name=f"{step.thing} on a counter beside {step.onto}",
                        kind=Kind.ALMOST,
                        steps=(*self.steps[:index], close, *self.steps[index + 1 :]),
                    )
                )
            if len(self.steps) > 2:
                ways.append(
                    Variation(
                        name=f"only step {index + 1}", kind=Kind.ALMOST, steps=(step,)
                    )
                )
        return ways

    def halves(self, *, seed: int = 20261227) -> list[list[Variation]]:
        """
        Splits the ways by lot, so that no way is both scored and asked about; pairs
        stay together.

        :param seed: The lot.
        :return: The ways that are scored and those that can be asked about, in the
            order they are tried: a right one, another one, and so on.
        """
        dice = random.Random(f"{seed} {self.task}")
        pairs = [list(pair) for pair in self.right_pairs()]
        paired = {way.name for pair in pairs for way in pair}
        sorts: list[list[list[Variation]]] = [[], []]
        for is_right in (True, False):
            groups: dict[tuple[Step, ...], list[Variation]] = {}
            for way in self.variations():
                if (way.kind is Kind.DONE) is is_right and way.name not in paired:
                    groups.setdefault(way.steps, []).append(way)
            lots = [*groups.values(), *(pairs if is_right else [])]
            dice.shuffle(lots)
            taken: list[list[Variation]] = [[], []]
            for lot in lots:
                min(taken, key=len).extend(lot)
            for half, ways in zip(sorts, taken, strict=True):
                half.append(ways)
        return [
            [way for pair in zip_longest(*half) for way in pair if way is not None]
            for half in sorts
        ]


# %% the drawn tasks


def beside(*, thing: str, near: str, onto: str, far: tuple[float, float]) -> Put:
    """
    :param thing: What is put down.
    :param near: What it is put next to.
    :param onto: The furniture it is put on.
    :param far: The least and the greatest distance, in metres.
    :return: The step.
    """
    return Put(thing=thing, onto=onto, onto_furniture=True, near=near, distance=far)


def into(*, thing: str, furniture: str, region: str = "any") -> Put:
    """
    :param thing: What is put away.
    :param furniture: The furniture it is put in.
    :param region: Which part of it.
    :return: The step.
    """
    return Put(thing=thing, onto=furniture, onto_furniture=True, region=region)


def door_of(furniture: str, *words: str, opening: float = 1.0) -> SetOpening:
    """
    :param furniture: The furniture.
    :param words: Words the name of the door has to contain.
    :param opening: How far it is open afterwards.
    :return: The step.
    """
    return SetOpening(furniture=furniture, joints=words, opening=opening)


def drawn_recipes() -> list[WideRecipe]:
    """
    :return: The recipes of the tuning tasks, in the order the tasks were drawn.
    """
    return [
        WideRecipe(
            task="CoolBakedCake",
            steps=(
                Put(thing="cake", onto="container"),
                door_of("oven", "door", opening=0.0),
            ),
            others=("cake_container",),
            surface="counter",
            also_right=tuple(
                (
                    Put(thing="cake", onto="container", shift=shift),
                    door_of("oven", "door", opening=0.0),
                )
                for shift in (-0.06, -0.015, 0.015, 0.06)
            ),
        ),
        WideRecipe(
            task="BreadSetupSlicing",
            steps=(
                Put(thing="obj_0", onto="receptacle", shift=-0.07),
                Put(thing="obj_1", onto="receptacle"),
                Put(thing="obj_2", onto="receptacle", shift=0.07),
            ),
            others=("obj_0_container",),
            surface="counter",
        ),
        WideRecipe(
            task="PortionInTupperware",
            steps=(
                Put(thing="cooked_food1", onto="tupperware1"),
                Put(thing="vegetable1", onto="tupperware1"),
                Put(thing="cooked_food2", onto="tupperware2"),
                Put(thing="vegetable2", onto="tupperware2"),
            ),
            others=("plate",),
            surface="dining_counter",
            also_right=(
                (
                    Put(thing="cooked_food1", onto="tupperware2"),
                    Put(thing="vegetable1", onto="tupperware2"),
                    Put(thing="cooked_food2", onto="tupperware1"),
                    Put(thing="vegetable2", onto="tupperware1"),
                ),
                (
                    Put(thing="cooked_food1", onto="tupperware1"),
                    Put(thing="vegetable2", onto="tupperware1"),
                    Put(thing="cooked_food2", onto="tupperware2"),
                    Put(thing="vegetable1", onto="tupperware2"),
                ),
            ),
            extra=(
                Variation(
                    name="both cooked foods in one, both vegetables in the other",
                    kind=Kind.UNWANTED,
                    steps=(
                        Put(thing="cooked_food1", onto="tupperware1"),
                        Put(thing="cooked_food2", onto="tupperware1"),
                        Put(thing="vegetable1", onto="tupperware2"),
                        Put(thing="vegetable2", onto="tupperware2"),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="CondimentCollection",
            steps=(
                into(thing="condiment1", furniture="cab"),
                into(thing="condiment2", furniture="cab"),
            ),
            others=("distr_counter", "distr_cab"),
            surface="counter",
            free_doors=(door_of("cab", "door"),),
            also_right=(
                (
                    into(thing="condiment1", furniture="cab", region="level0"),
                    into(thing="condiment2", furniture="cab", region="level0"),
                ),
                (
                    into(thing="condiment1", furniture="cab", region="level1"),
                    into(thing="condiment2", furniture="cab", region="level1"),
                ),
            ),
        ),
        WideRecipe(
            task="OrganizeMetallicUtensils",
            steps=tuple(
                into(thing=thing, furniture="drawer")
                for thing in (
                    "metallic_utensil",
                    "metallic_utensil_2",
                    "third_metallic_utensil",
                )
            ),
            others=("wooden_spoon", "second_wooden_spoon"),
            surface="dining_counter",
            extra=(
                Variation(
                    name="the wooden spoon went into the drawer too",
                    kind=Kind.UNWANTED,
                    steps=tuple(
                        into(thing=thing, furniture="drawer")
                        for thing in (
                            "metallic_utensil",
                            "metallic_utensil_2",
                            "third_metallic_utensil",
                            "wooden_spoon",
                        )
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="ClearFreezer",
            steps=tuple(
                Put(thing=thing, onto="bowl") for thing in ("item1", "item2", "item3")
            ),
            surface="counter",
            free_doors=(door_of("fridge", "freezer", "door"),),
        ),
        WideRecipe(
            task="MatchCupAndDrink",
            steps=(
                beside(
                    thing="wine_bottle",
                    near="wine_glass",
                    onto="dining_counter",
                    far=(0.02, 0.07),
                ),
                beside(
                    thing="juice_bottle",
                    near="glass_cup",
                    onto="dining_counter",
                    far=(0.02, 0.07),
                ),
            ),
            surface="dining_counter",
            distances=(
                (0.0, 0.02),
                (0.07, 0.12),
                (0.17, 0.25),
                (0.3, 0.45),
                (0.5, 1.5),
            ),
            extra=(
                Variation(
                    name="each bottle beside the other glass",
                    kind=Kind.UNWANTED,
                    steps=(
                        beside(
                            thing="wine_bottle",
                            near="glass_cup",
                            onto="dining_counter",
                            far=(0.02, 0.07),
                        ),
                        beside(
                            thing="juice_bottle",
                            near="wine_glass",
                            onto="dining_counter",
                            far=(0.02, 0.07),
                        ),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="MakeFruitBowl",
            steps=(
                Put(thing="fruit1", onto="bowl"),
                Put(thing="fruit2", onto="bowl"),
                door_of("cab", "door", opening=0.0),
            ),
            others=("distr_cab",),
            surface="counter",
        ),
        WideRecipe(
            task="ClusterItemsForClearing",
            steps=tuple(
                beside(
                    thing=thing,
                    near="anchor_item",
                    onto="dining_table",
                    far=(0.02, 0.09),
                )
                for thing in ("item1", "item2")
            ),
            surface="dining_table",
            distances=((0.0, 0.02), (0.1, 0.14), (0.2, 0.3), (0.35, 0.5), (0.6, 2.0)),
        ),
        WideRecipe(
            task="PrewashFoodSorting",
            steps=(
                Put(thing="food1", onto="bowl1"),
                Put(thing="food2", onto="bowl1"),
                Put(thing="food3", onto="bowl2"),
            ),
            surface="counter",
            free_doors=(door_of("cabinet", "door"),),
            also_right=(
                (
                    Put(thing="food1", onto="bowl2"),
                    Put(thing="food2", onto="bowl2"),
                    Put(thing="food3", onto="bowl1"),
                ),
            ),
            extra=(
                Variation(
                    name="everything in one bowl",
                    kind=Kind.UNWANTED,
                    steps=(
                        Put(thing="food1", onto="bowl1"),
                        Put(thing="food2", onto="bowl1"),
                        Put(thing="food3", onto="bowl1"),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="PickPlaceToasterOvenToCounter",
            steps=(Put(thing="obj", onto="container"),),
            surface="counter",
            free_doors=(door_of("toaster_oven", "door"),),
            also_right=(
                (Put(thing="obj", onto="container", shift=0.03),),
                (Put(thing="obj", onto="container", shift=-0.03),),
            ),
            extra=(
                Variation(
                    name="the bread lies at the rim of the plate",
                    kind=Kind.ALMOST,
                    steps=(Put(thing="obj", onto="container", shift=0.09),),
                ),
                Variation(
                    name="the plate was put away first, the bread lies on the counter",
                    kind=Kind.UNWANTED,
                    steps=(
                        beside(
                            thing="obj",
                            near="container",
                            onto="counter",
                            far=(0.1, 0.6),
                        ),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="SanitizePrepCuttingBoard",
            steps=tuple(
                beside(
                    thing=thing,
                    near="cutting_board",
                    onto=Support.ANY_COUNTER,
                    far=(0.01, 0.08),
                )
                for thing in ("spray", "dish_brush")
            ),
            free_doors=(door_of("cabinet", "door"),),
            distances=((0.0, 0.02), (0.08, 0.14), (0.22, 0.3), (0.4, 0.6), (0.8, 2.0)),
        ),
        WideRecipe(
            task="FillKettle",
            steps=(into(thing="obj", furniture="sink", region="basin"),),
            others=("distr_sink",),
            free_doors=(door_of("cab", "door"),),
            extra=(
                Variation(
                    name="the kettle stands on the counter by the sink",
                    kind=Kind.ALMOST,
                    steps=(
                        beside(
                            thing="obj",
                            near="sink",
                            onto=Support.ANY_COUNTER,
                            far=(0.0, 0.2),
                        ),
                    ),
                ),
                Variation(
                    name="the kettle stands on some counter",
                    kind=Kind.ALMOST,
                    steps=(
                        beside(
                            thing="obj",
                            near="sink",
                            onto=Support.ANY_COUNTER,
                            far=(0.4, 2.0),
                        ),
                    ),
                ),
                Variation(
                    name="only the cabinet was opened",
                    kind=Kind.ALMOST,
                    steps=(door_of("cab", "door"),),
                ),
                Variation(
                    name="the kettle stands upside down, the cabinet is open",
                    kind=Kind.UNWANTED,
                    steps=(
                        replace(
                            into(thing="obj", furniture="sink", region="basin"),
                            upside_down=True,
                        ),
                        door_of("cab", "door"),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="BreadAndCheese",
            steps=(
                Put(thing="obj", onto="container", shift=-0.06),
                Put(thing="obj2", onto="container", shift=0.06),
            ),
            surface="counter",
            also_right=(
                (
                    Put(thing="obj", onto="container", shift=0.05),
                    Put(thing="obj2", onto="container", shift=-0.05),
                ),
                (
                    Put(thing="obj", onto="container"),
                    Put(thing="obj2", onto="container"),
                ),
            ),
            extra=(
                Variation(
                    name="the cheese lies on the bread",
                    kind=Kind.ALMOST,
                    steps=(
                        Put(thing="obj", onto="container"),
                        Put(thing="obj2", onto="obj"),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="AlcoholServingPrep",
            steps=(
                Put(thing="alcohol", onto="dining_table", onto_furniture=True),
                Put(thing="cup", onto="dining_table", onto_furniture=True),
                door_of("cab", "door"),
            ),
            others=("decoration", "distr_counter"),
            surface="dining_table",
            free_doors=(door_of("cab", "door"),),
            also_right=(
                tuple(
                    beside(
                        thing=thing,
                        near="decoration",
                        onto="dining_table",
                        far=(0.02, 0.15),
                    )
                    for thing in ("alcohol", "cup")
                ),
            ),
            extra=(
                Variation(
                    name="both stand on another counter",
                    kind=Kind.ALMOST,
                    steps=tuple(
                        beside(
                            thing=thing,
                            near="sink",
                            onto=Support.ANY_COUNTER,
                            far=(0.0, 0.6),
                        )
                        for thing in ("alcohol", "cup")
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="MeatSkewerAssembly",
            steps=(
                Put(thing="skewer1", onto="oven_tray", shift=-0.05),
                Put(thing="skewer2", onto="oven_tray", shift=0.05),
            ),
            others=("skewer_plate",),
            surface="dining_counter",
            also_right=(
                (
                    Put(thing="skewer1", onto="oven_tray", shift=0.05),
                    Put(thing="skewer2", onto="oven_tray", shift=-0.05),
                ),
            ),
        ),
        WideRecipe(
            task="OrganizeBakingIngredients",
            steps=tuple(
                beside(thing=thing, near="bowl", onto="counter", far=(0.0, 0.03))
                for thing in ("egg1", "egg2", "milk")
            ),
            surface="counter",
            distances=((0.03, 0.06), (0.08, 0.14), (0.2, 0.3), (0.4, 1.5)),
        ),
        WideRecipe(
            task="RearrangeFridgeItems",
            steps=(
                into(
                    thing="item1_source", furniture="fridge", region="destination rack"
                ),
                into(
                    thing="item2_source", furniture="fridge", region="destination rack"
                ),
                into(thing="pitcher", furniture="fridge", region="source rack"),
            ),
            surface="counter",
            free_doors=(door_of("fridge", "fridge", "door"),),
            also_right=tuple(
                tuple(
                    into(
                        thing=thing,
                        furniture="fridge",
                        region="source rack"
                        if thing == "pitcher"
                        else "destination rack",
                    )
                    for thing in order
                )
                for order in (
                    ("pitcher", "item1_source", "item2_source"),
                    ("item2_source", "pitcher", "item1_source"),
                    ("item2_source", "item1_source", "pitcher"),
                )
            ),
        ),
        WideRecipe(
            task="CutBuffetPizza",
            steps=(
                Put(thing="pizza_cutter", onto="dining_counter", onto_furniture=True),
            ),
            others=("pizza", "distractor_mug"),
            surface="dining_counter",
            also_right=(
                (
                    beside(
                        thing="pizza_cutter",
                        near="pizza",
                        onto="dining_counter",
                        far=(0.0, 0.06),
                    ),
                ),
                (
                    beside(
                        thing="pizza_cutter",
                        near="pizza",
                        onto="dining_counter",
                        far=(0.4, 2.0),
                    ),
                ),
            ),
            extra=(
                Variation(
                    name="the cutter lies on the pizza",
                    kind=Kind.ALMOST,
                    steps=(Put(thing="pizza_cutter", onto="pizza"),),
                ),
                Variation(
                    name="the cutter lies on another counter",
                    kind=Kind.ALMOST,
                    steps=(
                        beside(
                            thing="pizza_cutter",
                            near="dining_counter",
                            onto=Support.ANY_COUNTER,
                            far=(0.3, 5.0),
                        ),
                    ),
                ),
                Variation(
                    name="the pizza was carried to another counter",
                    kind=Kind.UNWANTED,
                    steps=(
                        Put(
                            thing="pizza_cutter",
                            onto="dining_counter",
                            onto_furniture=True,
                        ),
                        beside(
                            thing="pizza",
                            near="dining_counter",
                            onto=Support.ANY_COUNTER,
                            far=(0.3, 5.0),
                        ),
                    ),
                ),
            ),
        ),
        WideRecipe(
            task="MeatTransfer",
            steps=(
                Put(thing="container", onto="counter", onto_furniture=True),
                Put(thing="meat", onto="container"),
            ),
            surface="counter",
            free_doors=(door_of("cab", "door"),),
            also_right=(
                (
                    beside(
                        thing="container", near="meat", onto="counter", far=(0.02, 0.15)
                    ),
                    Put(thing="meat", onto="container"),
                ),
                (
                    beside(
                        thing="container", near="meat", onto="counter", far=(0.4, 1.5)
                    ),
                    Put(thing="meat", onto="container"),
                ),
            ),
        ),
        WideRecipe(
            task="PlaceBreakfastItemsAway",
            steps=(
                into(thing="breakfast_item1", furniture="cabinet"),
                into(thing="breakfast_item2", furniture="cabinet"),
            ),
            others=("distr_dining1",),
            surface="dining_counter",
            free_doors=(door_of("cabinet", "door"),),
            also_right=(
                (
                    into(thing="breakfast_item1", furniture="cabinet", region="level0"),
                    into(thing="breakfast_item2", furniture="cabinet", region="level0"),
                ),
            ),
        ),
    ]


if __name__ == "__main__":
    for drawn in drawn_recipes():
        scored, asked = drawn.halves()
        rights = [
            sum(way.kind is Kind.DONE for way in half) for half in (scored, asked)
        ]
        print(drawn.task, len(drawn.variations()), len(scored), len(asked), rights)
