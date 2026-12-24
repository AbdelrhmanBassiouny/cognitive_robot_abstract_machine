"""
The check for room: how far the simplest solutions stay below the best possible, on ten
tasks.

python room_check.py <folder of states> <folder of answers> <client> <model> <repeats>
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from itertools import product
from pathlib import Path

from checks import PythonCheck
from language_model import LanguageModel
from questions import Dialogue
from situation import EndState, TaskStates

# %% conditions


class Wording(StrEnum):
    """
    What the method is told of the order.
    """

    INSTRUCTION = "the benchmark's instruction"
    TITLE = "only the task's title"
    TOLD = "instruction and the hidden check itself"


class Form(StrEnum):
    """
    How the goal is written down.
    """

    NONE = "no goal, the model judges each end state"
    PYTHON = "a Python check"


@dataclass(kw_only=True, frozen=True)
class Condition:
    """
    One way to solve the problem.
    """

    form: Form
    """
    How the goal is written down.
    """

    wording: Wording
    """
    What it is told of the order.
    """

    warned: bool
    """
    Whether it is asked, in one plain sentence, to say what it is unsure about.
    """

    asked: bool = False
    """
    Whether the person answered three questions before.
    """

    @property
    def mark(self) -> str:
        """
        :return: What a question's label gets if questions were answered before.
        """
        return " asked" if self.asked else ""

    @property
    def sentence(self) -> str:
        """
        :return: The plain sentence, or nothing.
        """
        return " First say what you are unsure about." if self.warned else ""

    @property
    def instructions(self) -> str:
        """
        :return: What the model is told once.
        """
        folder = Path(__file__).with_name("prompts")
        own = "judge.md" if self.form is Form.NONE else "python_check.md"
        asked = (folder / own).read_text().replace("{sentence}", self.sentence)
        return (folder / "shared.md").read_text() + "\n" + asked

    @classmethod
    def all(cls) -> list[Condition]:
        """
        :return: Every condition of the check for room.
        """
        conditions = [
            cls(form=form, wording=wording, warned=warned)
            for form, wording, warned in product(
                Form, (Wording.INSTRUCTION, Wording.TITLE), (False, True)
            )
        ]
        return [*conditions, cls(form=Form.PYTHON, wording=Wording.TOLD, warned=False)]

    @classmethod
    def short(cls) -> list[Condition]:
        """
        :return: The conditions put to the changed checks.
        """
        title = Wording.TITLE
        return [
            cls(form=Form.NONE, wording=title, warned=False),
            cls(form=Form.NONE, wording=title, warned=True),
            cls(form=Form.NONE, wording=title, warned=False, asked=True),
            cls(form=Form.PYTHON, wording=title, warned=False),
            cls(form=Form.PYTHON, wording=title, warned=False, asked=True),
            cls(form=Form.PYTHON, wording=Wording.TOLD, warned=False),
        ]


@dataclass(kw_only=True)
class Decision:
    """
    What one condition said of one end state.
    """

    task: str
    """
    The task.
    """

    condition: Condition
    """
    The condition.
    """

    repeat: int
    """
    Which repeat.
    """

    state: str
    """
    The end state's name.
    """

    kind: str
    """
    The group it was made for.
    """

    mishaps: list[str]
    """
    What the fixed rule finds wrong with it.
    """

    accepted: bool
    """
    What the benchmark's check says.
    """

    verdict: bool | None
    """
    What the condition says, None where it gave no usable answer.
    """


# %% asking


@dataclass(kw_only=True)
class RoomCheck:
    """
    Puts every condition to every task.
    """

    tasks: list[TaskStates]
    """
    The tasks with their end states.
    """

    model: LanguageModel
    """
    The language model.
    """

    repeats: int
    """
    How often each check is written anew.
    """

    conditions: list[Condition] = field(default_factory=Condition.all)
    """
    What to compare.
    """

    practice: dict[str, TaskStates] = field(default_factory=dict)
    """
    By task, end states of another kitchen to ask about.
    """

    answers: dict[str, str] = field(default_factory=dict)
    """
    By task, what was asked and answered beforehand.
    """

    workers: int = 8
    """
    How many questions to ask at once.
    """

    def run(self) -> list[Decision]:
        """
        :return: Every decision.
        """
        jobs = []
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            asking = [task for task in self.tasks if task.task in self.practice]
            held = pool.map(self._ask_, asking)
            self.answers = {
                task.task: text for task, text in zip(asking, held, strict=True)
            }
            for task, condition, repeat in product(
                self.tasks, self.conditions, range(self.repeats)
            ):
                if condition.form is Form.PYTHON:
                    jobs.append(
                        pool.submit(self._write_check_, task, condition, repeat)
                    )
                elif repeat == 0:
                    jobs += [
                        pool.submit(self._judge_, task, condition, state)
                        for state in task.end_states
                    ]
        return [decision for job in jobs for decision in job.result()]

    def _ask_(self, task: TaskStates) -> str:
        """
        :param task: The task.
        :return: What the person was asked, knowing only the title, and what they said.
        """
        dialogue = Dialogue(
            model=self.model, task=task, practice=self.practice[task.task]
        )
        return dialogue.hold(order=task.title)

    def _introduce_(self, task: TaskStates, condition: Condition) -> str:
        """
        :param task: The task.
        :param condition: The condition.
        :return: The order and the kitchen at the start.
        """
        title = condition.wording is Wording.TITLE
        order = task.title if title else task.instruction
        text = f"THE ORDER\n{order}\n\n"
        if condition.wording is Wording.TOLD:
            told = Path(__file__).with_name("prompts") / "told_check.md"
            names = ", ".join(f"{name} = {word}" for name, word in task.names.items())
            text += (
                told.read_text()
                .replace("{names}", names)
                .replace("{check}", task.check)
                + "\n"
            )
        text += f"THE KITCHEN AT THE START\n{task.start.describe()}\n"
        if condition.asked:
            text += "\n" + self.answers[task.task]
        return text

    def _judge_(
        self, task: TaskStates, condition: Condition, state: EndState
    ) -> list[Decision]:
        """
        :param task: The task.
        :param condition: The condition.
        :param state: The end state to judge.
        :return: The decision.
        """
        question = self._introduce_(task, condition)
        question += f"\nTHE KITCHEN NOW\n{state.situation.describe()}\n"
        answer = self.model.ask(
            label=f"{task.task} {condition.form} {condition.wording} {condition.warned} 0{condition.mark}",
            instructions=condition.instructions,
            question=question,
        )
        found = re.findall(r"VERDICT: (done|not done)", answer.text)
        verdict = found[-1] == "done" if found else None
        return [self._decision_(task, condition, 0, state, verdict)]

    def _write_check_(
        self, task: TaskStates, condition: Condition, repeat: int
    ) -> list[Decision]:
        """
        :param task: The task.
        :param condition: The condition.
        :param repeat: Which repeat.
        :return: The check's decision on every end state.
        """
        answer = self.model.ask(
            label=f"{task.task} {condition.form} {condition.wording} {condition.warned} {repeat}{condition.mark}",
            instructions=condition.instructions,
            question=self._introduce_(task, condition),
        )
        verdicts = PythonCheck.from_answer(answer.text).decide(
            start=task.start, ends=[state.situation for state in task.end_states]
        )
        return [
            self._decision_(task, condition, repeat, state, verdict)
            for state, verdict in zip(task.end_states, verdicts, strict=True)
        ]

    @staticmethod
    def _decision_(
        task: TaskStates,
        condition: Condition,
        repeat: int,
        state: EndState,
        verdict: bool | None,
    ) -> Decision:
        """
        :param task: The task.
        :param condition: The condition.
        :param repeat: Which repeat.
        :param state: The end state.
        :param verdict: What the condition says of it.
        :return: The record of it.
        """
        return Decision(
            task=task.task,
            condition=condition,
            repeat=repeat,
            state=state.name,
            kind=state.kind,
            mishaps=state.situation.mishaps(),
            accepted=state.accepted,
            verdict=verdict,
        )


if __name__ == "__main__":
    states, answers = Path(sys.argv[1]), Path(sys.argv[2])
    check = RoomCheck(
        tasks=[TaskStates.load(path) for path in sorted(states.glob("*.json"))],
        model=LanguageModel(client=sys.argv[3], name=sys.argv[4], folder=answers),
        repeats=int(sys.argv[5]),
    )
    if len(sys.argv) > 6:
        loaded = [TaskStates.load(path) for path in Path(sys.argv[6]).glob("*.json")]
        check.practice = {task.task: task for task in loaded}
        check.conditions = Condition.short()
    decisions = check.run()
    saved = json.dumps([asdict(decision) for decision in decisions]) + "\n"
    answers.with_suffix(".json.gz").write_bytes(gzip.compress(saved.encode()))
    print(len(decisions), "decisions")
