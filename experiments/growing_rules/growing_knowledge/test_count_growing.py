"""
Tests of the counting of growing knowledge, with runs made up for it.
"""

from __future__ import annotations

import json

import pytest

from count import (
    CostRequirement,
    Found,
    Requirement,
    SavedRun,
    SavedRuns,
    SolutionName,
)
from reprice import PriceList

# %% runs made up for the tests


def make_faults(*, found: int, missed: int, place: str = "CUP DROPPED") -> list[dict]:
    """
    :param found: How many planted faults were found.
    :param missed: How many were not.
    :param place: Where the entries belong.
    :return: The stored decisions.
    """
    return [
        {
            "about": "fault",
            "decision": decision,
            "place": place,
            "fault": "never_applies",
            "style": "strict",
            "is_named_rightly": True,
        }
        for decision, number in (("found", found), ("missed", missed))
        for _ in range(number)
    ]


def make_run(
    *, solution: SolutionName, decisions: list[dict], size: int = 48, lot: int = 1
) -> SavedRun:
    """
    :param solution: The solution.
    :param decisions: The decisions.
    :param size: How many entries there are.
    :param lot: The lot.
    :return: A run as it would be read.
    """
    return SavedRun(
        solution=solution, lot_number=lot, size=size, dollars=1.0, decisions=decisions
    )


def make_runs(*runs: SavedRun, tmp_path) -> SavedRuns:
    """
    :param runs: The runs.
    :param tmp_path: An empty folder.
    :return: All of them together.
    """
    saved = SavedRuns(folder=tmp_path, number_of_redraws=200)
    saved.runs = list(runs)
    return saved


# %% the main measure


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (Found(found=12), 100.0),
        (Found(missed=12), 0.0),
        (Found(), 100.0),
        (Found(found=6, missed=6), pytest.approx(200 / 3)),
        (Found(found=12, false_alarms=24), 50.0),
    ],
)
def test_mark_falls_with_missed_faults_and_with_false_alarms(found, expected):
    assert found.mark == expected


def test_false_alarm_counts_at_the_place_of_its_entry():
    run = make_run(
        solution=SolutionName.NOTES,
        decisions=[
            *make_faults(found=1, missed=1),
            {"about": "false_alarm", "place": "DRAWER DROPPED"},
            {"about": "question", "place": "CUP DROPPED"},
        ],
    )
    assert run.count_places() == {
        (1, "CUP DROPPED"): Found(found=1, missed=1),
        (1, "DRAWER DROPPED"): Found(false_alarms=1),
    }


# %% leads


def compare(*, notes: dict[int, tuple[int, int]], tmp_path) -> dict:
    """
    :param notes: For each lot how many faults the notes found and missed.
    :param tmp_path: An empty folder.
    :return: The lead of rules that found everything over these notes.
    """
    saved = make_runs(
        *(
            make_run(
                solution=solution,
                lot=lot,
                decisions=make_faults(found=found, missed=missed),
            )
            for lot, numbers in notes.items()
            for solution, (found, missed) in (
                (SolutionName.RULES, (sum(numbers), 0)),
                (SolutionName.GUARDED_NOTES, numbers),
            )
        ),
        tmp_path=tmp_path,
    )
    requirement = Requirement(
        hypothesis="made up",
        better=SolutionName.RULES,
        other=SolutionName.GUARDED_NOTES,
        size=48,
    )
    return saved.compare(requirement=requirement)


def test_lead_that_is_there_in_every_lot_is_met(tmp_path):
    result = compare(notes={lot: (6, 6) for lot in range(1, 4)}, tmp_path=tmp_path)
    assert result["lead"] == pytest.approx(100 / 3, abs=0.05)
    assert result["is_met"]


def test_lead_from_one_place_alone_is_not_met(tmp_path):
    result = compare(notes={1: (0, 12), 2: (12, 0), 3: (12, 0)}, tmp_path=tmp_path)
    assert result["lead"] == 20.0
    assert result["range"][0] == 0.0
    assert not result["is_met"]


def test_one_solution_is_compared_with_itself_at_another_size(tmp_path):
    saved = make_runs(
        make_run(
            solution=SolutionName.GUARDED_NOTES,
            decisions=make_faults(found=12, missed=0),
        ),
        make_run(
            solution=SolutionName.GUARDED_NOTES,
            decisions=make_faults(found=0, missed=12),
            size=600,
        ),
        tmp_path=tmp_path,
    )
    requirement = Requirement(
        hypothesis="made up",
        better=SolutionName.GUARDED_NOTES,
        other=SolutionName.GUARDED_NOTES,
        size=48,
        other_size=600,
    )
    assert saved.compare(requirement=requirement)["lead"] == 100.0


# %% costs


def test_cost_of_one_new_entry_is_a_quarter_of_that_of_four(tmp_path):
    usage = {"input_tokens": 8, "output_tokens": 4, "dollars": 0.4, "seconds": 2}
    decisions = [
        {"about": "usage", "decision": step, **usage}
        for step in ("prepare", "check", "newcomer", "questions")
    ]
    saved = make_runs(
        make_run(solution=SolutionName.RULES, decisions=decisions), tmp_path=tmp_path
    )
    dollars = {
        step: numbers["dollars"]
        for step, numbers in saved.describe_usage(
            solution=SolutionName.RULES, size=48
        ).items()
    }
    assert dollars == {
        "preparation": 0.4,
        "first_check_with_preparation": 0.8,
        "one_new_entry": 0.1,
        "all_questions": 0.4,
    }


def test_ratio_of_costs_is_taken_at_the_largest_size(tmp_path):
    def make_usage(dollars: float) -> list[dict]:
        """
        :param dollars: What the questions cost.
        :return: The stored decision.
        """
        usage = {"input_tokens": 1, "output_tokens": 1, "seconds": 1}
        return [
            {"about": "usage", "decision": "questions", "dollars": dollars, **usage}
        ]

    saved = make_runs(
        *(
            make_run(solution=solution, size=size, decisions=make_usage(dollars))
            for solution, size, dollars in (
                (SolutionName.NOTES, 48, 9.0),
                (SolutionName.RULES, 48, 1.0),
                (SolutionName.NOTES, 600, 1.0),
                (SolutionName.RULES, 600, 0.5),
            )
        ),
        tmp_path=tmp_path,
    )
    requirement = CostRequirement(step="all_questions", other=SolutionName.RULES)
    result = saved.compare_costs(requirement=requirement)
    assert (result["ratio"], result["is_met"]) == (2.0, False)


def test_price_without_rereading_counts_every_token_that_is_read():
    prices = PriceList(name="made up", read=2.0, written=10.0)
    usage = {"input_tokens": 1_000_000, "output_tokens": 500_000, "dollars": 0.1}
    assert prices.find_price(usage=usage) == 7.0


def test_result_gives_the_mark_over_all_sizes_and_the_names_of_the_runs(tmp_path):
    names = ["rules__lot_1_size_600__1", "rules__lot_1_size_48__1"]
    for name, found in zip(names, (3, 1)):
        folder = tmp_path / name
        folder.mkdir()
        lines = make_faults(found=found, missed=2) + [
            {
                "about": "usage",
                "decision": "check",
                "input_tokens": 1,
                "output_tokens": 1,
                "dollars": 1.0,
                "seconds": 1.0,
            },
            {
                "about": "newcomer",
                "decision": [],
                "is_right": True,
                "false_alarms": 0,
            },
            *(
                {
                    "about": "question",
                    "decision": [],
                    "is_right": True,
                    "question_class": kind,
                }
                for kind in ("one failure", "described")
            ),
        ]
        (folder / "decisions.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in lines)
        )
        description = {
            "solution": "rules",
            "case": name.split("__")[1],
            "cost": 1.0,
            "files": {"decisions": {"path": "decisions.jsonl"}},
        }
        (folder / "run.json").write_text(json.dumps(description))
    result = SavedRuns(folder=tmp_path).count_everything(
        requirements=[], cost_requirements=[]
    )
    assert result["counted_runs"] == names
    assert result["faults_found"] == {
        SolutionName.RULES: round(Found(found=4, missed=4).mark, 1)
    }
