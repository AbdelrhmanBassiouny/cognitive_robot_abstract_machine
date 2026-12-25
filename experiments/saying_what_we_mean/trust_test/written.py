"""
The goals a language model wrote in the second check, and the kitchens they are about.
"""

from __future__ import annotations

import ast
import gzip
import json
import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import krrood.ontomatic  # noqa: F401  (EQL does not load without it)
from conditions import Condition
from laws import KitchenLaws
from read_eql import EqlReading
from read_python import read_python_goal
from situation import Situation
from typing_extensions import Callable
from ways import House
from written_goals import Kitchen, Language, holds, known_names

# %% one goal


@dataclass(kw_only=True)
class ExistingGoal:
    """
    One goal as it was written, before anybody thought of the questions asked here.
    """

    language: Language
    """
    The language it is written in.
    """

    task: str
    """
    The name of the task it is for.
    """

    written_by: str
    """
    The way of settling the goal it comes from, such as *asked* or *meanings-asked*.
    """

    name: str
    """
    The name of its function.
    """

    code: str
    """
    The source code it stands in, which may hold helpers and other goals.
    """

    @cached_property
    def function(self) -> Callable[[Kitchen], object]:
        """
        :return: The goal, ready to be asked about a kitchen.
        """
        space = known_names(language=self.language)
        exec(compile(self.code, "goal", "exec"), space)
        return space[self.name]

    def said_of(self, *, situation: Situation) -> object:
        """
        :param situation: A kitchen.
        :return: What the goal returns: a truth value, or an EQL condition.
        """
        return self.function(Kitchen(situation=situation, language=self.language))

    def holds_in(self, *, situation: Situation) -> bool:
        """
        :param situation: A kitchen.
        :return: Whether the goal holds there, found by running it.
        """
        return holds(answer=self.said_of(situation=situation))

    def read(self, *, start: Situation) -> Condition:
        """
        :param start: The kitchen it is about.
        :return: When it holds, in the common form.
        """
        if self.language is Language.PYTHON:
            condition = read_python_goal(code=self.code, name=self.name, start=start)
        else:
            condition = EqlReading(start=start).condition_of(
                expression=self.said_of(situation=start)
            )
        return KitchenLaws(start=start).respell(condition=condition)


# %% all of them


@dataclass(kw_only=True)
class ExistingGoals:
    """
    Every different goal of the second check, and the kitchens of their tasks.
    """

    folder: Path
    """
    The folder of the second check.
    """

    houses: dict[str, House] = field(default_factory=dict)
    """
    By task, the kitchen its goals were written for.
    """

    def house(self, *, task: str) -> House:
        """
        :param task: The name of a task.
        :return: Its kitchen with the ways it was left.
        """
        if task not in self.houses:
            path = self.folder / "houses" / f"{task}_1.json.gz"
            self.houses[task] = House.load(path)
        return self.houses[task]

    @cached_property
    def goals(self) -> list[ExistingGoal]:
        """
        :return: The goals in the order of their runs, each different text once.
        """
        found: dict[tuple[str, ...], ExistingGoal] = {}
        for answers in sorted((self.folder / "runs").glob("*/raw_answers.json.gz")):
            run = re.fullmatch(
                r"(python|eql)-(meanings-asked|asked|told)-(\w+)-\d",
                answers.parent.name,
            )
            if run is None:
                continue
            language = Language.PYTHON if run[1] == "python" else Language.EQL
            for answer in json.loads(gzip.decompress(answers.read_bytes())):
                blocks = re.findall(
                    r"```(?:python)?\n(.*?)```", answer["text"], flags=re.DOTALL
                )
                for name in _goal_names(code=blocks[-1] if blocks else ""):
                    found.setdefault(
                        (language, run[3], name, blocks[-1]),
                        ExistingGoal(
                            language=language,
                            task=run[3],
                            written_by=run[2],
                            name=name,
                            code=blocks[-1],
                        ),
                    )
        return list(found.values())


def _goal_names(*, code: str) -> list[str]:
    """
    :param code: Source code from an answer.
    :return: The names of the goals in it.
    """
    return [
        statement.name
        for statement in ast.parse(code).body
        if isinstance(statement, ast.FunctionDef)
        and re.fullmatch(r"is_done|meaning_\d+", statement.name)
    ]
