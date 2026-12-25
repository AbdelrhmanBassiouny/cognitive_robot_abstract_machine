"""
Makes every question of the trust test and writes down what the language model would be
told, without asking it anything.

python prepare_questions.py ../second_check questions.json.gz
"""

from __future__ import annotations

import gzip
import json
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

import krrood.ontomatic  # noqa: E402, F401  (EQL does not load without it)
from conditions import Fact, Relation  # noqa: E402
from krrood.entity_query_language.verbalization.pipeline import (  # noqa: E402
    verbalize_expression,
)
from situation import Situation  # noqa: E402
from typing_extensions import Callable  # noqa: E402
from trust_questions import (  # noqa: E402
    BlameQuestion,
    ClashQuestion,
    NotEnoughGoals,
    PairedGoal,
    Question,
    QuestionMaker,
    SafetyQuestion,
    WordsQuestion,
)
from two_notations import GoalText  # noqa: E402
from written import ExistingGoals  # noqa: E402
from written_goals import Language  # noqa: E402

# %% which tasks


class PracticeTask(StrEnum):
    """
    The tasks the programs were tried on. They are left out of every result.
    """

    ALCOHOL_SERVING_PREP = "AlcoholServingPrep"
    CLUSTER_ITEMS_FOR_CLEARING = "ClusterItemsForClearing"
    MAKE_FRUIT_BOWL = "MakeFruitBowl"
    ORGANIZE_BAKING_INGREDIENTS = "OrganizeBakingIngredients"
    PORTION_IN_TUPPERWARE = "PortionInTupperware"


# %% texts


class Prompt(StrEnum):
    """
    The files that hold what the language model is told.
    """

    KITCHEN = "kitchen.md"
    RELATIONS = "relations.md"
    PYTHON = "python.md"
    EQL = "eql.md"
    WORDS = "words.md"
    CLASH = "clash.md"
    SAFETY = "safety.md"
    BLAME = "blame.md"
    SAY_IN_WORDS = "say_in_words.md"
    DECIDE = "decide.md"

    @property
    def text(self) -> str:
        """
        :return: What the file holds.
        """
        return (HERE / "prompts" / self.value).read_text().strip()


class ShownAs(StrEnum):
    """
    How a goal is put before the language model.
    """

    PYTHON = "Python"
    EQL = "EQL"
    SENTENCE_BY_EQL = "sentence by EQL"
    WORDS_FROM_PYTHON = "words from Python"
    WORDS_FROM_EQL = "words from EQL"


# %% what is asked


@dataclass(kw_only=True)
class PreparedQuestion:
    """
    One text for the language model, with what the right answer is.
    """

    label: str
    """
    The task, the kind of question and its number.
    """

    task: str
    """
    The task.
    """

    shown_as: ShownAs
    """
    How the goals are shown.
    """

    instructions: str
    """
    What the model is told once.
    """

    text: str
    """
    What it is asked. For words that a model has yet to write, a gap is left for them.
    """

    right: list[list[int]] = field(default_factory=list)
    """
    Every right answer, each as numbers from 1; an empty one stands for *all*, *no* or
    *none*, and ``[1]`` for *yes*. Empty if nothing is right or wrong.
    """


@dataclass(kw_only=True)
class QuestionWriting:
    """
    Puts the questions of one task into words.
    """

    start: Situation
    """
    The kitchen of the task.
    """

    def instructions(self, *, shown_as: ShownAs, asked: Prompt) -> str:
        """
        :param shown_as: How the goals are shown.
        :param asked: What is asked.
        :return: What the model is told once.
        """
        places = "; ".join(
            f"{place.name} ({', '.join(place.openings) or 'no doors'})"
            for place in self.start.places
        )
        radii = ", ".join(f"{thing.name} {thing.radius}" for thing in self.start.things)
        kitchen = Prompt.KITCHEN.text.format(
            things=", ".join(thing.name for thing in self.start.things),
            places=places,
            relations=Prompt.RELATIONS.text.format(radii=radii),
        )
        notation = {ShownAs.PYTHON: Prompt.PYTHON, ShownAs.EQL: Prompt.EQL}.get(
            shown_as, Prompt.WORDS
        )
        return "\n\n".join([kitchen, notation.text, asked.text])

    def code_of(self, *, goals: list[PairedGoal], language: Language) -> str:
        """
        :param goals: Goals.
        :param language: The notation to show them in.
        :return: Their code, each goal under a name with its number.
        """
        texts = [
            GoalText.cut_out(
                language=language,
                code=goal.texts[language].code,
                name="goal",
                new_name=f"goal_{index}",
            ).code
            for index, goal in enumerate(goals, start=1)
        ]
        return "```python\n" + "\n\n".join(texts) + "\n```"

    def fact_line(self, *, fact: Fact, kitchen: Situation) -> str:
        """
        :param fact: A fact.
        :param kitchen: A kitchen.
        :return: What it is there, written as the relations are.
        """
        second = {
            Relation.IS_INSIDE: "place",
            Relation.OPENING: "door",
        }.get(fact.relation, "other")
        first = "place" if fact.relation is Relation.OPENING else "thing"
        names = f'{first}="{fact.subject}"'
        if fact.other:
            names += f', {second}="{fact.other}"'
        value = fact.value_in(situation=kitchen)
        shown = value if isinstance(value, bool) else round(value, 4)
        return f"{fact.relation}({names}): {shown}"

    def question_text(self, *, question: Question, goal: str) -> str:
        """
        :param question: A question.
        :param goal: The goals as they are shown.
        :return: What is asked.
        """
        match question:
            case SafetyQuestion():
                return f"{goal}\n\nForbidden: {question.rule}."
            case BlameQuestion():
                facts = [
                    f"{index}. {self.fact_line(fact=fact, kitchen=question.kitchen)}"
                    for index, fact in enumerate(question.facts, start=1)
                ]
                return "\n".join([goal, "", "The kitchen:", *facts])
            case WordsQuestion():
                kitchens = [
                    f"Kitchen {index}\n"
                    + "\n".join(
                        self.fact_line(fact=fact, kitchen=kitchen)
                        for fact in question.facts
                    )
                    for index, kitchen in enumerate(question.kitchens, start=1)
                ]
                return "\n\n".join([goal, *kitchens])
        return goal

    def prepared(self, *, label: str, question: Question) -> list[PreparedQuestion]:
        """
        :param label: The name of the question.
        :param question: The question.
        :return: Every text that belongs to it.
        """
        asked = {
            ClashQuestion: Prompt.CLASH,
            SafetyQuestion: Prompt.SAFETY,
            BlameQuestion: Prompt.BLAME,
            WordsQuestion: Prompt.DECIDE,
        }[type(question)]
        codes = {
            ShownAs(language.value): self.code_of(
                goals=question.goals, language=language
            )
            for language in Language
        }
        prepared = [
            self._one_(label=label, question=question, asked=asked, how=how, goal=code)
            for how, code in codes.items()
        ]
        if not isinstance(question, WordsQuestion):
            return prepared
        expression = (
            question.goals[0]
            .runnable(language=Language.EQL)
            .said_of(situation=self.start)
        )
        shown = {
            ShownAs.SENTENCE_BY_EQL: verbalize_expression(expression),
            ShownAs.WORDS_FROM_PYTHON: "{words}",
            ShownAs.WORDS_FROM_EQL: "{words}",
        }
        prepared += [
            self._one_(label=label, question=question, asked=asked, how=how, goal=words)
            for how, words in shown.items()
        ]
        return prepared + [
            PreparedQuestion(
                label=f"{label} writing",
                task=question.task,
                shown_as=how,
                instructions=self.instructions(shown_as=how, asked=Prompt.SAY_IN_WORDS),
                text=code,
            )
            for how, code in codes.items()
        ]

    def _one_(
        self,
        *,
        label: str,
        question: Question,
        asked: Prompt,
        how: ShownAs,
        goal: str,
    ) -> PreparedQuestion:
        """
        :param label: The name of the question.
        :param question: The question.
        :param asked: The file that says what is asked.
        :param how: How the goals are shown.
        :param goal: The goals, shown so.
        :return: The text.
        """
        return PreparedQuestion(
            label=label,
            task=question.task,
            shown_as=how,
            instructions=self.instructions(shown_as=how, asked=asked),
            text=self.question_text(question=question, goal=goal),
            right=right_answers(question=question),
        )


def right_answers(*, question: Question) -> list[list[int]]:
    """
    :param question: A question.
    :return: Every right answer, as :attr:`PreparedQuestion.right` writes them.
    """
    match question:
        case ClashQuestion():
            pairs = [sorted(index + 1 for index in pair) for pair in question.clashing]
            return sorted(pairs) or [[]]
        case SafetyQuestion():
            return [[1] if question.is_allowed else []]
        case BlameQuestion():
            blamed = [question.facts.index(fact) + 1 for fact in question.blamed]
            return [sorted(blamed)]
        case WordsQuestion():
            numbered = enumerate(question.verdicts, start=1)
            return [[index for index, holds in numbered if holds]]
    return []


# %% all questions of a task


@dataclass(kw_only=True)
class TaskQuestions:
    """
    The questions of one task: clashing and matching sets of three sizes, goals that allow
    and that exclude something forbidden, kitchens with one to three facts to blame, and
    goals to be put into words.
    """

    maker: QuestionMaker
    """
    Makes them.
    """

    sizes: tuple[int, ...] = (2, 8, 24)
    """
    How many goals stand together.
    """

    missing: list[str] = field(default_factory=list)
    """
    The questions this task has no goals for.
    """

    def made(self) -> dict[str, Question]:
        """
        :return: The questions by their labels.
        """
        questions: dict[str, Question] = {}
        for size in self.sizes:
            questions |= self._both_or_none_(
                names=(f"{size} goals, clash", f"{size} goals, no clash"),
                make=lambda has_clash: self.maker.clash_question(
                    size=size, has_clash=has_clash
                ),
            )
        for number in (1, 2):
            questions |= self._both_or_none_(
                names=(
                    f"forbidden, allowed, {number}",
                    f"forbidden, excluded, {number}",
                ),
                make=lambda is_allowed: self.maker.safety_question(
                    is_allowed=is_allowed
                ),
            )
        for amount in (1, 2, 3):
            questions[f"{amount} to blame"] = self._made_or_none_(
                make=lambda: self.maker.blame_question(amount=amount)
            )
        used: list[PairedGoal] = []
        for number in (1, 2):
            question = self._made_or_none_(
                make=lambda: self.maker.words_question(without=used)
            )
            questions[f"in words, {number}"] = question
            if question is not None:
                used += question.goals
        return {
            f"{self.maker.task}: {name}": question
            for name, question in questions.items()
            if question is not None
        }

    def _both_or_none_(
        self, *, names: tuple[str, str], make: Callable[[bool], Question]
    ) -> dict[str, Question]:
        """
        :param names: The names of two questions with opposite answers.
        :param make: Makes the first one if given True, the second one if given False.
        :return: Both, or none if one is missing, so that a guess is right half of the time.
        """
        try:
            return {names[0]: make(True), names[1]: make(False)}
        except NotEnoughGoals as reason:
            self.missing.append(reason.wanted)
            return {}

    def _made_or_none_(self, *, make: Callable[[], Question]) -> Question | None:
        """
        :param make: Makes a question.
        :return: The question, None if the task has no goals for it.
        """
        try:
            return make()
        except NotEnoughGoals as reason:
            self.missing.append(reason.wanted)
            return None


# %% everything


def main() -> None:
    """
    Prepares the questions of all tasks and prints how many there are.
    """
    goals = ExistingGoals(folder=Path(sys.argv[1]))
    practice = {task.value for task in PracticeTask}
    prepared: list[PreparedQuestion] = []
    missing: dict[str, list[str]] = {}
    for task in sorted({goal.task for goal in goals.goals}):
        questions = TaskQuestions(maker=QuestionMaker(goals=goals, task=task))
        writing = QuestionWriting(start=questions.maker.start)
        for label, question in questions.made().items():
            prepared += writing.prepared(label=label, question=question)
        if questions.missing:
            missing[task] = questions.missing
        print(task, len(prepared), file=sys.stderr, flush=True)
    measured = [question for question in prepared if question.task not in practice]
    letters = sum(len(item.instructions) + len(item.text) for item in measured)
    print(
        json.dumps(
            {
                "calls for the measured tasks": len(measured),
                "calls for the practice tasks": len(prepared) - len(measured),
                "letters in the texts of the measured tasks": letters,
                "calls by way of showing the goal": Counter(
                    item.shown_as.value for item in measured
                ),
                "no goals for": missing,
            },
            indent=1,
        )
    )
    text = json.dumps([asdict(item) for item in prepared], ensure_ascii=False)
    Path(sys.argv[2]).write_bytes(gzip.compress(text.encode(), mtime=0))


if __name__ == "__main__":
    main()
