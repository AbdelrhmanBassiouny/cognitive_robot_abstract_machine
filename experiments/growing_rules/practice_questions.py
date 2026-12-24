"""
The questions the question step is tried on.

A simple program without a language model grows rules on cases in random order. Every
place where the rules were wrong is a possible question, and that program's own answer
shows that the question can be answered.
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field, fields
from enum import Enum
from itertools import combinations
from pathlib import Path

from typing_extensions import Self

from krrood.entity_query_language.rdr.dialogue import (
    ConditionReply,
    Dialogue,
    DoesNotKnowReply,
    Reply,
)
from krrood.entity_query_language.rdr.exceptions import NoAnswerProvided
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.program_interface import ProgramInterface
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
from krrood.entity_query_language.rdr.serialization import RippleDownRulesSerializer
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from practice_cases import FailedGrasp, PracticeCase

# %% a rule writer without a language model


@dataclass(kw_only=True, frozen=True)
class Comparison:
    """
    A comparison of one attribute with one value.
    """

    attribute_name: str
    """
    The attribute it reads.
    """

    operator: str
    """
    ``==``, ``>`` or ``<``.
    """

    value: Enum | float
    """
    What the attribute is compared with.
    """

    def holds_for(self, *, case: FailedGrasp) -> bool:
        """
        :param case: A case.
        :return: Whether the comparison holds; it does not for a missing value.
        """
        measured = getattr(case, self.attribute_name)
        if measured is None:
            return False
        match self.operator:
            case "==":
                return measured == self.value
            case ">":
                return measured > self.value
            case _:
                return measured < self.value

    @property
    def text(self) -> str:
        """
        The comparison in the condition language.
        """
        value = (
            f"{type(self.value).__name__}.{self.value.name}"
            if isinstance(self.value, Enum)
            else self.value
        )
        return f"case_variable.{self.attribute_name} {self.operator} {value}"


@dataclass(kw_only=True)
class SimpleRuleWriter(ProgramInterface):
    """
    Answers with the one or two comparisons that fit the recorded cases best.
    """

    withheld_attribute_names: list[str] = field(default_factory=list)
    """
    Nothing, since these cases hold nothing hidden.
    """

    number_of_tries: int = 300
    """
    How many conditions it offers, the best fitting first.
    """

    recorded_cases: RecordedCases
    """
    The cases it judges a condition by.
    """

    drafts: list[str] = field(init=False, default_factory=list)
    """
    The conditions still to offer for the present question.
    """

    def reply_to(self, *, dialogue: Dialogue) -> Reply:
        if not dialogue.exchanges:
            self.drafts = self.write_drafts()
        if not self.drafts:
            return DoesNotKnowReply(reason="no draft is left")
        return ConditionReply(
            condition=self.drafts.pop(0), reason="fits the most cases"
        )

    def write_drafts(self) -> list[str]:
        """
        :return: Conditions that hold for the case in question and not for the corner
            case, the best fitting first.
        """
        case, corner_case = self._context.case_instance, self._context.corner_case
        comparisons = self.find_comparisons(case=case)
        candidates = [(comparison,) for comparison in comparisons]
        candidates += list(combinations(comparisons, 2))
        candidates = [
            candidate
            for candidate in candidates
            if corner_case is None
            or not all(
                comparison.holds_for(case=corner_case) for comparison in candidate
            )
        ]
        candidates.sort(key=self.rate, reverse=True)
        return [
            (
                candidate[0].text
                if len(candidate) == 1
                else f"and_({candidate[0].text}, {candidate[1].text})"
            )
            for candidate in candidates[: self.number_of_tries]
        ]

    def find_comparisons(self, *, case: FailedGrasp) -> list[Comparison]:
        """
        :param case: The case in question.
        :return: The comparisons that hold for it, with limits halfway to the values of
            recorded cases.
        """
        comparisons = [
            Comparison(attribute_name="ending", operator="==", value=case.ending)
        ]
        for attribute in fields(FailedGrasp):
            measured = getattr(case, attribute.name)
            if not isinstance(measured, float):
                continue
            others = {
                getattr(entry.case, attribute.name)
                for entry in self.recorded_cases.entries
            } - {None, measured}
            for other in sorted(others, key=lambda value: abs(value - measured))[::3]:
                comparisons.append(
                    Comparison(
                        attribute_name=attribute.name,
                        operator=">" if measured > other else "<",
                        value=round((measured + other) / 2, 2),
                    )
                )
        return [
            comparison for comparison in comparisons if comparison.holds_for(case=case)
        ]

    def rate(self, comparisons: tuple[Comparison, ...]) -> float:
        """
        :param comparisons: Comparisons that have to hold together.
        :return: How many recorded cases with the wanted conclusion they hold for, less
            those with another one, and a little less for every comparison.
        """
        holding = [
            entry
            for entry in self.recorded_cases.entries
            if all(comparison.holds_for(case=entry.case) for comparison in comparisons)
        ]
        right = sum(
            entry.conclusion == self._context.target_conclusion for entry in holding
        )
        return right - 2 * (len(holding) - right) - 0.5 * len(comparisons)


# %% questions


@dataclass(kw_only=True)
class PracticeQuestion:
    """
    A moment at which the rules are wrong about a new case.
    """

    identifier: str
    """
    The name of the question and of the file with its rules.
    """

    recorded_positions: list[int]
    """
    Where the recorded cases stand among all stored cases, oldest first.
    """

    case_position: int
    """
    Where the case in question stands among all stored cases.
    """

    simple_answer: str
    """
    The accepted condition of :class:`SimpleRuleWriter`.
    """

    @classmethod
    def folder(cls) -> Path:
        """
        :return: The folder that holds the questions and their rules.
        """
        return Path(__file__).parent / "results" / "questions"

    @property
    def rules_path(self) -> Path:
        """
        The file with the rules as they are when the question comes up.
        """
        return self.folder() / f"{self.identifier}.py"

    @classmethod
    def load_all(cls) -> list[Self]:
        """
        :return: The stored questions.
        """
        return [
            cls(**entry)
            for entry in json.loads((cls.folder() / "questions.json").read_text())
        ]

    def load_rules(self, *, cases: list[PracticeCase]) -> EQLSingleClassRDR:
        """
        :param cases: All stored cases.
        :return: The rules, which know the recorded cases.
        """
        rdr = EQLSingleClassRDR.load(path=str(self.rules_path))
        rdr.recorded_cases = RecordedCases()
        for position in self.recorded_positions:
            rdr.recorded_cases.record(
                case=cases[position].case, conclusion=cases[position].repair
            )
        return rdr


# %% making them


@dataclass(kw_only=True)
class QuestionMaker:
    """
    Grows rules on cases in one random order and keeps the questions that come up.
    """

    order: int
    """
    The seed of the order.
    """

    number_of_questions: int = 10
    """
    How many questions to keep, spread evenly over all that come up.
    """

    least_recorded_cases: int = 6
    """
    How many cases are recorded before a question counts.
    """

    def make(self) -> list[PracticeQuestion]:
        """
        :return: The questions, whose rules are stored.
        """
        cases = PracticeCase.load_all()
        positions = [
            position for position, case in enumerate(cases) if case.repair is not None
        ]
        random.Random(self.order).shuffle(positions)
        recorded = RecordedCases()
        rdr = EQLSingleClassRDR(FailedGrasp, "repair", recorded_cases=recorded)
        questions: list[PracticeQuestion] = []
        sources: list[str] = []
        done: list[int] = []
        for position in positions:
            case, repair = cases[position].case, cases[position].repair
            wrong = rdr.query is None or rdr.classify(case) != repair
            source = (
                RippleDownRulesSerializer(rdr=rdr).to_source()
                if rdr.query is not None
                else ""
            )
            writer = SimpleRuleWriter(recorded_cases=recorded)
            try:
                rdr.fit_case(case, repair, Expert(interface=writer))
            except NoAnswerProvided:
                continue
            if wrong and len(done) >= self.least_recorded_cases:
                questions.append(
                    PracticeQuestion(
                        identifier=f"order_{self.order}_after_{len(done)}",
                        recorded_positions=list(done),
                        case_position=position,
                        simple_answer=writer.dialogues[-1]
                        .exchanges[-1]
                        .reply.condition,
                    )
                )
                sources.append(source)
            done.append(position)
        step = len(questions) / self.number_of_questions
        kept = [int(number * step) for number in range(self.number_of_questions)]
        for number in kept:
            questions[number].rules_path.write_text(sources[number])
        print(
            self.order,
            len(questions),
            "questions;",
            len(done),
            "of",
            len(positions),
            "cases kept",
        )
        return [questions[number] for number in kept]


if __name__ == "__main__":
    PracticeQuestion.folder().mkdir(parents=True, exist_ok=True)
    made = [
        question for order in range(3) for question in QuestionMaker(order=order).make()
    ]
    (PracticeQuestion.folder() / "questions.json").write_text(
        json.dumps([asdict(question) for question in made], indent=1)
    )
