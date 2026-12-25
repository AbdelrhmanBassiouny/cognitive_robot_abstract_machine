"""
The entries as everybody reads them, in a strict form or in everyday sentences.
"""

from __future__ import annotations

import json
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from typing_extensions import Any

from entries import Limit
from exceptions import NotReadableError
from failures import Colour, Ending, ObjectKind, Plan
from known_entries import Style
from statements import (
    CodeWord,
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Strength,
    StrengthStatement,
)

# %% saying a statement


@dataclass(kw_only=True)
class Words(ABC):
    """
    Says what an entry says.
    """

    def say(self, *, said: Statement) -> str:
        """
        :param said: What an entry says.
        :return: The same in words.
        """
        match said:
            case LinkStatement():
                return self.say_link(said=said)
            case StrengthStatement():
                return self.say_fact(said=said)
            case ExceptionStatement():
                return self.say_exception(said=said)
            case RuleStatement():
                return self.say_rule(said=said)
        raise NotReadableError(text=str(said))

    @abstractmethod
    def say_link(self, *, said: LinkStatement) -> str:
        """
        :param said: Which station is built like which one.
        :return: The same in words.
        """

    @abstractmethod
    def say_fact(self, *, said: StrengthStatement) -> str:
        """
        :param said: What some objects bear.
        :return: The same in words.
        """

    @abstractmethod
    def say_exception(self, *, said: ExceptionStatement) -> str:
        """
        :param said: When a name does not hold.
        :return: The same in words.
        """

    @abstractmethod
    def say_rule(self, *, said: RuleStatement) -> str:
        """
        :param said: What follows from some conditions.
        :return: The same in words.
        """


@dataclass(kw_only=True)
class StrictWords(Words):
    """
    Uses the names of the measurements and of the plans.
    """

    def say_link(self, *, said: LinkStatement) -> str:
        link = f"Station {said.station} is built like station {said.model}"
        if not said.exceptions:
            return f"{link}."
        exceptions = "; ".join(self.name_strength(strength=o) for o in said.exceptions)
        return f"{link}. Exceptions: {exceptions}."

    def say_fact(self, *, said: StrengthStatement) -> str:
        fact = self.name_strength(strength=said.strength)
        return f"{self.name_place(station=said.station)}: {fact}."

    def say_exception(self, *, said: ExceptionStatement) -> str:
        place = self.name_place(station=said.station)
        conditions = self.name_conditions(conditions=said.conditions)
        return f"{place}: exception to {said.word.value}: {conditions}: not {said.word.value}."

    def say_rule(self, *, said: RuleStatement) -> str:
        place = self.name_place(station=said.station)
        conditions = self.name_conditions(conditions=said.conditions)
        conclusion = (
            said.conclusion.name
            if isinstance(said.conclusion, Plan)
            else said.conclusion.value
        )
        added = "".join(
            f" Also: {self.name_strength(strength=one)}." for one in said.strengths
        )
        return f"{place}: {conditions}: {conclusion}.{added}"

    @staticmethod
    def name_place(*, station: int | None) -> str:
        """
        :param station: A station, ``None`` for all.
        :return: Where an entry holds.
        """
        return "At every station" if station is None else f"At station {station}"

    @staticmethod
    def name_strength(*, strength: Strength) -> str:
        """
        :param strength: What some objects bear.
        :return: The same in words.
        """
        thing = "cups" if strength.kind is ObjectKind.CUP else "handles"
        verb = "bear" if strength.bears else "break from"
        harder = "squeeze" if strength.kind is ObjectKind.CUP else "pull"
        return f"{strength.colour.value} {thing} {verb} the harder {harder}"

    @staticmethod
    def name_conditions(*, conditions: Conditions) -> str:
        """
        :param conditions: Some conditions.
        :return: All of them, joined.
        """
        parts = []
        if conditions.kind:
            parts.append(conditions.kind.value)
        if conditions.ending:
            parts.append(conditions.ending.value)
        if conditions.colours:
            names = " or ".join(colour.name for colour in conditions.colours)
            parts.append(f"colour {names}")
        parts += [limit.text for limit in conditions.limits]
        parts += [f"case of {word.value}" for word in conditions.words]
        if conditions.bears is not None:
            verb = "bear" if conditions.bears else "break from"
            parts.append(f"the object is known to {verb} the harder squeeze or pull")
        return " and ".join(parts)


# %% everyday sentences


@dataclass(kw_only=True)
class EverydayWords(Words):
    """
    Uses whole sentences and changing words, every number and colour included.
    """

    draws: random.Random
    """
    Chooses among the ways to say the same.
    """

    @cached_property
    def wordings(self) -> dict[str, Any]:
        """
        Every way to say each thing.
        """
        path = Path(__file__).parent / "chained_wordings.json"
        return json.loads(path.read_text())

    def choose(self, *keys: str) -> str:
        """
        :param keys: Where to look in the wordings, from outside to inside.
        :return: One of the ways to say it.
        """
        found = self.wordings
        for key in keys:
            found = found[key]
        return self.draws.choice(found)

    def say_link(self, *, said: LinkStatement) -> str:
        link = self.choose("links").format(number=said.station, model=said.model)
        if not said.exceptions:
            return f"{link}."
        exceptions = " and ".join(
            self.describe_strength(strength=one) for one in said.exceptions
        )
        frame = self.choose("links_with_exceptions")
        return f"{frame.format(link=link, exceptions=exceptions)}."

    def say_fact(self, *, said: StrengthStatement) -> str:
        return self.choose("facts").format(
            Place=self.describe_place(station=said.station),
            fact=self.describe_strength(strength=said.strength),
        )

    def say_exception(self, *, said: ExceptionStatement) -> str:
        return self.choose("exceptions").format(
            Place=self.describe_place(station=said.station),
            word=said.word.value,
            conditions=self.describe_conditions(conditions=said.conditions),
        )

    def say_rule(self, *, said: RuleStatement) -> str:
        parts = {
            "Place": self.describe_place(station=said.station),
            "conditions": self.describe_conditions(conditions=said.conditions),
        }
        if isinstance(said.conclusion, CodeWord):
            sentence = self.choose("names").format(word=said.conclusion.value, **parts)
        else:
            plan = self.describe_plan(plan=said.conclusion)
            sentence = self.choose("plans").format(plan=plan, **parts)
        return sentence + "".join(
            self.choose("added_facts").format(fact=self.describe_strength(strength=one))
            for one in said.strengths
        )

    # %% parts of sentences

    def describe_place(self, *, station: int | None) -> str:
        """
        :param station: A station, ``None`` for all.
        :return: Where an entry holds.
        """
        if station is None:
            return self.choose("stations", "ALL")
        return self.choose("stations", "ONE").format(number=station)

    def describe_strength(self, *, strength: Strength) -> str:
        """
        :param strength: What some objects bear.
        :return: The same in words.
        """
        kind = strength.kind.name
        things = self.choose("things", kind).format(colour=strength.colour.value)
        return self.choose("bears", kind, str(strength.bears).lower()).format(
            things=things
        )

    def describe_plan(self, *, plan: Plan) -> str:
        """
        :param plan: A plan.
        :return: What to do.
        """
        return " and ".join(
            self.choose("changes", name) for name in plan.name.split("_AND_")
        )

    def describe_object(
        self, *, kind: ObjectKind | None, colours: tuple[Colour, ...]
    ) -> list[str]:
        """
        :param kind: What stands before the robot, ``None`` for anything.
        :param colours: Its colours, none for all.
        :return: What is said about it, nothing when it may be anything.
        """
        names = " or ".join(colour.value for colour in colours)
        if kind is None:
            return [self.choose("colours").format(colours=names)] if colours else []
        frame = self.choose("objects", kind.name)
        if kind is ObjectKind.DRAWER:
            handle = self.choose("handles").format(colours=names) if colours else ""
            return [frame.format(colours=handle)]
        said = frame.format(colours=f"{names} " if colours else "")
        return [said.replace("a orange", "an orange")]

    def describe_conditions(self, *, conditions: Conditions) -> str:
        """
        :param conditions: Some conditions.
        :return: All of them, joined.
        """
        parts = self.describe_object(kind=conditions.kind, colours=conditions.colours)
        if conditions.ending:
            parts.append(self.choose("endings", conditions.ending.name))
        parts += [self.describe_limit(limit=limit) for limit in conditions.limits]
        parts += [
            self.choose("words").format(word=word.value) for word in conditions.words
        ]
        if conditions.bears is not None:
            bears = str(conditions.bears).lower()
            parts.append(self.choose("asked_strength", conditions.kind.name, bears))
        return " and ".join(parts)

    def describe_limit(self, *, limit: Limit) -> str:
        """
        :param limit: A limit.
        :return: The same in words.
        """
        side = self.choose("above" if limit.is_above else "below")
        return self.choose("limits", limit.attribute_name).format(
            side=f"{side} {limit.bound:g}"
        )


# %% one entry


@dataclass(kw_only=True, frozen=True)
class ChainedEntry:
    """
    One entry with its sentence.
    """

    number: int
    """
    Its number.
    """

    style: Style
    """
    How it is written.
    """

    sentence: str
    """
    What everybody reads.
    """

    said: Statement
    """
    What it says; no solution gets to see this.
    """

    @property
    def text(self) -> str:
        """
        The entry as everybody gets it.
        """
        return f"entry_{self.number}: {self.sentence}"


def write_entries(
    *, statements: dict[int, Statement], lot_number: int
) -> list[ChainedEntry]:
    """
    :param statements: What each entry says, by its number.
    :param lot_number: Which lot it is.
    :return: The entries, half of them in everyday sentences.
    """
    draws = random.Random(f"chained knowledge, words of lot {lot_number}")
    everyday = set(draws.sample(sorted(statements), len(statements) // 2))
    words = {Style.STRICT: StrictWords(), Style.EVERYDAY: EverydayWords(draws=draws)}
    return [
        ChainedEntry(
            number=number,
            style=style,
            sentence=words[style].say(said=said),
            said=said,
        )
        for number, said in statements.items()
        for style in [Style.EVERYDAY if number in everyday else Style.STRICT]
    ]
