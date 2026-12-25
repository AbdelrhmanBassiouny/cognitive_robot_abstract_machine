"""
Stands in for the language model in the tests and when calls are counted before they are
paid for: it knows the right answers of a lot and gives them in the form that the
prompts ask for.

Nothing is paid.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field

from typing_extensions import Any

from chained_lots import ChainedLot, KnowledgeSize
from entry_languages import PythonLanguage, RulesLanguage
from language_model import LanguageModel
from money import MoneyPurpose, PaidLanguageModel, PaidModelMaker
from notes_desk import EntryCard, LookUp
from replies import ReplyKey
from truth import Fault

# %% the answers


@dataclass(kw_only=True)
class RightAnswers:
    """
    Finds out from a prompt what is asked and answers it without a mistake.
    """

    lot: ChainedLot
    """
    The lot that everything is about.
    """

    spoiled: dict[int, int] = field(default_factory=dict)
    """
    How many times each of these entries is written so that it cannot be used.
    """

    overlooked_depths: set[int] = field(default_factory=set)
    """
    Faults of these depths are not named.
    """

    def reply(self, *, instructions: str, question: str) -> str:
        """
        :param instructions: What stays the same between questions.
        :param question: The question.
        :return: The right answer, or a look-up where one is allowed and none was made.
        """
        if "look-ups in all" in instructions and "Look-ups left" not in question:
            return json.dumps({"look_ups": [{"look_up": LookUp.EVERYWHERE}]})
        numbers = [int(one) for one in re.findall(r"^entry_(\d+):", question, re.M)]
        if "Write down each entry" in instructions:
            return self.write(
                numbers=numbers, instructions=instructions, asked=question
            )
        if f'{{"{ReplyKey.CARDS}"' in instructions:
            return self.sort(numbers=numbers)
        if f'{{"{ReplyKey.ANSWERS}"' in instructions:
            return self.decide(question=question)
        if "stop every plan" in instructions:
            return self.list_what_breaks(instructions=instructions)
        faults = self.lot.drawn.faults
        if "a new entry has come" in instructions:
            faults = [
                one.fault
                for one in self.lot.drawn.newcomers
                if one.fault and one.number == numbers[0]
            ]
        is_grouped = question.startswith("Group 1:")
        return self.name_faults(
            faults=[
                one
                for one in faults
                if one.depth not in self.overlooked_depths
                and one.entries & set(numbers)
                and (one.entries <= set(numbers) or not is_grouped)
            ]
        )

    @staticmethod
    def name_faults(*, faults: list[Fault]) -> str:
        """
        :param faults: Some faults.
        :return: The answer that names them.
        """
        return json.dumps(
            {
                ReplyKey.FAULTS: [
                    {
                        ReplyKey.KIND: one.kind,
                        ReplyKey.ENTRIES: sorted(one.entries),
                        ReplyKey.BECAUSE: "made up",
                    }
                    for one in faults
                ]
            }
        )

    def sort(self, *, numbers: list[int]) -> str:
        """
        :param numbers: The numbers of some entries.
        :return: Their cards.
        """
        cards = [
            EntryCard.from_entry(entry=one)
            for one in self.lot.entries
            if one.number in numbers
        ]
        return json.dumps(
            {
                ReplyKey.CARDS: [
                    {
                        ReplyKey.ENTRY: one.number,
                        ReplyKey.STATION: one.station,
                        ReplyKey.BUILT_LIKE: one.built_like,
                        ReplyKey.NAMES: sorted(one.names),
                    }
                    for one in cards
                ]
            }
        )

    def decide(self, *, question: str) -> str:
        """
        :param question: A question with some failures.
        :return: The right answer for each.
        """
        asked = re.findall(r"^failure (\d+), at station", question, re.M)
        return json.dumps(
            {
                ReplyKey.ANSWERS: [
                    {
                        ReplyKey.FAILURE: int(one),
                        ReplyKey.ANSWER: self.lot.drawn.cases[
                            int(one) - 1
                        ].decision.answer,
                        ReplyKey.BECAUSE: "made up",
                    }
                    for one in asked
                ]
            }
        )

    def list_what_breaks(self, *, instructions: str) -> str:
        """
        :param instructions: The instructions with the stations.
        :return: Everything that breaks there.
        """
        [listed] = re.findall(r"^([\d, ]+)\.$", instructions, re.M)
        truth = self.lot.make_truth(size=KnowledgeSize.LARGE)
        table: dict[str, list[dict[str, Any]]] = {}
        for station in listed.split(", "):
            strengths = truth.views[int(station)].strengths
            table[station] = [
                {
                    ReplyKey.KIND: one.strength.kind.name,
                    ReplyKey.COLOUR: one.strength.colour.name,
                }
                for one in strengths
                if not one.strength.bears
            ]
        return json.dumps({ReplyKey.STATIONS: table})

    def write(self, *, numbers: list[int], instructions: str, asked: str) -> str:
        """
        :param numbers: The numbers of some entries.
        :param instructions: The instructions, which tell the form.
        :param asked: The question with everything that was said since.
        :return: The entries in this form, after a correction only those asked for.
        """
        again = re.findall(
            r"^- entry (\d+):", asked.split("It was not used:")[-1], re.M
        )
        wanted = [int(one) for one in again] or numbers
        statements = {one: self.lot.drawn.statements[one] for one in wanted}
        language = PythonLanguage() if "```python" in instructions else RulesLanguage()
        if isinstance(language, PythonLanguage):
            texts = [
                language.writer.write(statements={number: said})
                for number, said in statements.items()
            ]
        else:
            texts = [
                language.write_line(number=number, said=said)
                for number, said in statements.items()
            ]
        for place, number in enumerate(wanted):
            if self.spoiled.get(number):
                self.spoiled[number] -= 1
                texts[place] = texts[place].replace("station", "place")
        return "\n\n".join(texts)


# %% the language model


@dataclass(kw_only=True)
class MadeUpProgram(LanguageModel):
    """
    Gives made up answers at a made up price instead of calling a program.
    """

    answers: RightAnswers
    """
    What it says.
    """

    dollars_for_call: float = 0.001
    """
    What each call costs, whatever is read.
    """

    dollars_for_token_read: float = 0.0
    """
    What each token that is read costs on top.
    """

    asked: list[tuple[str, str]] = field(default_factory=list)
    """
    The instructions and the question of every call.
    """

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        """
        Like :meth:`LanguageModel.run_program`, but answers from what is known to be
        right.
        """
        self.asked.append((instructions, question))
        reply = self.answers.reply(instructions=instructions, question=question)
        input_tokens = len(instructions + question) // 4
        answer = {
            "result": reply,
            "total_cost_usd": self.dollars_for_call
            + input_tokens * self.dollars_for_token_read,
            "duration_ms": 1000,
            "usage": {
                "input_tokens": input_tokens,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "output_tokens": len(reply) // 4,
            },
        }
        return subprocess.CompletedProcess(
            args=[], returncode=0, stdout=json.dumps(answer), stderr=""
        )


@dataclass(kw_only=True)
class MadeUpModel(PaidLanguageModel, MadeUpProgram):
    """
    The same behind the limits on money.
    """


@dataclass(kw_only=True)
class MadeUpModelMaker(PaidModelMaker):
    """
    Makes language models that give made up answers.
    """

    answers: RightAnswers
    """
    What they say.
    """

    dollars_for_call: float = 0.001
    """
    What each call costs, whatever is read.
    """

    dollars_for_token_read: float = 0.0
    """
    What each token that is read costs on top.
    """

    made: list[MadeUpModel] = field(default_factory=list)
    """
    Every language model that was made.
    """

    def make(
        self, *, purpose: MoneyPurpose, most_output_tokens: int | None = None
    ) -> MadeUpModel:
        """
        Like :meth:`PaidModelMaker.make`, but the language model gives made up answers.
        """
        model = MadeUpModel(
            name=self.name,
            effort=self.effort,
            most_dollars=purpose.most_dollars,
            purpose=purpose,
            ledger=self.ledger,
            prices=self.prices,
            most_output_tokens=most_output_tokens or self.most_output_tokens,
            answers=self.answers,
            dollars_for_call=self.dollars_for_call,
            dollars_for_token_read=self.dollars_for_token_read,
        )
        self.made.append(model)
        return model
