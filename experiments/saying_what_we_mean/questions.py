"""
A few questions to the person, each about one practice kitchen: would this one be right?

The hidden check answers in the person's place.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

from language_model import LanguageModel
from situation import EndState, TaskStates


@dataclass(kw_only=True)
class Dialogue:
    """
    Lets a language model pick practice kitchens and hear whether the person would be
    content.
    """

    model: LanguageModel
    """
    Who asks.
    """

    task: TaskStates
    """
    The task that counts; only its start is shown.
    """

    practice: TaskStates
    """
    The same order in another kitchen, whose end states can be asked about.
    """

    questions: int = 3
    """
    How many questions the person puts up with.
    """

    shown: int = 12
    """
    How many practice kitchens there are at most to pick from.
    """

    def pool(self) -> list[EndState]:
        """
        :return: The practice kitchens to pick from, in an order that says nothing.
        """
        dice = random.Random(f"practice {self.task.task}")
        states = self.practice.end_states
        return dice.sample(states, min(self.shown, len(states)))

    def hold(self, *, order: str) -> str:
        """
        :param order: The order as the model knows it.
        :return: What was asked and answered, as text for the one who has to decide later.
        """
        return self.tell(picked=self.ask_person(order=order))

    def ask_person(self, *, order: str) -> dict[int, bool]:
        """
        :param order: The order as the model knows it.
        :return: By the number of a kitchen in the pool, whether the person would be
            content.
        """
        pool = self.pool()
        listed = "\n\n".join(
            f"PRACTICE KITCHEN {number}\n{state.situation.describe()}"
            for number, state in enumerate(pool, start=1)
        )
        question = (
            f"THE ORDER\n{order}\n\nTHE PRACTICE HOUSE AT THE START\n"
            f"{self.practice.start.describe()}\n\n{listed}\n"
        )
        folder = Path(__file__).with_name("prompts")
        instructions = "\n".join(
            (folder / name).read_text() for name in ("shared.md", "ask.md")
        )
        picked: dict[int, bool] = {}
        for turn in range(1, self.questions + 1):
            answers = "\n".join(
                f"Kitchen {number}: {self._word_(right)}"
                for number, right in picked.items()
            )
            answer = self.model.ask(
                label=f"{self.task.task} question {turn}",
                instructions=instructions,
                question=f"{question}\nANSWERS SO FAR\n{answers or 'none'}\n",
            )
            found = re.findall(r"ASK: (\d+)", answer.text)
            if found and 1 <= int(found[-1]) <= len(pool):
                picked[int(found[-1])] = pool[int(found[-1]) - 1].accepted
        return picked

    def tell(self, *, picked: dict[int, bool]) -> str:
        """
        :param picked: What :meth:`ask_person` returned.
        :return: It as text for the one who has to decide later.
        """
        pool = self.pool()
        told = "\n\n".join(
            f"PRACTICE KITCHEN {number}: the person said {self._word_(right)}\n"
            f"{pool[number - 1].situation.describe()}"
            for number, right in picked.items()
        )
        return (
            "THE PERSON'S ANSWERS\nBefore, you asked the person about the same order in another "
            f"house.\n\nTHAT HOUSE AT THE START\n{self.practice.start.describe()}\n\n{told}\n"
        )

    @staticmethod
    def _word_(right: bool) -> str:
        """
        :param right: What the hidden check says.
        :return: The person's answer.
        """
        return "yes, that is right" if right else "no, that is not what I want"
