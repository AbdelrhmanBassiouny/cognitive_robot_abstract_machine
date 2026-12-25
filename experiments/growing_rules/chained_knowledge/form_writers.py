"""
Writes entries as plain Python or as EQL rules without a language model, so that the
checker can be tested with entries that are surely written rightly.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

from entries import Limit
from exceptions import NotReadableError
from failures import Plan
from named_conditions import Topic
from possible_failures import read_vocabulary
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
from written_entries import RuleKey

# %% what an entry concludes


@dataclass(kw_only=True, frozen=True)
class Conclusion:
    """
    One thing an entry concludes, before it is written in a form.
    """

    conditions: Conditions
    """
    When it does.
    """

    subject: str
    """
    What it is about.
    """

    value: bool | str
    """
    What it concludes about it.
    """

    @classmethod
    def from_strength(cls, *, strength: Strength) -> Conclusion:
        """
        :param strength: What some objects bear.
        :return: The same as a conclusion.
        """
        return cls(
            conditions=Conditions(kind=strength.kind, colours=(strength.colour,)),
            subject=Topic.BEARS_HARDER,
            value=strength.bears,
        )

    @classmethod
    def from_statement(cls, *, said: Statement) -> list[Conclusion]:
        """
        :param said: What an entry says.
        :return: Everything it concludes.
        """
        strengths = [cls.from_strength(strength=one) for one in said.strengths]
        match said:
            case StrengthStatement():
                return strengths
            case LinkStatement(exceptions=exceptions):
                return [cls.from_strength(strength=one) for one in exceptions]
            case ExceptionStatement(conditions=conditions, word=word):
                return [cls(conditions=conditions, subject=word, value=False)]
            case RuleStatement(conditions=conditions, conclusion=Plan() as plan):
                own = cls(conditions=conditions, subject=Topic.PLAN, value=plan.name)
                return [own, *strengths]
            case RuleStatement(conditions=conditions, conclusion=CodeWord() as word):
                return [cls(conditions=conditions, subject=word, value=True)]
        raise NotReadableError(text=str(said))


# %% writing


@dataclass(kw_only=True)
class FormWriter(ABC):
    """
    Writes entries in one form.
    """

    @abstractmethod
    def write(self, *, statements: dict[int, Statement]) -> str:
        """
        :param statements: What each entry says, by its number.
        :return: All of them in this form.
        """

    @abstractmethod
    def write_named(self, *, name: str, value: bool) -> str:
        """
        :param name: A name or :attr:`Topic.BEARS_HARDER`.
        :param value: What has to be concluded.
        :return: The condition that it is.
        """

    @abstractmethod
    def write_limit(self, *, limit: Limit) -> str:
        """
        :param limit: A limit.
        :return: The condition that a failure keeps to it.
        """

    @abstractmethod
    def write_member(self, *, name: str, members: list[str]) -> str:
        """
        :param name: An attribute that names one of a few things.
        :param members: Those it may name, as they are written.
        :return: The condition that it names one of them.
        """

    def write_conditions(self, *, conditions: Conditions) -> list[str]:
        """
        :param conditions: Some conditions.
        :return: Each of them.
        """
        members = {
            "kind": [conditions.kind] if conditions.kind else [],
            "ending": [conditions.ending] if conditions.ending else [],
            "colour": list(conditions.colours),
        }
        parts = [
            self.write_member(name=name, members=[str(one) for one in some])
            for name, some in members.items()
            if some
        ]
        parts += [self.write_limit(limit=limit) for limit in conditions.limits]
        parts += [self.write_named(name=word, value=True) for word in conditions.words]
        if conditions.bears is not None:
            parts.append(
                self.write_named(name=Topic.BEARS_HARDER, value=conditions.bears)
            )
        return parts


@dataclass(kw_only=True)
class RulesWriter(FormWriter):
    """
    Writes EQL rules.
    """

    def write(self, *, statements: dict[int, Statement]) -> str:
        lines = [
            f"{json.dumps(str(number))}: {json.dumps(self.describe(said=said))}"
            for number, said in statements.items()
        ]
        return "{\n" + ",\n".join(lines) + "\n}"

    def describe(self, *, said: Statement) -> dict[str, object]:
        """
        :param said: What an entry says.
        :return: The entry as plain values.
        """
        found: dict[str, object] = {RuleKey.STATION: said.station}
        if isinstance(said, LinkStatement):
            found[RuleKey.BUILT_LIKE] = said.model
        found[RuleKey.RULES] = [
            {
                RuleKey.WHEN: self.join(
                    parts=self.write_conditions(conditions=one.conditions)
                ),
                RuleKey.CONCLUDE: one.subject,
                RuleKey.VALUE: one.value,
            }
            for one in Conclusion.from_statement(said=said)
        ]
        return found

    @staticmethod
    def join(*, parts: list[str]) -> str:
        """
        :param parts: Some conditions.
        :return: All of them in one.
        """
        return parts[0] if len(parts) == 1 else f"and_({', '.join(parts)})"

    def write_named(self, *, name: str, value: bool) -> str:
        return f"case_variable.{name} == {value}"

    def write_limit(self, *, limit: Limit) -> str:
        side = ">" if limit.is_above else "<"
        return f"case_variable.{limit.attribute_name} {side} {limit.bound:g}"

    def write_member(self, *, name: str, members: list[str]) -> str:
        parts = [f"case_variable.{name} == {member}" for member in members]
        return parts[0] if len(parts) == 1 else f"or_({', '.join(parts)})"


@dataclass(kw_only=True)
class PythonWriter(FormWriter):
    """
    Writes plain Python.
    """

    def write(self, *, statements: dict[int, Statement]) -> str:
        return "\n\n".join(
            self.write_function(number=number, said=said)
            for number, said in statements.items()
        )

    def write_function(self, *, number: int, said: Statement) -> str:
        """
        :param number: The number of an entry.
        :param said: What it says.
        :return: A function that yields it.
        """
        place = "@everywhere"
        if isinstance(said, LinkStatement):
            place = f"@at_station({said.station}, built_like={said.model})"
        elif said.station is not None:
            place = f"@at_station({said.station})"
        lines = [place, f"def entry_{number}(failure):"]
        for one in Conclusion.from_statement(said=said):
            tests = " and ".join(self.write_conditions(conditions=one.conditions))
            lines += [
                f"    if {tests}:",
                f"        yield {str(one.subject)!r}, {one.value!r}",
            ]
        if len(lines) == 2:
            lines += ["    return", "    yield"]
        return "\n".join(lines)

    def write_named(self, *, name: str, value: bool) -> str:
        return f"{name}(failure)" if value else f"{name}(failure) is False"

    def write_limit(self, *, limit: Limit) -> str:
        name = f"failure.{limit.attribute_name}"
        side = ">" if limit.is_above else "<"
        test = f"{name} {side} {limit.bound:g}"
        attribute = read_vocabulary().find_attribute(
            attribute_name=limit.attribute_name
        )
        return f"{name} is not None and {test}" if attribute.may_be_missing else test

    def write_member(self, *, name: str, members: list[str]) -> str:
        if len(members) == 1:
            return f"failure.{name} == {members[0]}"
        return f"failure.{name} in ({', '.join(members)})"
