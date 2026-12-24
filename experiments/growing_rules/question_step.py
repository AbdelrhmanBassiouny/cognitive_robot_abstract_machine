"""
Tries the question step with real answers of a language model.

Every way of answering gets the same questions. All of them are judged by the same few
lines, which read only for which stored cases the final condition holds.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path

from typing_extensions import Any

from interface_arm import LanguageModelProgram, RuleText
from krrood.adapters.json_serializer import to_json
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
)
from krrood.entity_query_language.rdr.dialogue import ConditionReply, DialogueOutcome
from krrood.entity_query_language.rdr.exceptions import (
    ConditionLanguageError,
    NoAnswerProvided,
)
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.guard_condition import GuardCondition
from krrood.entity_query_language.rdr.serialization import NullModelSaver
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from krrood.entity_query_language.verbalization.pipeline import VerbalizationPipeline
from language_model import LanguageModel, Prompt, Usage, read_json_object
from practice_cases import FailedGrasp, PracticeCase
from practice_questions import PracticeQuestion
from shell_arm import ShellTypist

# %% the ways of answering


class Way(StrEnum):
    """
    A way of answering a question.
    """

    SHELL = "shell"
    """
    The interactive shell as it is.
    """

    INTERFACE = "interface"
    """
    The new interface without look-ups.
    """

    LOOK_UPS = "look_ups"
    """
    The new interface with look-ups.
    """

    RULES_AS_LANGUAGE = "rules_as_language"
    """
    With look-ups, and the rules shown only in the condition language.
    """

    RULES_AS_WORDS = "rules_as_words"
    """
    With look-ups, and the rules shown only in words.
    """

    WORDS_FIRST = "words_first"
    """
    With look-ups, and the rule said in words before it is written.
    """

    @property
    def number_of_look_ups(self) -> int:
        """
        How many look-ups are allowed.
        """
        return 0 if self is Way.INTERFACE else 6

    @property
    def rule_text(self) -> RuleText:
        """
        How the rules are shown.
        """
        match self:
            case Way.RULES_AS_LANGUAGE:
                return RuleText.LANGUAGE
            case Way.RULES_AS_WORDS:
                return RuleText.WORDS
        return RuleText.BOTH


class Fault(StrEnum):
    """
    What is wrong with an answer, the worst first.
    """

    NO_CONDITION = "no usable condition"
    STOPS_WITH_ERROR = "stops with an error on a recorded case"
    MISSES_NEW_CASE = "false for the new case"
    HOLDS_FOR_CORNER_CASE = "true for the corner case"
    CHANGES_RECORDED_CASE = "changes a recorded case"
    NONE = "fits"


# %% judging


@dataclass(kw_only=True)
class Judge:
    """
    Judges a condition by the cases it holds for.
    """

    question: PracticeQuestion
    """
    The question the condition answers.
    """

    cases: list[PracticeCase]
    """
    All stored cases.
    """

    concluded: list[Any] = field(init=False)
    """
    What the rules conclude for each stored case.
    """

    fired: list[Any] = field(init=False)
    """
    Which rule fires for each stored case.
    """

    corner_case: FailedGrasp | None = field(init=False)
    """
    The case the rule that fires for the new case was written for.
    """

    def __post_init__(self) -> None:
        rdr = EQLSingleClassRDR.load(path=str(self.question.rules_path))
        traces = [rdr.trace_classification(case=case.case) for case in self.cases]
        self.concluded = [trace.conclusion for trace in traces]
        self.fired = [trace.firing_anchor_id for trace in traces]
        self.corner_case = rdr.corner_cases.get_corner_case_for_node(
            self.fired[self.question.case_position]
        )

    def find_fault(self, *, holds_for: list[bool | None] | None) -> Fault:
        """
        :param holds_for: For each stored case whether the condition holds, ``None`` for a
            case that stops it with an error.
        :return: What is wrong with it.
        """
        if holds_for is None:
            return Fault.NO_CONDITION
        new = self.question.case_position
        if any(
            holds_for[position] is None and self.fired[position] == self.fired[new]
            for position in self.question.recorded_positions
        ):
            return Fault.STOPS_WITH_ERROR
        if not holds_for[new]:
            return Fault.MISSES_NEW_CASE
        if self.corner_case is not None and any(
            holds and case.case == self.corner_case
            for holds, case in zip(holds_for, self.cases)
        ):
            return Fault.HOLDS_FOR_CORNER_CASE
        if any(
            holds_for[position]
            and self.fired[position] == self.fired[new]
            and self.concluded[position] == self.cases[position].repair
            and self.cases[position].repair != self.cases[new].repair
            for position in self.question.recorded_positions
        ):
            return Fault.CHANGES_RECORDED_CASE
        return Fault.NONE

    def count_unseen(self, *, holds_for: list[bool | None] | None) -> dict[str, int]:
        """
        :param holds_for: For each stored case whether the condition holds, ``None`` for a
            case that stops it with an error.
        :return: How many cases that were not recorded the rules get right before and
            after the new rule joins them.
        """
        new = self.question.case_position
        unseen = [
            position
            for position, case in enumerate(self.cases)
            if case.repair is not None
            and position != new
            and position not in self.question.recorded_positions
        ]
        holds_after = [
            holds_for is not None
            and self.fired[position] == self.fired[new]
            and holds_for[position]
            for position in unseen
        ]
        after = [
            (
                None
                if holds is None
                else self.cases[new].repair
                if holds
                else self.concluded[position]
            )
            for position, holds in zip(unseen, holds_after)
        ]
        return {
            "unseen": len(unseen),
            "right_before": sum(
                self.concluded[position] == self.cases[position].repair
                for position in unseen
            ),
            "right_after": sum(
                conclusion == self.cases[position].repair
                for position, conclusion in zip(unseen, after)
            ),
        }


# %% what the words say


@dataclass(kw_only=True)
class WordsReader:
    """
    Compares a condition with its description in words.
    """

    language_model: LanguageModel
    """
    The reader, who never sees the condition.
    """

    attributes: str
    """
    What the measurements mean.
    """

    cases: list[PracticeCase]
    """
    All stored cases.
    """

    def compare(
        self,
        *,
        words: str,
        holds_for: list[bool],
        question: PracticeQuestion,
        usage: Usage,
    ) -> dict[str, Any]:
        """
        :param words: The description.
        :param holds_for: For each stored case whether the condition holds, ``None`` for a
            case that stops it with an error.
        :param question: The question the condition answers.
        :param usage: Where the cost is added.
        :return: Eight fresh cases, whether the condition holds for them, and whether the
            reader thinks so.
        """
        known = {*question.recorded_positions, question.case_position}
        fresh = [
            position for position in range(len(self.cases)) if position not in known
        ]
        random.Random(question.identifier).shuffle(fresh)
        holding = [position for position in fresh if holds_for[position]][:4]
        others = [position for position in fresh if not holds_for[position]]
        chosen = sorted(holding + others[: 8 - len(holding)])
        shown = "\n".join(
            f"Case {number}: {describe_case(case=self.cases[position].case)}"
            for number, position in enumerate(chosen, start=1)
        )
        found = read_json_object(
            text=self.language_model.ask(
                instructions=Prompt.READER.text.format(attributes=self.attributes),
                question=f"The description:\n{words}\n\nThe cases:\n{shown}",
                usage=usage,
            )
        )
        return {
            "positions": chosen,
            "condition": [holds_for[position] for position in chosen],
            "reader": found["applies"] if isinstance(found, dict) else None,
        }


def describe_case(*, case: FailedGrasp) -> str:
    """
    :param case: A case.
    :return: What was measured, without the repair.
    """
    return ", ".join(
        f"{name} = {value.name if name == 'ending' else 'missing' if value is None else value}"
        for name, value in vars(case).items()
        if name != "repair"
    )


# %% asking


@dataclass(kw_only=True)
class QuestionStep:
    """
    Asks the questions in every way and writes down what came out.
    """

    language_model: LanguageModel
    """
    Who answers and who reads the words.
    """

    krrood_source: Path
    """
    The source folder of the version of ``krrood`` that has the shell.
    """

    path: Path
    """
    The file that gets one line per answer.
    """

    raw_cases: list[dict[str, Any]] = field(init=False)
    """
    All stored cases as they are stored.
    """

    cases: list[PracticeCase] = field(init=False)
    """
    All stored cases.
    """

    attributes: str = field(init=False)
    """
    What the measurements mean, as the new interface says it.
    """

    def __post_init__(self) -> None:
        source = Path(__file__).parent / "results" / "practice_cases.json.gz"
        self.raw_cases = json.loads(gzip.decompress(source.read_bytes()))
        self.cases = PracticeCase.load_all()
        self.attributes = "\n".join(
            f"- {attribute.attribute_name}: {' '.join((attribute.meaning or '').split())}"
            for attribute in CaseVocabulary.from_case_type(
                case_type=FailedGrasp, withheld_attribute_names=["repair"]
            ).attributes
        )

    def answer(self, *, way: Way, question: PracticeQuestion) -> dict[str, Any]:
        """
        :param way: How to answer.
        :param question: The question.
        :return: The answer, judged.
        """
        judge = Judge(question=question, cases=self.cases)
        found = (
            self.answer_at_shell(question=question)
            if way is Way.SHELL
            else self.answer_interface(way=way, question=question)
        )
        reading_usage = Usage()
        reader = WordsReader(
            language_model=self.language_model,
            attributes=self.attributes,
            cases=self.cases,
        )
        final, words = found["holds_for"], found["reason"]
        first = found["first_holds_for"]
        found |= {
            "way": way,
            "question": question.identifier,
            "first_fault": judge.find_fault(holds_for=first),
            "fault": judge.find_fault(holds_for=final),
            "unseen": judge.count_unseen(holds_for=final),
            "reading": (
                reader.compare(
                    words=words, holds_for=final, question=question, usage=reading_usage
                )
                if final is not None and words
                else None
            ),
            "machine_reading": (
                reader.compare(
                    words=found["machine_words"],
                    holds_for=final,
                    question=question,
                    usage=reading_usage,
                )
                if way is Way.LOOK_UPS and final is not None
                else None
            ),
            "reading_usage": asdict(reading_usage),
        }
        return found

    def answer_at_shell(self, *, question: PracticeQuestion) -> dict[str, Any]:
        """
        :param question: The question.
        :return: What was typed and for which cases the accepted condition holds.
        """
        typist = ShellTypist(
            language_model=self.language_model,
            krrood_source=self.krrood_source,
            attributes=self.attributes,
        )
        answer = typist.answer(
            question=question,
            case={
                "case": self.raw_cases[question.case_position],
                "repair": self.cases[question.case_position].repair.value,
            },
            cases=self.raw_cases,
        )
        return {
            **asdict(answer),
            "first_holds_for": answer.holds_for if answer.hand_ins == 1 else None,
        }

    def answer_interface(
        self, *, way: Way, question: PracticeQuestion
    ) -> dict[str, Any]:
        """
        :param way: How to answer.
        :param question: The question.
        :return: The dialogue and for which cases the last usable condition holds.
        """
        rdr = question.load_rules(cases=self.cases)
        rdr.model_saver = NullModelSaver()
        program = LanguageModelProgram(
            language_model=self.language_model,
            number_of_look_ups=way.number_of_look_ups,
            rule_text=way.rule_text,
            words_first=way is Way.WORDS_FIRST,
        )
        new = self.cases[question.case_position]
        try:
            rdr.fit_case(new.case, new.repair, Expert(interface=program))
        except NoAnswerProvided:
            pass
        dialogue = program.dialogues[-1]
        replies = [
            exchange.reply
            for exchange in dialogue.exchanges
            if isinstance(exchange.reply, ConditionReply)
        ]
        accepted = dialogue.outcome is DialogueOutcome.ACCEPTED
        return {
            "dialogue": to_json(dialogue),
            "raw_replies": program.raw_replies,
            "words_said_first": program.words,
            "hand_ins": len(replies),
            "reason": replies[-1].reason if accepted else None,
            "machine_words": (
                self.put_in_words(rdr=rdr, text=replies[-1].condition)
                if accepted
                else None
            ),
            "first_holds_for": (
                self.find_holding(rdr=rdr, text=replies[0].condition)
                if replies
                else None
            ),
            "holds_for": (
                self.find_holding(rdr=rdr, text=replies[-1].condition)
                if accepted
                else None
            ),
            "usage": asdict(program.usage),
        }

    def find_holding(self, *, rdr: EQLSingleClassRDR, text: str) -> list[bool] | None:
        """
        :param rdr: The rules the condition is meant for.
        :param text: A condition.
        :return: For each stored case whether it holds, or ``None`` when it is not a
            condition.
        """
        try:
            guard = GuardCondition(
                original_expression=self.make_parser(rdr=rdr).parse(text=text)
            )
        except ConditionLanguageError:
            return None
        return [
            guard.holds_for(shared_variable=rdr.case_variable, case=case.case)
            for case in self.cases
        ]

    def put_in_words(self, *, rdr: EQLSingleClassRDR, text: str) -> str:
        """
        :param rdr: The rules the condition is meant for.
        :param text: A condition.
        :return: The condition as the entity query language says it in words.
        """
        return VerbalizationPipeline.plain().verbalize(
            expression=self.make_parser(rdr=rdr).parse(text=text)
        )

    def make_parser(self, *, rdr: EQLSingleClassRDR) -> ConditionParser:
        """
        :param rdr: The rules a condition is meant for.
        :return: What reads the condition.
        """
        return ConditionParser(
            case_variable=rdr.case_variable,
            vocabulary=CaseVocabulary.from_case_type(
                case_type=FailedGrasp, withheld_attribute_names=["repair"]
            ),
        )

    def run(self, *, ways: list[Way], number_of_questions: int, workers: int) -> None:
        """
        Ask what was not answered yet.

        Each question gets a process of its own, since rules cannot be built or asked in
        two threads at once.

        :param ways: The ways to try.
        :param number_of_questions: How many of the questions to ask.
        :param workers: How many questions to ask at once.
        """
        done = set()
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                entry = json.loads(line)
                done.add((entry["way"], entry["question"]))
        questions = PracticeQuestion.load_all()
        random.Random(0).shuffle(questions)
        tasks = [
            (way, question)
            for question in questions[:number_of_questions]
            for way in ways
            if (way, question.identifier) not in done
        ]
        self.language_model.most_dollars /= workers
        with ProcessPoolExecutor(workers) as pool:
            running = {
                pool.submit(self.answer_and_store, way=way, question=question): (
                    way,
                    question,
                )
                for way, question in tasks
            }
            for finished in as_completed(running):
                way, question = running[finished]
                print(way.value, question.identifier, finished.exception() or "done")

    def answer_and_store(self, *, way: Way, question: PracticeQuestion) -> None:
        """
        :param way: How to answer.
        :param question: The question, whose judged answer is added to the file.
        """
        found = self.answer(way=way, question=question)
        with self.path.open("a") as file:
            file.write(json.dumps(found) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--krrood-source", type=Path, required=True)
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--ways", nargs="+", type=Way, default=list(Way)[:3])
    parser.add_argument("--questions", type=int, default=30)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--most-dollars", type=float, default=6.0)
    arguments = parser.parse_args()
    language_model = LanguageModel(
        name=arguments.model,
        effort=arguments.effort,
        most_dollars=arguments.most_dollars,
    )
    QuestionStep(
        language_model=language_model,
        krrood_source=arguments.krrood_source,
        path=arguments.path,
    ).run(
        ways=arguments.ways,
        number_of_questions=arguments.questions,
        workers=arguments.workers,
    )
