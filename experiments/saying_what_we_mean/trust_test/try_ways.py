"""
Tries the ways that need no language model on the questions of the practice tasks.

python try_ways.py ../second_check <solver program> > practice.json
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

from prepare_questions import PracticeTask, TaskQuestions  # noqa: E402
from trust_questions import QuestionMaker, WordsQuestion  # noqa: E402
from ways_to_answer import (  # noqa: E402
    EachRequirement,
    ReadAndSolve,
    TryOut,
    WayToAnswer,
)
from written import ExistingGoals  # noqa: E402
from written_goals import Language  # noqa: E402


def main() -> None:
    """
    Answers every question in every way and prints how often the answer is right.
    """
    goals = ExistingGoals(folder=Path(sys.argv[1]))
    outcomes: dict[str, Counter] = {}
    seconds: Counter = Counter()
    wrong: list[str] = []
    for task in PracticeTask:
        maker = QuestionMaker(goals=goals, task=task.value)
        # Only running a goal gives the same in EQL: the two versions decide alike.
        ways: dict[str, WayToAnswer] = {
            "Python, only run": TryOut(
                language=Language.PYTHON, recorded=maker.recorded
            )
        }
        for language in Language:
            ways[f"{language}, each requirement"] = EachRequirement(language=language)
            ways[f"{language}, read and solved"] = ReadAndSolve(
                language=language, command=(sys.argv[2],)
            )
        for label, question in TaskQuestions(maker=maker).made().items():
            if isinstance(question, WordsQuestion):
                continue
            kind = type(question).__name__
            for name, way in ways.items():
                begun = time.perf_counter()
                reply = way.answer(question=question, laws=maker.laws)
                seconds[name] += time.perf_counter() - begun
                outcome = "no answer"
                if reply is not None:
                    outcome = "right" if reply.is_right else "wrong"
                    if not reply.is_right:
                        wrong.append(f"{label} | {name} | {reply.said}")
                outcomes.setdefault(f"{kind} | {name}", Counter())[outcome] += 1
        print(task, file=sys.stderr, flush=True)
    print(
        json.dumps(
            {
                "outcomes": {name: outcomes[name] for name in sorted(outcomes)},
                "seconds": {name: round(spent, 1) for name, spent in seconds.items()},
                "wrong": wrong,
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
