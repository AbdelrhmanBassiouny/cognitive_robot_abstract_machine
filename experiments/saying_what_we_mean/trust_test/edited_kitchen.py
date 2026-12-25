"""
Kitchens in which some facts were changed by hand, to put a goal to the test.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from conditions import Fact, Relation
from situation import Situation, Thing

# %% changing facts


@dataclass(kw_only=True)
class EditedKitchen:
    """
    A copy of a kitchen whose facts can be set one by one.
    """

    situation: Situation
    """
    The copy.
    """

    @classmethod
    def copy_of(cls, *, situation: Situation) -> EditedKitchen:
        """
        :param situation: A kitchen, which stays as it is.
        :return: A copy to be edited.
        """
        return cls(situation=copy.deepcopy(situation))

    def set_all(self, *, values: dict[Fact, float | bool]) -> None:
        """
        :param values: What each fact is to be. Leaving a place comes before entering one,
            and the widest door of a place before its single doors.
        """
        for fact in sorted(
            values,
            key=lambda fact: (
                fact.relation is Relation.IS_INSIDE and bool(values[fact]),
                fact,
            ),
        ):
            self.set(fact=fact, value=values[fact])

    def set(self, *, fact: Fact, value: float | bool) -> None:
        """
        :param fact: What to change.
        :param value: What it is from now on.
        """
        if fact.relation is Relation.OPENING:
            self._open_(fact=fact, share=float(value))
            return
        thing = self.situation.thing(fact.subject)
        match fact.relation:
            case Relation.IS_TOUCHING:
                self._touch_(thing=thing, other=fact.other, touches=bool(value))
            case Relation.IS_INSIDE:
                self._put_inside_(thing=thing, place=fact.other, is_in=bool(value))
            case Relation.GAP:
                thing.gap_to[fact.other] = float(value)
                for other in self._things_(name=fact.other):
                    other.gap_to[thing.name] = float(value)
            case Relation.CENTRE_DISTANCE:
                thing.centre_distance_to[fact.other] = float(value)
                for other in self._things_(name=fact.other):
                    other.centre_distance_to[thing.name] = float(value)
            case Relation.HEIGHT:
                thing.height_above_floor = float(value)
            case Relation.TILT:
                thing.tilt = float(value)
            case Relation.MOVED:
                thing.moved = float(value)

    def _things_(self, *, name: str) -> list[Thing]:
        """
        :param name: The name of a thing, a place or a part of the room.
        :return: The thing of that name, none if it is no thing.
        """
        return [thing for thing in self.situation.things if thing.name == name]

    def _open_(self, *, fact: Fact, share: float) -> None:
        """
        :param fact: A door, or the widest open door of a place.
        :param share: How far it is open.
        """
        openings = self.situation.place(fact.subject).openings
        for door in openings:
            if fact.other in ("", door):
                openings[door] = share

    def _touch_(self, *, thing: Thing, other: str, touches: bool) -> None:
        """
        :param thing: A thing.
        :param other: The name of what it touches.
        :param touches: Whether it does.
        """
        sides = [(thing, other)]
        sides += [(found, thing.name) for found in self._things_(name=other)]
        for toucher, touched in sides:
            if touched in toucher.touching:
                toucher.touching.remove(touched)
            if touches:
                toucher.touching.append(touched)

    def _put_inside_(self, *, thing: Thing, place: str, is_in: bool) -> None:
        """
        :param thing: A thing.
        :param place: A place or a part of one.
        :param is_in: Whether the thing is in it. Nothing is in two places at once.
        """
        whole = place.split(", ")[0]

        def is_part(name: str) -> bool:
            return name == place or name.startswith(f"{place}, ")

        if not is_in:
            thing.inside = [name for name in thing.inside if not is_part(name)]
            return
        thing.inside = [name for name in thing.inside if name.split(", ")[0] == whole]
        if not any(is_part(name) for name in thing.inside):
            thing.inside.append(place)
