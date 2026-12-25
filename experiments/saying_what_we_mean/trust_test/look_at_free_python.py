"""
Counts how many Python checks can be read that a language model wrote in the first
check, where nobody had given it relations to use: it went through the recorded facts as
it liked.

python look_at_free_python.py ../results > free_python.json
"""

from __future__ import annotations

import gzip
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

import krrood.ontomatic  # noqa: E402, F401  (EQL does not load without it)
from checks import allowed_builtins  # noqa: E402
from look_at_goals import Outcome  # noqa: E402
from read_free_python import read_free_python  # noqa: E402
from situation import TaskStates  # noqa: E402


def written_checks(*, results: Path) -> list[tuple[str, str]]:
    """
    :param results: The folder with the answers of the first check.
    :return: Every different check with the name of its task.
    """
    found: dict[tuple[str, str], None] = {}
    for name in ("answers_published", "answers_changed"):
        with gzip.open(results / f"{name}.jsonl.gz", "rt") as lines:
            for line in lines:
                answer = json.loads(line)
                blocks = re.findall(
                    r"```(?:python)?\n(.*?)```", answer["text"], flags=re.DOTALL
                )
                if blocks and "def is_done(start" in blocks[-1]:
                    found[(answer["label"].split()[0], blocks[-1])] = None
    return list(found)


def outcome_of(*, code: str, states: TaskStates) -> tuple[Outcome, str]:
    """
    :param code: A check.
    :param states: The kitchens of its task.
    :return: What became of it, with the reason if it was not read.
    """
    ends = [end.situation for end in states.end_states]
    space = {"__builtins__": allowed_builtins(), "math": math}
    try:
        exec(compile(code, "check", "exec"), space)
        verdicts = [bool(space["is_done"](states.start, end)) for end in ends]
    except Exception as reason:
        return Outcome.DOES_NOT_RUN, f"{type(reason).__name__}: {reason}"
    try:
        condition = read_free_python(code=code, start=states.start, seen=ends)
        read = [condition.holds_in(situation=end) for end in ends]
    except Exception as reason:
        return Outcome.NOT_READ, f"{type(reason).__name__}: {reason}".splitlines()[0]
    return (Outcome.READ_RIGHTLY if read == verdicts else Outcome.READ_WRONGLY), ""


def main() -> None:
    """
    Reads every check and writes the counts.
    """
    results = Path(sys.argv[1])
    outcomes: Counter = Counter()
    reasons: Counter = Counter()
    for task, code in written_checks(results=results):
        states = TaskStates.load(results / "states" / f"{task}_1.json")
        outcome, reason = outcome_of(code=code, states=states)
        outcomes[outcome] += 1
        if reason:
            reasons[reason] += 1
    print(
        json.dumps(
            {
                "checks": outcomes.total(),
                "outcomes": dict(outcomes.most_common()),
                "reasons": dict(reasons.most_common()),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
