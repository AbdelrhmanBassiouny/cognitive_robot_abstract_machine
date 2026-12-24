"""
The fourth kind of hidden wish: something the order leaves open is settled, such as
which shelf, how close, or whether a door stays open.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import product

from situation import Situation
from ways import House

# %% one wish


class ChoiceSort(StrEnum):
    """
    What can be settled, in the words of the person.
    """

    SHUT = "every door and drawer of the {thing} is shut at the end"
    OPEN = "a door or drawer of the {thing} stands open at the end"
    CLOSE = "the {thing} stands at most {limit:.0f} cm from the {other}"
    AWAY = "the {thing} stands at least {limit:.0f} cm from the {other}"
    TOGETHER = "the {thing} touches the {other}"
    SEPARATE = "the {thing} does not touch the {other}"
    PART = "the {thing} is in this part: {other}"
    UPRIGHT = "the {thing} is not tipped over"
    STAYS = "the {thing} stays within 10 cm of where it was"


@dataclass(kw_only=True, frozen=True)
class FreeChoice:
    """
    One wish that settles something the order leaves open.
    """

    sort: ChoiceSort
    """
    What is settled.
    """

    thing: str
    """
    The benchmark's name of the thing or place it is about.
    """

    other: str = ""
    """
    The benchmark's name of the other thing or place, or the words for a part of a
    place.
    """

    limit: float = 0.0
    """
    The distance, in metres.
    """

    def is_met(self, *, situation: Situation, names: dict[str, str]) -> bool:
        """
        :param situation: The kitchen at the end.
        :param names: The everyday names in that house, by the benchmark's names.
        :return: Whether the wish is met there.
        """
        name, other = names[self.thing], names.get(self.other, self.other)
        if self.sort in (ChoiceSort.SHUT, ChoiceSort.OPEN):
            is_shut = all(
                opening < 0.05 for opening in situation.place(name).openings.values()
            )
            return is_shut is (self.sort is ChoiceSort.SHUT)
        thing = situation.thing(name)
        match self.sort:
            case ChoiceSort.CLOSE:
                return thing.gap_to[other] <= self.limit
            case ChoiceSort.AWAY:
                return thing.gap_to[other] >= self.limit
            case ChoiceSort.TOGETHER:
                return other in thing.touching
            case ChoiceSort.SEPARATE:
                return other not in thing.touching
            case ChoiceSort.PART:
                return other in thing.inside
            case ChoiceSort.STAYS:
                return thing.moved < 0.1
        return thing.tilt < 30

    def describe(self, *, names: dict[str, str]) -> str:
        """
        :param names: The everyday names in a house, by the benchmark's names.
        :return: The wish in words.
        """
        return self.sort.format(
            thing=names[self.thing],
            other=names.get(self.other, self.other),
            limit=self.limit * 100,
        )


# %% every wish


def every_free_choice(
    *, houses: list[House], moved: list[str], targets: list[str]
) -> list[FreeChoice]:
    """
    :param houses: The two houses of a task.
    :param moved: The benchmark's names of the things the order asks to move.
    :param targets: Those of the things they are put on or next to.
    :return: Every wish that makes sense in both houses and is about things the order is about
        or furniture, whether or not it changes a verdict.
    """
    known = set.intersection(*(set(house.names) for house in houses))
    names = houses[0].names
    things = {thing.name for thing in houses[0].start.things}
    with_doors = set.intersection(
        *(
            {
                name
                for name in known
                if house.names[name]
                in {place.name for place in house.start.places if place.openings}
            }
            for house in houses
        )
    )
    choices = [
        FreeChoice(sort=sort, thing=place)
        for sort, place in product(
            (ChoiceSort.SHUT, ChoiceSort.OPEN), sorted(with_doors)
        )
    ]
    own = [name for name in (*moved, *targets) if name in known]
    movable = sorted(name for name in known if names[name] in things)
    measured = [
        name
        for name in sorted(known)
        if (name in own or name not in movable)
        and all(
            house.names[name] in thing.gap_to
            for house in houses
            for thing in house.start.things
            if thing.name != house.names[name]
        )
    ]
    for thing, other, sort, limit in product(
        own, measured, (ChoiceSort.CLOSE, ChoiceSort.AWAY), (0.1, 0.3, 0.6)
    ):
        if thing != other:
            choices.append(FreeChoice(sort=sort, thing=thing, other=other, limit=limit))
    for thing, other, sort in product(
        own, own, (ChoiceSort.TOGETHER, ChoiceSort.SEPARATE)
    ):
        if thing != other:
            choices.append(FreeChoice(sort=sort, thing=thing, other=other))
    parts = set.intersection(
        *(
            {
                part
                for state in house.end_states
                for thing in state.situation.things
                for part in thing.inside
            }
            for house in houses
        )
    )
    choices += [
        FreeChoice(sort=ChoiceSort.PART, thing=thing, other=part)
        for thing, part in product(own, sorted(parts))
    ]
    choices += [FreeChoice(sort=ChoiceSort.UPRIGHT, thing=thing) for thing in own]
    choices += [
        FreeChoice(sort=ChoiceSort.STAYS, thing=thing)
        for thing in targets
        if thing in known
    ]
    return choices
