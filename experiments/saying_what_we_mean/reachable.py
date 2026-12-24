"""
Computes how few errors anyone could make who knows the rules by which the hidden checks
were changed, but not which change was drawn.

python reachable.py decide <task> <states> <practice states> <folder of verdicts>

python reachable.py score <decisions.json.gz> <answers.jsonl.gz> <changed states>
<changed practice states> <folder of verdicts>

The first needs the simulator, the second does not.
"""

from __future__ import annotations

import gzip
import json
import sys
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from statistics import mean

from hidden_changes import ChangeKind
from overlap import made_alike, read_picked
from score import balanced_error, name_of
from situation import TaskStates

# %% what every possible person would say


@dataclass(kw_only=True, frozen=True)
class PossiblePerson:
    """
    One change that could have been drawn, and what it says of every kitchen.
    """

    kind: str
    """
    The kind of the change.
    """

    words: str
    """
    The change in words.
    """

    scored: dict[str, bool]
    """
    What it says of each scored end state.
    """

    practice: dict[str, bool]
    """
    What it says of each practice kitchen.
    """


@dataclass(kw_only=True)
class KnowingJudge:
    """
    Decides as well as the answers allow, knowing every change that could have been
    drawn.
    """

    people: list[PossiblePerson]
    """
    The changes that could have been drawn.
    """

    mishaps: frozenset[str]
    """
    The scored end states with a mishap, which do not count where they are accepted.
    """

    def chances(self, *, heard: dict[str, bool]) -> list[float]:
        """
        :param heard: By practice kitchen, what the person answered.
        :return: For each possible change its chance, as the lot draws them: first the
            kind, then the change.
        """
        kinds = [person.kind for person in self.people]
        drawn = [1 / kinds.count(kind) / len(set(kinds)) for kind in kinds]
        agreeing = [
            chance * all(person.practice[name] is said for name, said in heard.items())
            for person, chance in zip(self.people, drawn, strict=True)
        ]
        return [chance / sum(agreeing) for chance in agreeing]

    def decide(
        self, *, heard: dict[str, bool], counted: frozenset[str]
    ) -> dict[str, bool]:
        """
        :param heard: By practice kitchen, what the person answered.
        :param counted: The end states that are scored.
        :return: For each of them the verdict with the smaller expected balanced error.
        """
        costs = {
            (name, verdict): 0.0 for name, verdict in product(counted, (True, False))
        }
        for person, chance in zip(self.people, self.chances(heard=heard), strict=True):
            groups = [
                [
                    name
                    for name in counted
                    if person.scored[name] is accepted
                    and not (accepted and name in self.mishaps)
                ]
                for accepted in (True, False)
            ]
            filled = [group for group in groups if group]
            for group, name in ((group, name) for group in filled for name in group):
                wrong = not person.scored[name]
                costs[name, wrong] += chance / len(group) / len(filled)
        return {name: costs[name, True] < costs[name, False] for name in counted}


# %% the two commands


def decide_every_change(
    *, task: str, states: Path, practice: Path, target: Path
) -> None:
    """
    Saves what every change that could have been drawn says of every kitchen.

    :param task: The task.
    :param states: The folder of the end states that are scored.
    :param practice: The folder of the practice kitchens.
    :param target: Where to save.
    """
    from change_checks import SecondLook, fitting_changes

    scored = SecondLook(states=TaskStates.load(states / f"{task}_1.json"))
    changes = fitting_changes(look=scored)
    other = SecondLook(states=TaskStates.load(practice / f"{task}_2.json"))
    said = [
        [
            dict(
                zip([state.name for state in look.states.end_states], row, strict=True)
            )
            for row in look.decide(changes)
        ]
        for look in (scored, other)
    ]
    people = [
        PossiblePerson(
            kind=change.kind, words=change.words, scored=here, practice=there
        )
        for change, here, there in zip(changes, *said, strict=True)
    ]
    target.mkdir(parents=True, exist_ok=True)
    saved = json.dumps([asdict(person) for person in people], indent=1)
    (target / f"{task}.json").write_text(saved + "\n")


def score_every_method(
    *, decisions: list[dict], answers: list[dict], folders: list[Path]
) -> None:
    """
    Prints every method's error beside the smallest one anybody could expect.

    :param decisions: All decisions.
    :param answers: All answers of the language model.
    :param folders: The changed states, the changed practice states and the verdicts.
    """
    errors: dict[str, dict[str, float]] = {}
    kinds: dict[str, str] = {}
    for path in sorted(folders[0].glob("*.json")):
        states = TaskStates.load(path)
        practice = TaskStates.load(folders[1] / f"{states.task}_2.json")
        saved = json.loads((folders[2] / f"{states.task}.json").read_text())
        people = [PossiblePerson(**person) for person in saved]
        picked = read_picked(answers=answers, states=states, practice=practice)
        truth = {state.name: state.accepted for state in states.end_states}
        drawn = [person for person in people if person.scored == truth]
        kinds[states.task] = drawn[0].kind
        counted = frozenset(truth) - made_alike(picked)
        mishaps = {s.name: s.situation.mishaps() for s in states.end_states}
        judge = KnowingJudge(
            people=people,
            mishaps=frozenset(name for name, found in mishaps.items() if found),
        )
        heard = {s.name: s.accepted for s in practice.end_states if s.name in picked}
        rows = [
            row
            for row in decisions
            if row["task"] == states.task and row["state"] in counted
        ]
        for label, answer in (
            ("knows the rules", {}),
            ("knows the rules, the same 3 answers", heard),
        ):
            for name, verdict in judge.decide(heard=answer, counted=counted).items():
                rows.append(
                    {
                        "label": label,
                        "task": states.task,
                        "accepted": truth[name],
                        "mishaps": mishaps[name],
                        "verdict": verdict,
                    }
                )
        labels = [row.get("label") or name_of(row["condition"]) for row in rows]
        for label in dict.fromkeys(labels):
            own = [
                row for row, other in zip(rows, labels, strict=True) if other == label
            ]
            errors.setdefault(label, {}).update(balanced_error(own))
    main = [task for task, kind in kinds.items() if kind != ChangeKind.DROPPED]
    print("| method | all ten tasks | without 'one part does not matter' |")
    print("| --- | --- | --- |")
    for label, by_task in errors.items():
        some = mean(by_task[task] for task in main)
        print(f"| {label} | {mean(by_task.values()):.0%} | {some:.0%} |")
    print("\nBy task:")
    for label, by_task in errors.items():
        print(label, {task: round(error, 2) for task, error in by_task.items()})


if __name__ == "__main__":
    command, *arguments = sys.argv[1:]
    if command == "decide":
        decide_every_change(
            task=arguments[0],
            states=Path(arguments[1]),
            practice=Path(arguments[2]),
            target=Path(arguments[3]),
        )
    else:
        lines = gzip.decompress(Path(arguments[1]).read_bytes()).decode().splitlines()
        score_every_method(
            decisions=json.loads(gzip.decompress(Path(arguments[0]).read_bytes())),
            answers=[json.loads(line) for line in lines],
            folders=[Path(folder) for folder in arguments[2:]],
        )
