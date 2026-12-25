"""
Entries that were written as plain Python or as EQL rules, taken apart by a program.
"""

from __future__ import annotations

import ast
import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from enum import StrEnum
from functools import cached_property

from typing_extensions import Any, Self

from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Failure, Plan
from forms import PythonSource
from named_conditions import NamedConditionReader, Topic
from krrood.patterns.called_positionally import called_positionally
from possible_failures import AllOf, Condition
from reading import NameReplacer
from statements import CodeWord

# %% one entry


@dataclass(kw_only=True, frozen=True)
class Saying:
    """
    One thing an entry concludes.
    """

    condition: Condition
    """
    When it does.
    """

    subject: str
    """
    A name or a member of :class:`Topic`.
    """

    value: bool | Plan
    """
    What it concludes about it.
    """

    @classmethod
    def from_words(cls, *, condition: Condition, subject: Any, value: Any) -> Self:
        """
        :param condition: When it is concluded.
        :param subject: What was written as the subject.
        :param value: What was written as the value.
        :return: The conclusion.
        :raises NotReadableError: When there is no such subject or value.
        """
        if subject == Topic.PLAN and value in Plan.__members__:
            return cls(condition=condition, subject=Topic.PLAN, value=Plan[value])
        if subject in {*CodeWord, Topic.BEARS_HARDER} and isinstance(value, bool):
            return cls(condition=condition, subject=subject, value=value)
        raise NotReadableError(text=f"{subject}, {value}")


@dataclass(kw_only=True, frozen=True)
class WrittenEntry:
    """
    What a program understands of one entry.
    """

    number: int
    """
    Its number.
    """

    station: int | None
    """
    Where it holds, ``None`` for every station.
    """

    model: int | None = None
    """
    The station that this one is built like, ``None`` when the entry is no link.
    """

    sayings: tuple[Saying, ...] = ()
    """
    What it concludes; what a link concludes is an exception.
    """


# %% both forms


@dataclass(kw_only=True)
class WrittenForm(ABC):
    """
    Entries in a form that a program can run and take apart.
    """

    @abstractmethod
    def find_numbers(self) -> list[int]:
        """
        :return: The numbers of the entries that are there.
        """

    @abstractmethod
    def read_entry(self, *, number: int) -> WrittenEntry:
        """
        :param number: The number of an entry.
        :return: What it says.
        :raises NotReadableError: When a program cannot tell.
        """

    def read_all(self) -> dict[int, WrittenEntry]:
        """
        :return: Every entry by its number.
        :raises NotReadableError: When a program cannot read one of them.
        """
        return {
            number: self.read_entry(number=number) for number in self.find_numbers()
        }


# %% EQL rules


class RuleKey(StrEnum):
    """
    The keys of an entry that is written as rules.
    """

    STATION = "station"
    """
    Where it holds.
    """

    BUILT_LIKE = "built_like"
    """
    The model of a link.
    """

    RULES = "rules"
    """
    What it concludes.
    """

    WHEN = "when"
    """
    The condition of a rule.
    """

    CONCLUDE = "conclude"
    """
    What the rule is about.
    """

    VALUE = "value"
    """
    What it concludes about it.
    """


@dataclass(kw_only=True)
class RulesForm(WrittenForm):
    """
    Entries as rules whose conditions are written in the condition language of EQL.
    """

    by_number: dict[int, dict[str, Any]]
    """
    For each entry what was written.
    """

    @classmethod
    def from_text(cls, *, text: str) -> Self:
        """
        :param text: A JSON object with the number of each entry as a key.
        :return: The entries.
        """
        return cls(
            by_number={int(key): value for key, value in json.loads(text).items()}
        )

    def find_numbers(self) -> list[int]:
        return list(self.by_number)

    def read_entry(self, *, number: int) -> WrittenEntry:
        data = self.by_number[number]
        keys = {RuleKey.STATION, RuleKey.BUILT_LIKE, RuleKey.RULES}
        if RuleKey.STATION not in data or data.keys() - keys:
            raise NotReadableError(text=f"where entry {number} holds: {list(data)}")
        reader = NamedConditionReader(
            failure_name="case_variable", missing_differs=False
        )
        return WrittenEntry(
            number=number,
            station=data.get(RuleKey.STATION),
            model=data.get(RuleKey.BUILT_LIKE),
            sayings=tuple(
                Saying.from_words(
                    condition=reader.read(
                        node=ast.parse(rule[RuleKey.WHEN], mode="eval").body
                    ),
                    subject=rule[RuleKey.CONCLUDE],
                    value=rule[RuleKey.VALUE],
                )
                for rule in data.get(RuleKey.RULES, [])
            ),
        )


# %% plain Python


class Placement(StrEnum):
    """
    The functions that say where an entry holds.
    """

    AT_STATION = "at_station"
    """
    At one station and at those built like it; ``built_like`` makes it a link.
    """

    EVERYWHERE = "everywhere"
    """
    At every station.
    """


@dataclass(kw_only=True, frozen=True)
class PlacedFunction:
    """
    An entry that can be run.
    """

    function: Callable[[Failure], Iterator[tuple[str, Any]]]
    """
    Yields what the entry concludes of a failure.
    """

    station: int | None = None
    """
    Where it holds, ``None`` for every station.
    """

    model: int | None = None
    """
    The station that this one is built like.
    """


@dataclass(kw_only=True)
class ChainedPythonSource(PythonSource):
    """
    Python in which each entry is a function and calls the names as functions.
    """

    helpers: dict[str, Callable]
    """
    The functions for the names and for the strength of an object.
    """

    @property
    def allowed_calls(self) -> dict[str, Callable]:
        """
        The usual functions, the helpers and the placements.
        """
        return {
            **super().allowed_calls,
            **self.helpers,
            Placement.AT_STATION.value: self.place,
            Placement.EVERYWHERE.value: self.place_everywhere,
        }

    @staticmethod
    @called_positionally
    def place(station: int, built_like: int | None = None) -> Callable:
        """
        :param station: A station.
        :param built_like: The station it is built like.
        :return: What marks a function as an entry about the station.
        """
        return lambda function: PlacedFunction(
            function=function, station=station, model=built_like
        )

    @staticmethod
    @called_positionally
    def place_everywhere(function: Callable) -> PlacedFunction:
        """
        :param function: An entry about every station.
        :return: The entry.
        """
        return PlacedFunction(function=function)


@dataclass(kw_only=True, frozen=True)
class Position:
    """
    What is true at one place of a function.
    """

    conditions: tuple[Condition, ...] = ()
    """
    What is true of a failure that comes here.
    """

    values: dict[str, ast.expr] = field(default_factory=dict)
    """
    What is stored under each name.
    """


@dataclass(kw_only=True)
class PythonForm(WrittenForm):
    """
    Entries as Python functions that yield what they conclude.
    """

    source: ChainedPythonSource
    """
    What was written.
    """

    @classmethod
    def from_text(cls, *, text: str, helpers: dict[str, Callable]) -> Self:
        """
        :param text: Some Python.
        :param helpers: The functions it may call for the names.
        :return: The entries.
        """
        return cls(source=ChainedPythonSource(text=text, helpers=helpers))

    def find_numbers(self) -> list[int]:
        return [
            int(name.removeprefix("entry_"))
            for name in self.source.functions
            if name.removeprefix("entry_").isdigit()
        ]

    def read_entry(self, *, number: int) -> WrittenEntry:
        name = f"entry_{number}"
        if name not in self.source.functions:
            raise UnusableKnowledgeError(fault=f"there is no function {name}")
        function = self.source.functions[name]
        station, model = self.read_placement(function=function)
        [failure] = [parameter.arg for parameter in function.args.args]
        reader = NamedConditionReader(failure_name=failure)
        return WrittenEntry(
            number=number,
            station=station,
            model=model,
            sayings=tuple(
                self.read_statements(
                    statements=function.body, position=Position(), reader=reader
                )
            ),
        )

    @staticmethod
    def read_placement(*, function: ast.FunctionDef) -> tuple[int | None, int | None]:
        """
        :param function: An entry.
        :return: Its station and the station that this one is built like.
        :raises NotReadableError: When it is not placed anywhere.
        """
        match function.decorator_list:
            case [ast.Name(id=Placement.EVERYWHERE)]:
                return None, None
            case [
                ast.Call(
                    func=ast.Name(id=Placement.AT_STATION),
                    args=[ast.Constant(value=int() as station)],
                    keywords=keywords,
                )
            ]:
                model = next((one.value.value for one in keywords), None)
                return station, model
        raise NotReadableError(text=f"where {function.name} holds")

    def read_statements(
        self,
        *,
        statements: list[ast.stmt],
        position: Position,
        reader: NamedConditionReader,
    ) -> Iterator[Saying]:
        """
        :param statements: Some statements, one after the other.
        :param position: What is true before them.
        :param reader: Reads the conditions.
        :return: What they conclude.
        :raises NotReadableError: When a program cannot tell.
        """
        for place, statement in enumerate(statements):
            replacer = NameReplacer(values=position.values)
            match statement:
                case ast.Pass() | ast.Expr(value=ast.Constant()):
                    continue
                case ast.Assign(targets=[ast.Name(id=name)], value=value):
                    values = position.values | {name: replacer.replace(node=value)}
                    position = replace(position, values=values)
                case ast.Expr(
                    value=ast.Yield(value=ast.Tuple(elts=[subject, concluded]))
                ):
                    yield Saying.from_words(
                        condition=AllOf(parts=position.conditions),
                        subject=reader.read_value(node=subject),
                        value=reader.read_value(node=replacer.replace(node=concluded)),
                    )
                case ast.If(test=test, body=body, orelse=orelse):
                    condition = reader.read(node=replacer.replace(node=test))
                    ends = isinstance(body[-1], ast.Return)
                    yield from self.read_statements(
                        statements=body,
                        position=self.go_on(position=position, condition=condition),
                        reader=reader,
                    )
                    if not (orelse or ends):
                        continue
                    others = self.go_on(position=position, condition=condition.negated)
                    if ends:
                        yield from self.read_statements(
                            statements=[*orelse, *statements[place + 1 :]],
                            position=others,
                            reader=reader,
                        )
                        return
                    yield from self.read_statements(
                        statements=orelse, position=others, reader=reader
                    )
                case ast.Return(value=None):
                    return
                case _:
                    raise NotReadableError(text=ast.unparse(statement))

    @staticmethod
    def go_on(*, position: Position, condition: Condition) -> Position:
        """
        :param position: What is true so far.
        :param condition: What is true from now on as well.
        :return: Both.
        """
        return replace(position, conditions=(*position.conditions, condition))
