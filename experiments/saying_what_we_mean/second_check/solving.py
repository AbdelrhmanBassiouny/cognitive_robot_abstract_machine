"""
The ways to find out whether a kitchen is as the person wanted it, for the second check
for room.
"""

from __future__ import annotations

import hashlib
import random
import re
import threading
from abc import ABC, abstractmethod
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from drawn_task import DrawnTask, LotJudge, Variant, WishKind
from hidden_changes import every_change
from language_model import Answer, LanguageModel
from questions import Dialogue
from situation import EndState, TaskStates
from written_goals import Language, Outcome, WrittenGoals

# %% texts


class Prompt(StrEnum):
    """
    The files that hold what the language model is told.
    """

    RELATIONS = "relations.md"
    PYTHON = "python.md"
    EQL = "eql.md"
    WRITE_GOAL = "write_goal.md"
    MEANINGS_GOALS = "meanings_goals.md"
    MEANINGS_WORDS = "meanings_words.md"
    STRIKE_OUT = "strike_out.md"
    LOOK_FOR = "look_for.md"
    JUDGE = "judge_noted.md"
    EXPLAIN = "explain.md"
    READ_BACK = "read_back.md"
    REPAIR = "repair.md"
    TOLD = "told.md"

    @property
    def text(self) -> str:
        """
        :return: What the file holds.
        """
        return (Path(__file__).with_name("prompts") / self.value).read_text()


def instructions(*, prompts: tuple[Prompt, ...]) -> str:
    """
    :param prompts: What is told besides what a kitchen is described by.
    :return: The whole text the model is told once.
    """
    shared = Path(__file__).resolve().parent.parent / "prompts" / "shared.md"
    return "\n".join([shared.read_text(), *(prompt.text for prompt in prompts)])


# %% asking the language model


@dataclass(kw_only=True)
class ThriftyModel(LanguageModel):
    """
    Asks no more than a few questions at once, and the same question only once.
    """

    at_once: int = 10
    """
    How many questions may be open at the same time.
    """

    def __post_init__(self) -> None:
        """
        Prepares the locks.
        """
        self.gate = threading.Semaphore(self.at_once)
        self.guard = threading.Lock()
        self.open_questions: dict[tuple[str, str], threading.Lock] = {}

    @contextmanager
    def one_at_a_time(self, *, label: str, question: str) -> Iterator[None]:
        """
        Lets only one thread ask a question; the others then find its answer.

        :param label: Which question this is.
        :param question: What to ask.
        """
        with self.guard:
            lock = self.open_questions.setdefault((label, question), threading.Lock())
        with lock:
            yield

    def ask(
        self, *, label: str, instructions: str, question: str, attempts: int = 6
    ) -> Answer:
        with self.one_at_a_time(label=label, question=question), self.gate:
            return super().ask(
                label=label,
                instructions=instructions,
                question=question,
                attempts=attempts,
            )


@dataclass(kw_only=True)
class Ledger:
    """
    Remembers what one run asked, and how many runs share each question.
    """

    model: LanguageModel
    """
    The language model.
    """

    answers: dict[str, Answer] = field(default_factory=dict)
    """
    Every answer by a mark of its question.
    """

    shares: dict[str, int] = field(default_factory=dict)
    """
    By the mark of a question, how many runs share its answer.
    """

    def enter(self, *, answer: Answer, shares: int) -> None:
        """
        :param answer: An answer; the same question is entered once.
        :param shares: How many runs share it.
        """
        text = f"{answer.label}\n{answer.question}"
        mark = hashlib.sha256(text.encode()).hexdigest()[:20]
        self.answers[mark] = answer
        self.shares[mark] = shares

    @property
    def million_tokens_read(self) -> float:
        """
        :return: The run's share of what was read, in millions of tokens.
        """
        read = sum(
            answer.input_tokens / self.shares[mark]
            for mark, answer in self.answers.items()
        )
        return read / 1e6

    def ask(
        self, *, label: str, prompts: tuple[Prompt, ...], question: str, shares: int = 1
    ) -> str:
        """
        :param label: Which question this is.
        :param prompts: What to tell the model once.
        :param question: What to ask.
        :param shares: How many runs use the same answer.
        :return: The reply.
        """
        answer = self.model.ask(
            label=label, instructions=instructions(prompts=prompts), question=question
        )
        self.enter(answer=answer, shares=shares)
        return answer.text


@dataclass(kw_only=True)
class SharedQuestions:
    """
    Stands in for the language model while the questions to the person are chosen, and
    enters them in the ledger.
    """

    ledger: Ledger
    """
    Where they are entered.
    """

    shares: int
    """
    How many runs use the same questions.
    """

    def ask(self, *, label: str, instructions: str, question: str) -> Answer:
        """
        :param label: Which question this is.
        :param instructions: What to tell the model once.
        :param question: What to ask.
        :return: The answer.
        """
        answer = self.ledger.model.ask(
            label=label, instructions=instructions, question=question
        )
        self.ledger.enter(answer=answer, shares=self.shares)
        return answer


# %% what is decided


@dataclass(kw_only=True)
class Decision:
    """
    What one method says of one kitchen.
    """

    variant: str
    """
    The version of the task.
    """

    state: str
    """
    How the kitchen was made.
    """

    decision: bool | None
    """
    Whether the method calls the order carried out, None where it gave no usable answer.
    """

    because: str
    """
    What is behind it.
    """

    accepted: bool
    """
    What the person says.
    """

    has_mishap: bool
    """
    Whether a thing lies on the floor or a dish is upside down.
    """


@dataclass(kw_only=True)
class Scene:
    """
    One version of a task as a method meets it.
    """

    drawn: DrawnTask
    """
    The task.
    """

    variant: Variant
    """
    The version.
    """

    ledger: Ledger
    """
    Where every question is entered.
    """

    repeat: int
    """
    Which repeat this is.
    """

    task: TaskStates = field(init=False)
    """
    The house that is scored.
    """

    practice: TaskStates = field(init=False)
    """
    The house that can be asked about.
    """

    dialogue: Dialogue = field(init=False)
    """
    The questions to the person.
    """

    def __post_init__(self) -> None:
        """
        Looks up the two houses.
        """
        self.task, self.practice = self.drawn.states(variant=self.variant)
        self.dialogue = Dialogue(
            model=SharedQuestions(ledger=self.ledger, shares=self.runs_that_ask),
            task=self.task,
            practice=self.practice,
        )

    @property
    def runs_that_ask(self) -> int:
        """
        :return: How many planned runs use the same questions: with two changes, one run each
            that judges and that knows the lot, and three that write a Python goal.
        """
        return 5 if self.variant is Variant.TWO_CHANGES else 15

    @property
    def introduction(self) -> str:
        """
        :return: The order and the kitchen at the start.
        """
        return (
            f"THE ORDER\n{self.task.title}\n\n"
            f"THE KITCHEN AT THE START\n{self.task.start.describe()}\n"
        )

    @property
    def pool(self) -> list[EndState]:
        """
        :return: The practice kitchens that can be asked about.
        """
        return self.dialogue.pool()

    def label(self, *, words: str, is_shared: bool = False) -> str:
        """
        :param words: What is asked.
        :param is_shared: Whether the answer is the same in every version of the task.
        :return: A label that tells this question from every other one.
        """
        variant = "every version" if is_shared else self.variant
        return f"{self.task.task} | {variant} | {words} | {self.repeat}"

    def ask_person(self) -> dict[int, bool]:
        """
        :return: By the number of a practice kitchen, what the person said of it.
        """
        return self.dialogue.ask_person(order=self.task.title)

    def draw_unasked(
        self, *, among: list[int], asked: dict[int, bool], most: int, words: str
    ) -> list[int]:
        """
        :param among: Numbers of practice kitchens.
        :param asked: Those the person was asked about.
        :param most: How many to draw at most.
        :param words: What they are for, part of the lot.
        :return: Some of the others, drawn by lot.
        """
        left = [number for number in among if number not in asked]
        dice = random.Random(self.label(words=words))
        return sorted(dice.sample(left, min(most, len(left))))

    def show(self, *, numbers: list[int]) -> str:
        """
        :param numbers: Numbers of practice kitchens.
        :return: These kitchens as text.
        """
        return "\n\n".join(
            f"PRACTICE KITCHEN {number}\n{self.pool[number - 1].situation.describe()}"
            for number in numbers
        )

    def conclude(self, *, said: dict[str, tuple[bool | None, str]]) -> list[Decision]:
        """
        :param said: By scored end state, the verdict and what is behind it.
        :return: The decisions.
        """
        return [
            Decision(
                variant=self.variant,
                state=state.name,
                decision=said[state.name][0],
                because=said[state.name][1],
                accepted=state.accepted,
                has_mishap=bool(state.situation.mishaps()),
            )
            for state in self.task.end_states
        ]


# %% methods


@dataclass(kw_only=True)
class Method(ABC):
    """
    One way to find out whether a kitchen is as the person wanted it.
    """

    @abstractmethod
    def decide(self, *, scene: Scene) -> list[Decision]:
        """
        :param scene: One version of a task.
        :return: What it says of every scored end state.
        """


@dataclass(kw_only=True)
class JudgeEach(Method, ABC):
    """
    The language model looks at every kitchen itself.
    """

    @abstractmethod
    def prepare(self, *, scene: Scene) -> str:
        """
        :param scene: One version of a task.
        :return: What the model gets to read beside each kitchen.
        """

    def decide(self, *, scene: Scene) -> list[Decision]:
        prepared = f"{scene.introduction}\n{self.prepare(scene=scene)}"

        def judge(state: EndState) -> tuple[bool | None, str]:
            reply = scene.ledger.ask(
                label=scene.label(words=f"{type(self).__name__} judges {state.name}"),
                prompts=(Prompt.JUDGE,),
                question=f"{prepared}\nTHE KITCHEN NOW\n{state.situation.describe()}\n",
            )
            found = re.findall(r"VERDICT: (done|not done)", reply)
            reason = reply.split("VERDICT:")[0].strip()[-600:]
            return (found[-1] == "done" if found else None), f"The model says: {reason}"

        with ThreadPoolExecutor(max_workers=8) as pool:
            replies = list(pool.map(judge, scene.task.end_states))
        names = [state.name for state in scene.task.end_states]
        return scene.conclude(said=dict(zip(names, replies, strict=True)))


@dataclass(kw_only=True)
class JudgeWithNote(JudgeEach):
    """
    The model hears the answers and notes beforehand what to look for.
    """

    def prepare(self, *, scene: Scene) -> str:
        asked = scene.ask_person()
        told = scene.dialogue.tell(picked=asked)
        drawn = scene.draw_unasked(
            among=list(range(1, len(scene.pool) + 1)), asked=asked, most=4, words="look"
        )
        note = scene.ledger.ask(
            label=scene.label(words="note"),
            prompts=(Prompt.LOOK_FOR,),
            question=f"{scene.introduction}\n{told}\nFOUR KITCHENS DRAWN BY LOT IN THAT HOUSE\n\n{scene.show(numbers=drawn)}\n",
        )
        return f"{told}\nYOUR NOTE\n{note.split('NOTE')[-1].strip()}\n"


@dataclass(kw_only=True)
class JudgeWithMeanings(JudgeEach):
    """
    The model lists possible meanings in words and strikes them out itself.
    """

    def prepare(self, *, scene: Scene) -> str:
        listed = scene.ledger.ask(
            label=scene.label(words="meanings in words", is_shared=True),
            prompts=(Prompt.MEANINGS_WORDS,),
            question=scene.introduction,
        )
        told = scene.dialogue.tell(picked=scene.ask_person())
        meanings = listed.split("MEANINGS")[-1].strip()
        left = scene.ledger.ask(
            label=scene.label(words="strike out"),
            prompts=(Prompt.STRIKE_OUT,),
            question=f"{scene.introduction}\n{told}\nTHE MEANINGS\n{meanings}\n",
        )
        kept = left.split("MEANINGS LEFT")[-1].strip()
        return f"{told}\nTHE MEANINGS THE PERSON MAY STILL HAVE, OF THOSE YOU LISTED\n{kept}\n"


@dataclass(kw_only=True)
class Written(Method, ABC):
    """
    The language model writes goals, and a program puts them to the kitchens.
    """

    language: Language
    """
    The language the goals are written in.
    """

    @property
    def prompts(self) -> tuple[Prompt, ...]:
        """
        :return: What the model is told about this language.
        """
        own = Prompt.PYTHON if self.language is Language.PYTHON else Prompt.EQL
        return Prompt.RELATIONS, own

    def write(
        self,
        *,
        scene: Scene,
        label: str,
        prompt: Prompt,
        question: str,
        shares: int = 1,
    ) -> tuple[WrittenGoals, Outcome]:
        """
        Lets the model write goals, and repair them once if they do not run.

        :param scene: One version of a task.
        :param label: Which question this is.
        :param prompt: What it is asked to write.
        :param question: What it gets to read.
        :param shares: How many runs use the same answer.
        :return: The goals, and what they say of the scored kitchens and then of the
            practice ones.
        """
        ends = [state.situation for state in scene.task.end_states]
        ends += [state.situation for state in scene.pool]
        reply = scene.ledger.ask(
            label=label,
            prompts=(*self.prompts, prompt),
            question=question,
            shares=shares,
        )
        goals = WrittenGoals.from_answer(text=reply, language=self.language)
        outcome = goals.decide(ends=ends)
        scored = len(scene.task.end_states)
        fails = [
            name for name, said in outcome.verdicts.items() if None in said[:scored]
        ]
        if not outcome.error and len(fails) * 2 <= len(outcome.verdicts):
            return goals, outcome
        wrong = outcome.error or "\n".join(
            f"{name}: {outcome.problems[name]}" for name in fails
        )
        reply = scene.ledger.ask(
            label=f"{label} | repair",
            prompts=(*self.prompts, prompt, Prompt.REPAIR),
            question=f"{question}\nYOUR CODE\n```python\n{goals.code}\n```\n\nWHAT WENT WRONG\n{wrong}\n",
            shares=shares,
        )
        goals = WrittenGoals.from_answer(text=reply, language=self.language)
        return goals, goals.decide(ends=ends)

    @staticmethod
    def verdicts_of_one(
        *, scene: Scene, outcome: Outcome, because: str
    ) -> list[Decision]:
        """
        :param scene: One version of a task.
        :param outcome: What a single goal says.
        :param because: What is behind it.
        :return: Its decisions on the scored kitchens.
        """
        states = scene.task.end_states
        verdicts = outcome.verdicts.get("is_done", [None] * len(states))
        wrong = outcome.error or outcome.problems.get("is_done", "")
        said = {
            state.name: (verdict, because if verdict is not None else wrong)
            for state, verdict in zip(states, verdicts, strict=False)
        }
        return scene.conclude(said=said)


@dataclass(kw_only=True)
class GoalReadBack(Written):
    """
    One goal, written after the answers, read back in words and corrected once.
    """

    def decide(self, *, scene: Scene) -> list[Decision]:
        asked = scene.ask_person()
        told = f"{scene.introduction}\n{scene.dialogue.tell(picked=asked)}"
        goals, outcome = self.write(
            scene=scene,
            label=scene.label(words=f"{self.language} goal"),
            prompt=Prompt.WRITE_GOAL,
            question=told,
        )
        goals, outcome = self.write(
            scene=scene,
            label=scene.label(words=f"{self.language} goal read back"),
            prompt=Prompt.READ_BACK,
            question=f"{told}\nYOUR GOAL\n```python\n{goals.code}\n```\n\n"
            + self.read_back(scene=scene, goals=goals, outcome=outcome, asked=asked),
        )
        return self.verdicts_of_one(
            scene=scene, outcome=outcome, because=f"The goal: {goals.code}"
        )

    def read_back(
        self,
        *,
        scene: Scene,
        goals: WrittenGoals,
        outcome: Outcome,
        asked: dict[int, bool],
    ) -> str:
        """
        :param scene: One version of a task.
        :param goals: The goal.
        :param outcome: What it says of every kitchen.
        :param asked: The practice kitchens the person was asked about.
        :return: The goal in plain words, with kitchens it accepts and refuses.
        """
        if self.language is Language.EQL:
            words = outcome.sentences.get(
                "is_done", outcome.error or "It does not run."
            )
        else:
            words = scene.ledger.ask(
                label=scene.label(words="Python explained"),
                prompts=(Prompt.RELATIONS, Prompt.EXPLAIN),
                question=f"```python\n{goals.code}\n```",
            )
        said = outcome.verdicts.get("is_done", [])[len(scene.task.end_states) :]
        parts = [f"IT IN PLAIN WORDS\n{words}\n"]
        for verdict, title in ((True, "ACCEPTS"), (False, "REFUSES")):
            among = [number for number, one in enumerate(said, 1) if one is verdict]
            drawn = scene.draw_unasked(among=among, asked=asked, most=2, words=title)
            shown = scene.show(numbers=drawn) or "none of those that are left"
            parts.append(f"PRACTICE KITCHENS IT {title}\n\n{shown}\n")
        return "\n".join(parts)


@dataclass(kw_only=True)
class ManyMeanings(Written):
    """
    Many possible goals, written before any question; a program strikes out those that
    contradict an answer, and the majority of the rest decides.
    """

    asks_itself: bool
    """
    Whether the program also chooses the questions, instead of using the shared ones.
    """

    def decide(self, *, scene: Scene) -> list[Decision]:
        goals, outcome = self.write(
            scene=scene,
            label=scene.label(words=f"{self.language} meanings", is_shared=True),
            prompt=Prompt.MEANINGS_GOALS,
            question=scene.introduction,
            shares=2,
        )
        states = scene.task.end_states
        meanings = {
            name: said
            for name, said in outcome.verdicts.items()
            if None not in said[: len(states)]
        }
        practice = {name: said[len(states) :] for name, said in meanings.items()}
        asked = self.choose(scene=scene, practice=practice)
        wrong = {
            name: sum(
                said[number - 1] is not None and said[number - 1] is not right
                for number, right in asked.items()
            )
            for name, said in practice.items()
        }
        fewest = min(wrong.values(), default=0)
        left = [name for name, errors in wrong.items() if errors == fewest]
        said = {}
        for index, state in enumerate(states):
            votes = [meanings[name][index] for name in left]
            verdict = sum(votes) * 2 > len(votes) if votes else None
            every = [one[index] for one in meanings.values()]
            said[state.name] = (
                verdict,
                f"{sum(votes)} of the {len(votes)} meanings left call it done; "
                f"{sum(every)} of all {len(every)}; asked {asked}; "
                f"left {left}, each contradicting {fewest} answers. {outcome.error}",
            )
        return scene.conclude(said=said)

    def choose(
        self, *, scene: Scene, practice: dict[str, list[bool | None]]
    ) -> dict[int, bool]:
        """
        :param scene: One version of a task.
        :param practice: By meaning, what it says of each practice kitchen.
        :return: By practice kitchen, what the person said.
        """
        if not self.asks_itself:
            return scene.ask_person()
        asked: dict[int, bool] = {}
        for _ in range(scene.dialogue.questions):
            left = [
                said
                for said in practice.values()
                if all(
                    said[number - 1] in (None, right) for number, right in asked.items()
                )
            ]
            uneven = {
                number: abs(
                    sum(said[number - 1] is True for said in left)
                    - sum(said[number - 1] is False for said in left)
                )
                for number in range(1, len(scene.pool) + 1)
                if number not in asked
            }
            divided = [
                number
                for number in uneven
                if len({said[number - 1] for said in left} - {None}) == 2
            ]
            among = divided or list(uneven)
            number = min(among, key=lambda one: (uneven[one], one))
            asked[number] = scene.pool[number - 1].accepted
        return asked


@dataclass(kw_only=True)
class ToldGoal(Written):
    """
    A goal written by a model that is told the hidden check: only tests whether the
    facts and the language are enough.
    """

    def decide(self, *, scene: Scene) -> list[Decision]:
        wish = scene.drawn.drawn[scene.variant]
        sources = {
            change.words: change.source for change in every_change(scene.task.check)
        }
        besides = (
            f"Besides, the person wants this: {wish.words}."
            if wish.kind in (WishKind.ADDED, WishKind.FREE)
            else ""
        )
        names = ", ".join(f"{name} = {word}" for name, word in scene.task.names.items())
        check = (
            sources[wish.words] if wish.kind == WishKind.NUMBER else scene.task.check
        )
        told = (
            Prompt.TOLD.text.replace("{names}", names)
            .replace("{check}", check)
            .replace("{besides}", besides)
        )
        goals, outcome = self.write(
            scene=scene,
            label=scene.label(words=f"{self.language} told"),
            prompt=Prompt.WRITE_GOAL,
            question=f"{scene.introduction}\nTHE ORDER IN FULL\n{scene.task.instruction}\n\n{told}",
        )
        return self.verdicts_of_one(
            scene=scene, outcome=outcome, because=f"The goal: {goals.code}"
        )


@dataclass(kw_only=True)
class KnowsTheLot(Method):
    """
    The yardstick: a program that knows the published check and every wish the lot could
    have drawn, but not which one it drew.
    """

    hears_answers: bool
    """
    Whether it hears the answers to the shared questions.
    """

    def decide(self, *, scene: Scene) -> list[Decision]:
        states = scene.task.end_states
        asked = scene.ask_person() if self.hears_answers else {}
        heard = {scene.pool[number - 1].name: right for number, right in asked.items()}
        judge = LotJudge(
            people=scene.drawn.wishes_for(variant=scene.variant),
            mishaps=frozenset(
                state.name for state in states if state.situation.mishaps()
            ),
        )
        verdicts = judge.decide(
            heard=heard, counted=frozenset(state.name for state in states)
        )
        possible = sum(chance > 0 for chance in judge.chances(heard=heard))
        because = f"{possible} of {len(judge.people)} wishes fit the answers {heard}"
        return scene.conclude(
            said={name: (verdict, because) for name, verdict in verdicts.items()}
        )


# %% all methods


class Solution(StrEnum):
    """
    The names of the methods in the plan and the results.
    """

    JUDGE = "judge-asked"
    LIST = "list-asked"
    PYTHON = "python-asked"
    EQL = "eql-asked"
    PYTHON_MEANINGS = "python-meanings-asked"
    EQL_MEANINGS = "eql-meanings-asked"
    PYTHON_MEANINGS_CHOOSE = "python-meanings-choose"
    EQL_MEANINGS_CHOOSE = "eql-meanings-choose"
    PYTHON_TOLD = "python-told"
    EQL_TOLD = "eql-told"
    KNOWS_ASKED = "knows-the-lot-asked"
    KNOWS = "knows-the-lot"

    @property
    def method(self) -> Method:
        """
        :return: The method of this name.
        """
        python, eql = Language.PYTHON, Language.EQL
        return {
            Solution.JUDGE: JudgeWithNote(),
            Solution.LIST: JudgeWithMeanings(),
            Solution.PYTHON: GoalReadBack(language=python),
            Solution.EQL: GoalReadBack(language=eql),
            Solution.PYTHON_MEANINGS: ManyMeanings(language=python, asks_itself=False),
            Solution.EQL_MEANINGS: ManyMeanings(language=eql, asks_itself=False),
            Solution.PYTHON_MEANINGS_CHOOSE: ManyMeanings(
                language=python, asks_itself=True
            ),
            Solution.EQL_MEANINGS_CHOOSE: ManyMeanings(language=eql, asks_itself=True),
            Solution.PYTHON_TOLD: ToldGoal(language=python),
            Solution.EQL_TOLD: ToldGoal(language=eql),
            Solution.KNOWS_ASKED: KnowsTheLot(hears_answers=True),
            Solution.KNOWS: KnowsTheLot(hears_answers=False),
        }[self]
