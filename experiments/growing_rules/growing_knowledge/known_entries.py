"""
The entries of knowledge that grows, in a strict form or in everyday sentences.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path

from typing_extensions import Any, Self

from entries import Limit, Situation
from failures import Plan

# %% everyday sentences


@dataclass(kw_only=True)
class EverydaySpeech:
    """
    Says a situation and a plan in everyday words, every number and colour included.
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
        return json.loads((Path(__file__).parent / "wordings.json").read_text())

    def say_entry(self, *, situation: Situation, plan: Plan) -> str:
        """
        :param situation: When the entry applies.
        :param plan: What it says to do then.
        :return: One sentence that says both.
        """
        kind = "with" if situation.limits else "without"
        return self.fill(
            frame=self.draws.choice(self.wordings[f"frames_{kind}_limits"]),
            situation=situation,
            plan=self.say_plan(plan=plan),
        )

    def say_situation(self, *, situation: Situation) -> str:
        """
        :param situation: A situation with at least one limit.
        :return: One sentence that says it.
        """
        frame = self.draws.choice(self.wordings["descriptions"])
        return self.fill(frame=frame, situation=situation, plan="")

    def fill(self, *, frame: str, situation: Situation, plan: str) -> str:
        """
        :param frame: A sentence with gaps.
        :param situation: The situation.
        :param plan: The plan in words.
        :return: The sentence.
        """
        colours = " or ".join(colour.value for colour in situation.colours)
        words = self.draws.choice(self.wordings["objects"][situation.kind.name])
        thing = words.format(
            colours=f"{colours} " if colours else "",
        )
        if not colours:
            thing = thing.replace(" with a handle", "").replace(
                " that has a handle", ""
            )
        thing = thing.replace("a orange", "an orange")
        parts = {
            "object": thing,
            "ending": self.draws.choice(
                self.wordings["endings"][situation.ending.name]
            ),
            "limits": self.say_limits(limits=situation.limits),
            "plan": plan,
        }
        upper = {
            name.capitalize(): f"{text[:1].upper()}{text[1:]}"
            for name, text in parts.items()
        }
        return frame.format(**parts, **upper)

    def say_limits(self, *, limits: tuple[Limit, ...]) -> str:
        """
        :param limits: Some limits.
        :return: All of them in words; two on one measurement become a range where one is
            possible.
        """
        said = []
        for name in dict.fromkeys(limit.attribute_name for limit in limits):
            own = [limit for limit in limits if limit.attribute_name == name]
            lower = [limit.bound for limit in own if limit.is_above]
            upper = [limit.bound for limit in own if not limit.is_above]
            if lower and upper and lower[0] < upper[0]:
                sides = [f"between {lower[0]:g} and {upper[0]:g}"]
            else:
                sides = [
                    f"{self.draws.choice(self.wordings[side])} {bound:g}"
                    for side, bounds in (("above", lower), ("below", upper))
                    for bound in bounds
                ]
            said += [
                self.draws.choice(self.wordings["limits"][name]).format(side=side)
                for side in sides
            ]
        return " and ".join(said)

    def say_plan(self, *, plan: Plan) -> str:
        """
        :param plan: A plan.
        :return: What to do, in words.
        """
        changes = self.wordings["changes"]
        return " and ".join(
            self.draws.choice(changes[name]) for name in plan.name.split("_AND_")
        )


# %% one entry


class Style(StrEnum):
    """
    How an entry is written.
    """

    STRICT = "strict"
    """
    With the names of the measurements and of the plan.
    """

    EVERYDAY = "everyday"
    """
    As a sentence of everyday language.
    """


@dataclass(kw_only=True, frozen=True)
class KnownEntry:
    """
    A situation with a plan for it, written down in one style.
    """

    number: int
    """
    Its number, which stays the same however large the knowledge is.
    """

    situation: Situation
    """
    When it applies.
    """

    plan: Plan
    """
    What it says to do then.
    """

    style: Style
    """
    How it is written.
    """

    sentence: str
    """
    What everybody reads, without the name.
    """

    @property
    def name(self) -> str:
        """
        How everybody calls it.
        """
        return f"entry_{self.number}"

    @property
    def text(self) -> str:
        """
        The entry as everybody gets it.
        """
        return f"{self.name}: {self.sentence}"

    @classmethod
    def write(
        cls,
        *,
        number: int,
        situation: Situation,
        plan: Plan,
        style: Style,
        speech: EverydaySpeech,
    ) -> Self:
        """
        :param number: Its number.
        :param situation: When it applies.
        :param plan: What it says to do then.
        :param style: How it is to be written.
        :param speech: Finds everyday words.
        :return: The entry.
        """
        return cls(
            number=number,
            situation=situation,
            plan=plan,
            style=style,
            sentence=(
                f"{situation.text}: {plan.name}"
                if style is Style.STRICT
                else speech.say_entry(situation=situation, plan=plan)
            ),
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The entry as plain values.
        """
        return {
            "number": self.number,
            "kind": self.situation.kind.name,
            "ending": self.situation.ending.name,
            "colours": [colour.name for colour in self.situation.colours],
            "limits": [vars(limit) for limit in self.situation.limits],
            "plan": self.plan.name,
            "style": self.style.value,
            "sentence": self.sentence,
        }
