"""
A language model as a rival: it reads the same reports and may ask for the same tests.

    python language_model.py counted cup <model>
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import product
from pathlib import Path

from actions import Action, Probe, Repair, Report
from case_set import CaseSet
from case_tree import CaseTree
from cases import CaseDrawer, Source, Task
from methods import Method
from orders import Budget
from study import SetName, Study
from tune import results_folder

# %% words for the prompt


class Wording(StrEnum):
    """
    The two versions of the prompt.
    """

    PLAIN = "language model"
    WARNED = "language model, warned"

    @property
    def warning(self) -> str:
        """
        :return: The sentence it adds to the rules.
        """
        if self is Wording.PLAIN:
            return ""
        return " A wrong try can break the object for good, so be sure before you act."


def describe_cost(*, budget: Budget) -> str:
    """
    :param budget: The budget.
    :return: What a wrong try costs, in words.
    """
    minutes = budget.cost_of_wrong_try / 60
    if budget.cost_of_wrong_try >= budget.seconds:
        return (
            "A wrong try uses up all time that is left, so you have only one more try."
        )
    if minutes:
        return f"Each wrong try costs another {minutes:g} minutes, because a person has to put things in order again."
    return "A wrong try costs nothing but its own time."


@dataclass(kw_only=True, frozen=True)
class TaskWords:
    """
    A task in words.
    """

    task: str
    """
    What is to be done.
    """

    damage: str
    """
    What counts as damage.
    """

    plan: str
    """
    What one try consists of.
    """

    @classmethod
    def describe(cls, *, task: Task) -> TaskWords:
        """
        :param task: The task.
        :return: Its words.
        """
        if task is Task.CUP:
            return cls(
                task="Take a thin cup with a drink from the worktop and put it upright on one of two places of a tray.",
                damage="the cup is crushed, tips over, is dropped or spills",
                plan="look with the fixed camera, move above the cup, go down around it with open fingers (opening 85 mm, the cup is 68 mm wide), close the fingers with 8 N each, lift, carry it to place 1 of the tray, put it down, open the fingers, go home. The way down is broken off when the wrist feels 7 N. Heights: the worktop is at 0 mm, the tray at 8 mm, the cup is grasped with the fingertips 85 mm above its foot.",
            )
        return cls(
            task="Open a drawer by at least 20 cm, pulling at its bar handle. It has to stay open.",
            damage="the handle comes off",
            plan="look with the fixed camera, go forward around the handle with the fingers open by 45 mm (the handle is 16 mm thick), close the fingers with 40 N each, pull until the drawer is open or the pull reaches 30 N, open the fingers, go home, look again. The way forward is broken off when the wrist feels 15 N.",
        )


def format_report(*, report: Report) -> str:
    """
    :param report: The report of an action.
    :return: It as text.
    """
    action = Action.from_label(label=report.action)
    if action.test is not None:
        head = f"test {action.test}"
        ending = ""
    else:
        repairs = ", ".join(sorted(action.repairs)) or "no repair"
        head = f"try with {repairs}"
        ending = f"; it ended so: {report.symptom}; task done: {'yes' if report.solved else 'no'}"
    measured = ", ".join(
        f"{name}={value:.1f}" for name, value in report.measurements.items()
    )
    return f"- {head} ({report.seconds:.0f} s){ending}; measured: {measured}"


def make_instructions(*, task: Task, wording: Wording, budget: Budget) -> str:
    """
    :param task: The task.
    :param wording: The version of the prompt.
    :param budget: The budget it has to work within.
    :return: The language model's instructions.
    """
    words = TaskWords.describe(task=task)
    tree = CaseTree(
        case=CaseDrawer(task=task, seed=11, prefix="e").draw(sources=(), attempt=0)
    )
    before = CaseTree(case=tree.case)
    labels = [(Action(test=test).label,) for test in Probe.available(task=task)]
    normal = [before.look_up(sequence=label) for label in labels]
    normal.append(tree.look_up(sequence=tree.first))
    everything = Action(repairs=frozenset(Repair.available(task=task)))
    careful = CaseTree(case=tree.case).look_up(sequence=(everything.label,))
    normal.append(careful)
    return (
        Path(__file__)
        .with_name("language_model_prompt.md")
        .read_text()
        .format(
            task=words.task,
            damage=words.damage,
            plan=words.plan,
            warning=wording.warning,
            cost=describe_cost(budget=budget),
            sources="\n".join(
                f"- {source}: {source.meaning}" for source in Source.told(task=task)
            ),
            repairs="\n".join(
                f"- {repair}: {repair.meaning}"
                for repair in Repair.available(task=task)
            ),
            tests="\n".join(
                f"- {test}: {test.meaning}" for test in Probe.available(task=task)
            ),
            normal="\n".join(format_report(report=report) for report in normal),
        )
    )


# %% asking


@dataclass(kw_only=True)
class LanguageModelMethod(Method):
    """
    Asks a language model for every next action, giving it all reports so far.
    """

    instructions: str
    """
    What it is told once.
    """

    budget: Budget
    """
    The budget it works within.
    """

    model: str
    """
    The model asked for, by the name the command line client knows it under.
    """

    effort: str = "medium"
    """
    How much it thinks.
    """

    transcript: list[dict[str, object]] = field(default_factory=list)
    """
    Every question and answer.
    """

    named: dict[str, list[str]] = field(default_factory=dict)
    """
    By the name of a case, the sources it named last.
    """

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        reports = [tree.reports[tree.first]] + self.past_reports(
            tree=tree, labels=labels
        )
        question = "REPORTS SO FAR\n" + "\n".join(
            format_report(report=report) for report in reports
        )
        used = sum(
            report.seconds
            + (report.symptom is not None) * self.budget.cost_of_wrong_try
            for report in reports[1:]
        )
        question += f"\n\nTime used since the first try: {used:.0f} s of {self.budget.seconds:.0f} s. Choose the next action."
        for _ in range(3):
            answer = self.ask(question=question)
            action = self.parse(answer=answer["result"], tree=tree)
            self.transcript.append(
                {
                    "case": tree.case.identifier,
                    "question": question,
                    "answer": answer["result"],
                    "output_tokens": answer["usage"]["output_tokens"],
                    "understood": action is not None,
                }
            )
            if action is not None:
                return action
        return Action()

    def ask(self, *, question: str) -> dict[str, object]:
        """
        :param question: What to ask.
        :return: The reply of the command line client.
        """
        command = [
            "claude",
            "-p",
            "--model",
            self.model,
            "--effort",
            self.effort,
            "--safe-mode",
            "--strict-mcp-config",
            "--tools",
            "",
            "--no-session-persistence",
            "--output-format",
            "json",
            "--system-prompt",
            self.instructions,
        ]
        with tempfile.TemporaryDirectory() as folder:
            for attempt in range(8):
                done = subprocess.run(
                    command, input=question, capture_output=True, text=True, cwd=folder
                )
                if done.returncode == 0:
                    break
                time.sleep(15 * (attempt + 1))
        done.check_returncode()
        return json.loads(done.stdout)

    def parse(self, *, answer: str, tree: CaseTree) -> Action | None:
        """
        :param answer: What the model replied.
        :param tree: The case, to note what it named.
        :return: The action it chose, None if the reply cannot be understood.
        """
        start = answer.rfind('{"likely_sources"')
        end = answer.rfind("}")
        if start < 0 or end < start:
            return None
        chosen = json.loads(answer[start : end + 1])
        self.named[tree.case.identifier] = chosen["likely_sources"]
        task = tree.case.task
        if chosen["action"] == "stop":
            return Action()
        if chosen["action"] == "test":
            known = chosen["test"] in tuple(Probe.available(task=task))
            return Action(test=Probe(chosen["test"])) if known else None
        if not set(chosen["repairs"]) <= set(Repair.available(task=task)):
            return None
        return Action(repairs=frozenset(Repair(name) for name in chosen["repairs"]))


# %% running it on a set


def language_model_costs() -> list[float]:
    """
    :return: The costs of a wrong try, in seconds, that it is told of and judged at.
    """
    return [0.0, 600.0]


def run_language_model(*, study: Study, model: str, workers: int = 10) -> None:
    """
    Lets both versions work on every case of a study that was run before, once for each cost,
    and saves after each; what is saved already is not run again.

    :param study: The study.
    :param model: The model asked for.
    :param workers: How many cases to work on at once.
    """
    cases = CaseSet.load(path=study.cases_path)
    answers_path = results_folder() / f"{study.name}_language_model.json"
    transcripts_path = answers_path.with_name(f"{answers_path.stem}_transcript.json.gz")
    answers: dict[str, dict[str, dict[str, dict[str, list[str]]]]] = {}
    transcripts = {}
    if answers_path.exists():
        answers = json.loads(answers_path.read_text())
        transcripts = json.loads(gzip.decompress(transcripts_path.read_bytes()))
    for wording, cost in product(Wording, language_model_costs()):
        if wording in answers.get(f"{cost:.0f}", {}):
            continue
        budget = Budget(cost_of_wrong_try=cost)
        instructions = make_instructions(
            task=study.task, wording=wording, budget=budget
        )
        methods = {
            tree.case.identifier: LanguageModelMethod(
                instructions=instructions, budget=budget, model=model
            )
            for tree in cases.trees
        }
        with ThreadPoolExecutor(workers) as pool:
            done = pool.map(
                lambda tree, method: method.work(tree=tree, budget=method.budget),
                cases.trees,
                methods.values(),
            )
            made = {
                identifier: {
                    "actions": labels,
                    "named": method.named.get(identifier, []),
                }
                for (identifier, method), labels in zip(methods.items(), done)
            }
        answers.setdefault(f"{cost:.0f}", {})[wording] = made
        transcripts[f"{wording}, cost {cost:.0f} s"] = {
            "instructions": instructions,
            "turns": [
                turn for method in methods.values() for turn in method.transcript
            ],
        }
        cases.save(path=study.cases_path)
        answers_path.write_text(json.dumps(answers, indent=0))
        with gzip.GzipFile(transcripts_path, "w", mtime=0) as file:
            file.write(json.dumps(transcripts, indent=0).encode())
        print(study.name, wording, cost, "done", flush=True)


if __name__ == "__main__":
    run_language_model(
        study=Study(set_name=SetName(sys.argv[1]), task=Task(sys.argv[2])),
        model=sys.argv[3],
    )
