"""
Tests of the count of the check for room.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from count import Points, Requirement, SavedRuns, SolutionName

# %% a folder of runs


@pytest.fixture
def saved_runs(tmp_path: Path) -> SavedRuns:
    """
    :return: Notes that solved three of four failures and a model without memory that
        solved none and called a person each time.
    """
    for solution, outcomes in (
        (SolutionName.NOTES, [Points.SOLVED] * 3 + [Points.BROKEN]),
        (SolutionName.WITHOUT_MEMORY, [Points.CALLED] * 4),
    ):
        folder = tmp_path / f"{solution}_3_1"
        folder.mkdir()
        files = {"decisions": {"path": "decisions.jsonl"}}
        run = {"solution": solution, "case": "workshop_3", "files": files}
        (folder / "run.json").write_text(json.dumps(run))
        decisions = [
            {"entry": "exam", "after": 300, "number": number, "outcome": outcome.name}
            for number, outcome in enumerate(outcomes)
        ] + [{"entry": "decision", "number": 0, "outcome": Points.BROKEN.name}]
        (folder / "decisions.jsonl").write_text(
            "".join(json.dumps(decision) + "\n" for decision in decisions)
        )
    runs = SavedRuns(folder=tmp_path)
    runs.read()
    return runs


# %% counting


def test_only_the_exam_is_counted(saved_runs: SavedRuns):
    assert saved_runs.average(after=300) == {
        SolutionName.NOTES: 50.0,
        SolutionName.WITHOUT_MEMORY: 0.0,
    }


@pytest.mark.parametrize(
    ("smallest_lead", "is_whole_range_above", "is_met"),
    [(50.0, False, True), (50.1, False, False), (0.0, True, False)],
)
def test_lead_is_held_against_the_requirement(
    saved_runs: SavedRuns,
    smallest_lead: float,
    is_whole_range_above: bool,
    is_met: bool,
):
    found = saved_runs.compare(
        requirement=Requirement(
            question="",
            better=SolutionName.NOTES,
            other=SolutionName.WITHOUT_MEMORY,
            smallest_lead=smallest_lead,
            is_whole_range_above=is_whole_range_above,
        )
    )
    assert (found["lead"], found["failures"], found["is_met"]) == (50.0, 4, is_met)
