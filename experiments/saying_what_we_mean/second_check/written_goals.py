"""
Runs goals a language model wrote, in Python or in EQL, away from the program that judges them.

Both languages get the same relations and the same kitchens.

python written_goals.py < request.json
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import krrood.ontomatic  # noqa: F401, E402  (EQL does not load without it)
import relations  # noqa: E402
from checks import allowed_builtins  # noqa: E402
from krrood.entity_query_language import factories  # noqa: E402
from krrood.entity_query_language.verbalization.pipeline import (  # noqa: E402
    verbalize_expression,
)
from krrood.entity_query_language.core.base_expressions import (
    SymbolicExpression,
    UnificationDict,
)  # noqa: E402
from krrood.patterns.called_positionally import called_positionally  # noqa: E402
from situation import Place, Situation, Thing  # noqa: E402

# %% running them from outside


class Language(StrEnum):
    """
    The languages a goal can be written in.
    """

    PYTHON = "Python"
    EQL = "EQL"


@dataclass(kw_only=True)
class Outcome:
    """
    What the goals in one reply say of some kitchens.
    """

    error: str = ""
    """
    Why the code did not run at all, empty if it did.
    """

    verdicts: dict[str, list[bool | None]] = field(default_factory=dict)
    """
    By goal, what it says of each kitchen, None where it failed.
    """

    problems: dict[str, str] = field(default_factory=dict)
    """
    By goal, the first reason it failed somewhere.
    """

    sentences: dict[str, str] = field(default_factory=dict)
    """
    By goal, the sentence EQL reads it back as; empty for Python.
    """


@dataclass(kw_only=True)
class WrittenGoals:
    """
    One goal, or several possible ones, as a language model wrote them.
    """

    language: Language
    """
    The language they are written in.
    """

    code: str
    """
    Their source code.
    """

    @classmethod
    def from_answer(cls, *, text: str, language: Language) -> WrittenGoals:
        """
        :param text: A reply with a Python code block.
        :param language: The language the goals are written in.
        :return: What the last block holds, nothing if there is none.
        """
        blocks = re.findall(r"```(?:python)?\n(.*?)```", text, flags=re.DOTALL)
        return cls(language=language, code=blocks[-1] if blocks else "")

    def decide(self, *, ends: list[Situation], seconds: int = 240) -> Outcome:
        """
        :param ends: The kitchens to decide on.
        :param seconds: How long that may take.
        :return: What each goal says of each kitchen.
        """
        request = {
            "language": self.language,
            "code": self.code,
            "ends": [end.to_json() for end in ends],
        }
        done = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve())],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=seconds,
            env={},
        )
        if done.returncode:
            last = done.stderr.strip().splitlines()[-1:]
            return Outcome(error=" ".join(last) or "the code did not run")
        return Outcome(**json.loads(done.stdout.splitlines()[-1]))


# %% inside the separate process


@dataclass(kw_only=True)
class Kitchen:
    """
    A kitchen as a goal sees it.
    """

    situation: Situation
    """
    What is known about it.
    """

    language: Language
    """
    Who reads it: EQL gets its things as expressions, Python as they are.
    """

    @property
    def things(self) -> list[Thing]:
        """
        :return: Every movable thing.
        """
        return self.situation.things

    def _hand_out_(self, *, found: Thing | Place) -> object:
        """
        :param found: A thing or place.
        :return: It, as this language needs it.
        """
        return factories.literal(found) if self.language is Language.EQL else found

    @called_positionally
    def thing(self, name: str) -> object:
        """
        :param name: The name of a thing.
        :return: That thing.
        """
        return self._hand_out_(found=self.situation.thing(name))

    @called_positionally
    def place(self, name: str) -> object:
        """
        :param name: The name of a place.
        :return: That place.
        """
        return self._hand_out_(found=self.situation.place(name))


def known_names(*, language: Language) -> dict[str, object]:
    """
    :param language: The language of a goal.
    :return: What its code may use besides plain Python.
    """
    shared = (
        "is_touching is_inside gap centre_distance opening height tilt moved radius"
    )
    names = {name: getattr(relations, name) for name in shared.split()}
    names |= {"__builtins__": allowed_builtins(), "math": math}
    if language is Language.EQL:
        words = "and_ or_ not_ implies for_all exists variable"
        names |= {name: getattr(factories, name) for name in words.split()}
        names |= {"Thing": Thing}
    return names


def holds(*, answer: object) -> bool:
    """
    :param answer: What a goal returned: a truth value, or an EQL condition.
    :return: Whether it holds. A combined EQL condition holds if it has any result, even one
        that binds nothing, which its own ``evaluate_condition`` calls false; a single relation
        holds if its result is true.
    """
    if isinstance(answer, SymbolicExpression):
        return any(
            isinstance(result, UnificationDict) or bool(result)
            for result in answer.evaluate()
        )
    return bool(answer)


def main() -> None:
    """
    Reads goals and kitchens, writes what each goal says of each kitchen.
    """
    request = json.loads(sys.stdin.read())
    language = Language(request["language"])
    space = known_names(language=language)
    before = set(space)
    exec(compile(request["code"], "goal", "exec"), space)
    goals = {
        name: value
        for name, value in space.items()
        if name not in before
        and callable(value)
        and re.fullmatch(r"is_done|meaning_\d+", name)
    }
    outcome = Outcome(error="" if goals else "no function with the asked name")
    kitchens = [
        Kitchen(situation=Situation.from_json(end), language=language)
        for end in request["ends"]
    ]
    for name, goal in goals.items():
        said: list[bool | None] = []
        for kitchen in kitchens:
            try:
                said.append(holds(answer=goal(kitchen)))
            except Exception as reason:
                said.append(None)
                outcome.problems.setdefault(
                    name, f"{type(reason).__name__}: {str(reason)[:400]}"
                )
        outcome.verdicts[name] = said
        if language is Language.EQL and None not in said:
            outcome.sentences[name] = read_back(condition=goal(kitchens[0]))
    print(json.dumps(vars(outcome)))


def read_back(*, condition: object) -> str:
    """
    :param condition: What an EQL goal returned.
    :return: It in words.
    """
    try:
        return verbalize_expression(condition)
    except Exception as reason:
        return f"(EQL has no words for this: {type(reason).__name__})"


if __name__ == "__main__":
    main()
