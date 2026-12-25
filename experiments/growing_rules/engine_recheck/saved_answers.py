"""
Compares the engine with plain Python over the saved answers to the rule questions.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from typing_extensions import Any

from comparing import Comparison
from krrood.adapters.json_serializer import from_json
from krrood.entity_query_language.rdr.dialogue import (
    ConditionReply,
    Dialogue,
    DialogueOutcome,
    MatchingCasesLookUp,
    MatchingCasesShown,
)
from krrood.entity_query_language.rdr.rule_tree import (
    insert_alternative,
    insert_refinement,
)
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from plain_rules import CaseReader, PlainRule, PlainRules, SavedRulesFile
from practice_cases import PracticeCase
from practice_questions import PracticeQuestion
from question_step import Fault, Judge, QuestionStep
from saved_rules import SavedRulesComparison

# %% judging without the engine


@dataclass(kw_only=True)
class PlainJudge(Judge):
    """
    Judges a condition with rules read in plain Python.
    """

    rules: PlainRules = field(init=False)
    """
    The rules at the moment of the question.
    """

    def __post_init__(self) -> None:
        """
        Work out what the rules said before the new one was added.
        """
        file = SavedRulesFile(path=self.question.rules_path)
        self.rules = file.rules
        counting = [self.rules.find_counting(case=one.case) for one in self.cases]
        self.concluded = [
            None if one is None else next(self.find_repairs(name=one.conclusion))
            for one in counting
        ]
        self.fired = [None if one is None else id(one) for one in counting]
        deciding = counting[self.question.case_position]
        self.corner_case = None
        if deciding is not None:
            [place] = [
                place for place, one in enumerate(file.in_file_order) if one is deciding
            ]
            wanted = file.read_corner_cases()[place]
            self.corner_case = next(
                one.case
                for one in self.cases
                if CaseReader.from_case(case=one.case).values == wanted
            )

    def find_repairs(self, *, name: str) -> Iterator[Any]:
        """
        :param name: The name of a repair.
        :return: The repair, once for each case that needs it.
        """
        return (
            one.repair for one in self.cases if one.repair and one.repair.name == name
        )

    def find_holding(self, *, condition: str) -> list[bool]:
        """
        :param condition: A condition.
        :return: For each case whether it holds.
        """
        rule = PlainRule.from_text(condition=condition, conclusion=True)
        return [
            CaseReader.from_case(case=one.case).holds(node=rule.condition)
            for one in self.cases
        ]


# %% every answer


@dataclass(kw_only=True)
class SavedAnswersComparison:
    """
    Compares everything the engine told about one rule question, during the runs and
    afterwards, with plain Python.
    """

    question: PracticeQuestion
    """
    The question the answers belong to.
    """

    cases: list[PracticeCase]
    """
    The stored cases.
    """

    step: QuestionStep
    """
    Reads conditions as the runs did; its language model is never asked.
    """

    tried: set[str] = field(default_factory=set)
    """
    The conditions that were added to the rules already.
    """

    grown: SavedRulesComparison = field(init=False)
    """
    The rules with each accepted or refused condition added to them.
    """

    conditions: Comparison = field(
        default_factory=lambda: Comparison(about="cases a condition holds for")
    )
    """
    The engine that runs now.
    """

    shown: Comparison = field(
        default_factory=lambda: Comparison(
            about="what the language model was shown during the runs"
        )
    )
    """
    The conclusion, the rule that decided, its case, and the cases a draft holds for.
    """

    refusals: Comparison = field(
        default_factory=lambda: Comparison(
            about="whether a condition was accepted during the runs"
        )
    )
    """
    Accepting and refusing.
    """

    judged: Comparison = field(
        default_factory=lambda: Comparison(
            about="the saved verdicts and counts behind the published table"
        )
    )
    """
    What was saved about each answer.
    """

    def __post_init__(self) -> None:
        """
        Name the comparisons after the added rule.
        """
        self.grown = SavedRulesComparison(cases=self.cases)
        self.grown.conclusions.about += ", with one more rule"
        self.grown.deciding_rules.about += ", with one more rule"

    @staticmethod
    def read_answers() -> list[dict[str, Any]]:
        """
        :return: Every saved answer of both runs.
        """
        folder = Path(__file__).parent.parent / "results"
        return [
            json.loads(line)
            for path in sorted(folder.glob("question_step*.json.gz"))
            for line in gzip.decompress(path.read_bytes()).decode().splitlines()
        ]

    def compare_all(self) -> list[Comparison]:
        """
        :return: Everything that was compared.
        """
        judge = PlainJudge(question=self.question, cases=self.cases)
        for answer in self.read_answers():
            if answer["question"] != self.question.identifier:
                continue
            self.compare_verdicts(answer=answer, judge=judge)
            if "dialogue" in answer:
                dialogue = from_json(answer["dialogue"])
                self.compare_shown(dialogue=dialogue, judge=judge)
                self.compare_conditions(dialogue=dialogue, judge=judge)
        return [
            self.conditions,
            self.grown.conclusions,
            self.grown.deciding_rules,
            self.shown,
            self.refusals,
            self.judged,
        ]

    def compare_verdicts(self, *, answer: dict[str, Any], judge: PlainJudge) -> None:
        """
        :param answer: A saved answer.
        :param judge: Judges without the engine.
        """
        engine = {name: answer[name] for name in ("first_fault", "fault", "unseen")}
        plain = {
            "first_fault": judge.find_fault(holds_for=answer["first_holds_for"]),
            "fault": judge.find_fault(holds_for=answer["holds_for"]),
            "unseen": judge.count_unseen(holds_for=answer["holds_for"]),
        }
        for name in engine:
            self.judged.compare(
                engine=engine[name],
                plain=plain[name],
                question=f"{answer['way']}, {answer['question']}, {name}",
            )

    def compare_shown(self, *, dialogue: Dialogue, judge: PlainJudge) -> None:
        """
        :param dialogue: What was said about a question.
        :param judge: Judges without the engine.
        """
        name = judge.question.identifier
        new = judge.question.case_position
        concluded = judge.concluded[new]
        self.shown.compare(
            engine=dialogue.question.current_conclusion,
            plain=None if concluded is None else str(concluded),
            question=f"{name}, conclusion",
        )
        rule = dialogue.question.fired_rule
        corner_case = None if rule is None else rule.corner_case
        self.shown.compare(
            engine=None if corner_case is None else corner_case.values["cup_seen_at_x"],
            plain=(
                None
                if judge.corner_case is None
                else str(judge.corner_case.cup_seen_at_x)
            ),
            question=f"{name}, corner case",
        )
        for exchange in dialogue.exchanges:
            if isinstance(exchange.response, MatchingCasesShown) and isinstance(
                exchange.reply, MatchingCasesLookUp
            ):
                holding = judge.find_holding(condition=exchange.reply.condition)
                self.shown.compare(
                    engine=(
                        exchange.response.holds_for_new_case,
                        [one.number for one in exchange.response.cases],
                    ),
                    plain=(
                        holding[new],
                        [
                            number
                            for number, position in enumerate(
                                judge.question.recorded_positions, 1
                            )
                            if holding[position]
                        ],
                    ),
                    question=f"{name}, {exchange.reply.condition}",
                )

    def compare_conditions(self, *, dialogue: Dialogue, judge: PlainJudge) -> None:
        """
        :param dialogue: What was said about a question.
        :param judge: Judges without the engine.
        """
        handed_in = [
            exchange
            for exchange in dialogue.exchanges
            if isinstance(exchange.reply, ConditionReply)
        ]
        for exchange in handed_in:
            text = exchange.reply.condition
            engine = EQLSingleClassRDR.load(path=str(judge.question.rules_path))
            holds_for = self.step.find_holding(rdr=engine, text=text)
            if holds_for is None:
                raise SystemExit(f"Not a condition of the language: {text}")
            holding = judge.find_holding(condition=text)
            for position, (holds, wanted) in enumerate(zip(holds_for, holding)):
                self.conditions.compare(
                    engine=holds, plain=wanted, question=f"{text}, case {position}"
                )
            accepted = (
                exchange is handed_in[-1]
                and dialogue.outcome is DialogueOutcome.ACCEPTED
            )
            self.refusals.compare(
                engine=accepted,
                plain=judge.find_fault(holds_for=holding) is Fault.NONE,
                question=f"{judge.question.identifier}, {text}",
            )
            if text not in self.tried:
                self.tried.add(text)
                self.grow(engine=engine, text=text, judge=judge)

    def grow(
        self,
        *,
        engine: EQLSingleClassRDR,
        text: str,
        judge: PlainJudge,
    ) -> None:
        """
        Add a condition to the rules as a run would, and compare every case.

        :param engine: The rules in the engine.
        :param text: The condition.
        :param judge: Judges without the engine.
        """
        new = self.cases[judge.question.case_position]
        plain = SavedRulesFile(path=judge.question.rules_path).rules
        added = PlainRule.from_text(condition=text, conclusion=new.repair)
        anchor = engine.trace_classification(case=new.case).firing_anchor
        deciding = plain.find_counting(case=new.case)
        siblings = plain.rules if deciding is None else deciding.exceptions
        siblings.append(added)
        insert = insert_alternative if anchor is None else insert_refinement
        insert(
            engine.query._conditions_root_ if anchor is None else anchor,
            self.step.make_parser(rdr=engine).parse(text=text),
            engine.conclusion_variable,
            new.repair,
        )
        self.grown.compare(
            engine=engine, plain=plain, name=f"{judge.question.identifier}, {text}"
        )
