"""
Checks how much of the gain from questions comes from practice kitchens made the same
way as scored ones.

python overlap.py <decisions.json.gz> <answers.jsonl.gz> <states> <practice states>
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from statistics import mean

from language_model import LanguageModel
from questions import Dialogue
from score import balanced_error, name_of
from situation import TaskStates


def read_picked(
    *, answers: list[dict], states: TaskStates, practice: TaskStates
) -> set[str]:
    """
    :param answers: All answers of the language model.
    :param states: The end states that were scored.
    :param practice: The practice kitchens.
    :return: How the practice kitchens it asked about were made.
    """
    nobody = LanguageModel(client="", name="", folder=Path())
    pool = Dialogue(model=nobody, task=states, practice=practice).pool()
    turns = [
        row for row in answers if row["label"].startswith(f"{states.task} question")
    ]
    numbers = [int(re.findall(r"ASK: (\d+)", row["text"])[-1]) for row in turns]
    return {pool[number - 1].name for number in numbers}


def made_alike(picked: set[str]) -> set[str]:
    """
    :param picked: How the practice kitchens somebody asked about were made.
    :return: These and the end states made by the very same steps.
    """
    twins = {"all steps", "all steps, drawn again"}
    return picked | twins if picked & twins else picked


def main() -> None:
    """
    Prints the errors with and without the scored states that were made like an answered
    one.
    """
    decisions = json.loads(gzip.decompress(Path(sys.argv[1]).read_bytes()))
    lines = gzip.decompress(Path(sys.argv[2]).read_bytes()).decode().splitlines()
    answers = [json.loads(line) for line in lines]
    picked, same, both = {}, 0, 0
    for path in sorted(Path(sys.argv[3]).glob("*.json")):
        states = TaskStates.load(path)
        practice = TaskStates.load(Path(sys.argv[4]) / f"{states.task}_2.json")
        picked[states.task] = read_picked(
            answers=answers, states=states, practice=practice
        )
        scored = {state.name: state.accepted for state in states.end_states}
        pairs = [
            (scored[state.name], state.accepted)
            for state in practice.end_states
            if state.name in scored
        ]
        both += len(pairs)
        same += sum(mine == theirs for mine, theirs in pairs)
    print(f"made the same way and same verdict: {same} of {both}")
    groups: dict[str, list[dict]] = {}
    for decision in decisions:
        groups.setdefault(name_of(decision["condition"]), []).append(decision)
    for name, group in groups.items():
        rest = [
            row for row in group if row["state"] not in made_alike(picked[row["task"]])
        ]
        everything, without = (
            mean(balanced_error(rows).values()) for rows in (group, rest)
        )
        print(
            f"{name}: error {everything:.0%}, without states made like an answered one {without:.0%}"
        )


if __name__ == "__main__":
    main()
