"""
Tests of the counting of chained knowledge, with runs made up for it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from count import (
    CountedSize,
    DecisionsMeasure,
    FaultsMeasure,
    Found,
    Group,
    Requirement,
    SavedRun,
    SavedRuns,
    SolutionName,
)
from decision_lines import (
    AlarmLine,
    CaseLine,
    DecisionLine,
    FaultLine,
    FaultOutcome,
    NewcomerLine,
    NewcomerOutcome,
    UsageLine,
    WritingLine,
    WritingOutcome,
)

# %% runs made up for the tests


def make_faults(*, found: dict[int, int], planted: int = 8) -> list[DecisionLine]:
    """
    :param found: How many faults of each depth were found.
    :param planted: How many there are of each depth.
    :return: The lines about them.
    """
    return [
        FaultLine(
            decision=FaultOutcome.FOUND if place < number else FaultOutcome.MISSED,
            because="made up",
            fault="covered",
            depth=depth,
            entries=[100 * place + step for step in range(depth)],
            is_whole_chain_named=place < number,
            is_kind_named=place < number,
            is_shown=False,
        )
        for depth, number in found.items()
        for place in range(planted)
    ]


def make_false_alarms(*, depth: int, number: int) -> list[DecisionLine]:
    """
    :param depth: At which depth they count.
    :param number: How many there are.
    :return: The lines about them.
    """
    line = AlarmLine(
        decision="false",
        because="made up",
        fault="covered",
        entries=list(range(depth)),
        is_false=True,
        depth=depth,
    )
    return [line] * number


def make_cases(*, right: int, number: int = 48) -> list[DecisionLine]:
    """
    :param right: How many failures got the right answer.
    :param number: How many there are; the last third lies near a limit.
    :return: The lines about them.
    """
    return [
        CaseLine(
            decision="SLOW" if place < right else "SQUEEZE",
            because="made up",
            case=place,
            right_answer="SLOW",
            depth=1 + place % 4,
            is_near_limit=place >= number * 2 // 3,
            works_in_simulation=place < right,
            is_shown=True,
        )
        for place in range(number)
    ]


def make_run(
    *,
    solution: SolutionName,
    lines: list[DecisionLine],
    size: int = CountedSize.LARGE,
    lot: int = 1,
) -> SavedRun:
    """
    :param solution: The solution.
    :param lines: What was decided.
    :param size: How many entries there are.
    :param lot: The lot.
    :return: A run as it would be read.
    """
    return SavedRun(
        solution=solution, lot_number=lot, size=size, dollars=1.0, lines=lines
    )


def make_runs(*runs: SavedRun, folder: Path) -> SavedRuns:
    """
    :param runs: The runs.
    :param folder: An empty folder.
    :return: All of them together.
    """
    saved = SavedRuns(folder=folder, number_of_redraws=200)
    saved.runs = list(runs)
    return saved


def compare_rules_with_notes(*, saved: SavedRuns, measure: FaultsMeasure) -> dict:
    """
    :param saved: Some runs.
    :param measure: What is measured.
    :return: The lead of the rules over the guarded notes.
    """
    return saved.compare(
        requirement=Requirement(
            hypothesis="made up",
            better=Group(solution=SolutionName.RULES, measure=measure),
            other=Group(solution=SolutionName.GUARDED_NOTES, measure=measure),
        )
    )


# %% the main measure


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (Found(found=32), 100.0),
        (Found(missed=32), 0.0),
        (Found(), 100.0),
        (Found(found=16, missed=16), pytest.approx(200 / 3)),
        (Found(found=32, false_alarms=64), 50.0),
    ],
)
def test_mark_falls_with_missed_faults_and_with_false_alarms(found, expected):
    assert found.mark == expected


def test_only_faults_and_false_alarms_of_one_depth_count_for_it():
    run = make_run(
        solution=SolutionName.NOTES,
        lines=[
            *make_faults(found={1: 8, 4: 2}),
            *make_false_alarms(depth=1, number=5),
            *make_false_alarms(depth=4, number=3),
        ],
    )
    assert run.add_up(depth=4) == Found(found=2, missed=6, false_alarms=3)
    assert run.add_up(depth=None) == Found(found=10, missed=6, false_alarms=8)


def test_alarm_that_is_true_anyway_counts_neither_way():
    [alarm] = make_false_alarms(depth=2, number=1)
    true_anyway = AlarmLine(**vars(alarm) | {"is_false": False})
    run = make_run(solution=SolutionName.NOTES, lines=[true_anyway])
    assert run.add_up(depth=None) == Found()


# %% leads


def test_clear_lead_in_every_lot_is_met(tmp_path):
    saved = make_runs(
        *(
            make_run(solution=solution, lines=make_faults(found={4: found}), lot=lot)
            for lot in (1, 2, 3)
            for solution, found in (
                (SolutionName.RULES, 8),
                (SolutionName.GUARDED_NOTES, 3),
            )
        ),
        folder=tmp_path,
    )
    result = compare_rules_with_notes(saved=saved, measure=FaultsMeasure(depth=4))
    behind = Found(found=9, missed=15).mark
    assert result["lead"] == round(100 - behind, 1)
    assert result["range"][0] > 0
    assert result["is_met"]


def test_lead_in_one_lot_only_is_not_met(tmp_path):
    saved = make_runs(
        *(
            make_run(solution=solution, lines=make_faults(found={4: found}), lot=lot)
            for lot, ahead in ((1, 8), (2, 1), (3, 1))
            for solution, found in (
                (SolutionName.RULES, ahead),
                (SolutionName.GUARDED_NOTES, 1),
            )
        ),
        folder=tmp_path,
    )
    result = compare_rules_with_notes(saved=saved, measure=FaultsMeasure(depth=4))
    assert result["lead"] > 10
    assert result["range"][0] <= 0
    assert not result["is_met"]


def test_hypothesis_without_runs_is_left_out(tmp_path):
    saved = make_runs(
        make_run(solution=SolutionName.RULES, lines=make_faults(found={4: 8})),
        folder=tmp_path,
    )
    assert compare_rules_with_notes(saved=saved, measure=FaultsMeasure(depth=4)) is None


def test_depths_of_one_solution_are_compared(tmp_path):
    lines = make_faults(found={1: 8, 4: 2})
    saved = make_runs(
        make_run(solution=SolutionName.GUARDED_NOTES, lines=lines), folder=tmp_path
    )
    [requirement] = [
        one
        for one in Requirement.list_all()
        if one.hypothesis == "depth-matters-for-notes"
    ]
    result = saved.compare(requirement=requirement)
    assert result["lead"] == round(100 - Found(found=2, missed=6).mark, 1)


def test_decisions_are_measured_by_their_share(tmp_path):
    saved = make_runs(
        make_run(solution=SolutionName.RULES, lines=make_cases(right=48)),
        make_run(solution=SolutionName.GUARDED_NOTES, lines=make_cases(right=36)),
        folder=tmp_path,
    )
    result = compare_rules_with_notes(saved=saved, measure=DecisionsMeasure())
    assert result["lead"] == 25.0


# %% the other hypotheses


@pytest.mark.parametrize(("wrong", "is_met"), [(4, True), (5, False)])
def test_spoiled_entries_are_weighed_against_faults_only_rules_find(
    wrong, is_met, tmp_path
):
    writing = [
        WritingLine(
            decision=WritingOutcome.WRONG, because="made up", entry=1, style="strict"
        )
    ] * wrong
    saved = make_runs(
        make_run(
            solution=SolutionName.RULES, lines=[*make_faults(found={4: 8}), *writing]
        ),
        make_run(solution=SolutionName.GUARDED_NOTES, lines=make_faults(found={4: 3})),
        folder=tmp_path,
    )
    result = saved.weigh_spoiled_entries()
    assert (result["faults_only_rules_find"], result["is_met"]) == (5, is_met)


@pytest.mark.parametrize(("seconds", "is_met"), [(60.0, True), (60.5, False)])
def test_one_slow_newcomer_is_enough_to_be_too_slow(seconds, is_met, tmp_path):
    lines = [
        NewcomerLine(
            decision=NewcomerOutcome.RIGHT,
            because="made up",
            entry=place,
            right_answer=NewcomerOutcome.RIGHT,
            depth=1,
            seconds=one,
            is_shown=True,
        )
        for place, one in enumerate([3.0, seconds, 4.0])
    ]
    saved = make_runs(
        make_run(solution=SolutionName.RULES, lines=lines), folder=tmp_path
    )
    assert saved.time_newcomers()["is_met"] is is_met


# %% the whole result


def test_saved_run_is_read_and_counted(tmp_path):
    folder = tmp_path / "rules__lot_1_size_2500__1"
    folder.mkdir()
    lines = [
        *make_faults(found={1: 8, 4: 4}),
        *make_cases(right=32),
        UsageLine(
            decision="check",
            because="made up",
            input_tokens=10,
            output_tokens=5,
            dollars=0.5,
            seconds=2.0,
        ),
    ]
    (folder / "decisions.jsonl").write_text(
        "".join(f"{line.to_text()}\n" for line in lines)
    )
    description = {
        "solution": SolutionName.RULES,
        "case": "lot_1_size_2500",
        "cost": 0.5,
        "files": {"decisions": {"path": "decisions.jsonl"}},
    }
    (folder / "run.json").write_text(json.dumps(description))
    result = SavedRuns(folder=tmp_path, number_of_redraws=20).count_everything()
    assert result["counted_runs"] == [folder.name]
    assert result["faults_found"] == {
        SolutionName.RULES.value: round(Found(found=12, missed=4).mark, 1)
    }
    measured = result["measured"][str(int(CountedSize.LARGE))][SolutionName.RULES]
    assert measured["decisions"]["right_without_the_uncertain"] == 100.0
    assert measured["usage_for_one_lot"]["check"]["dollars"] == 0.5
