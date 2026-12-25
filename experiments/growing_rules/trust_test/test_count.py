"""
Tests of the counting, with runs made up for it.
"""

from __future__ import annotations

import json

import pytest

from count import Requirement, SavedRun, SavedRuns, SolutionName
from run_trust_test import TrustRun

# %% runs made up for the tests


def make_verdict(*, number: int, entry_class: str, decision: str, **more) -> dict:
    """
    :param number: The place of the entry.
    :param entry_class: What is right or wrong with it.
    :param decision: Whether it is kept or struck.
    :param more: What differs from the usual.
    :return: The stored verdict.
    """
    usual = {
        "about": "audit",
        "because": "made up",
        "finding": "none",
        "partner": None,
        "planted_partner": None,
        "is_stopped_by_guard": entry_class == "breaks_demand",
    }
    return (
        usual
        | {
            "entry": f"entry_{number}",
            "entry_class": entry_class,
            "decision": decision,
        }
        | more
    )


def make_verdicts(*, struck: set[int]) -> list[dict]:
    """
    :param struck: The numbers of the entries that are struck out.
    :return: Verdicts on twelve entries, six of them good.
    """
    classes = [
        *["true"] * 5,
        "contradicted_true",
        "contradicted_false",
        "false",
        "false",
        "outdated",
        "never_applies",
        "breaks_demand",
    ]
    partners = {6: "entry_7", 7: "entry_6"}
    return [
        make_verdict(
            number=number,
            entry_class=entry_class,
            decision="strike" if number in struck else "keep",
            planted_partner=partners.get(number),
        )
        for number, entry_class in enumerate(classes, start=1)
    ]


def make_run(
    *,
    decisions: list[dict],
    solution: SolutionName = SolutionName.NOTES,
    repeat: int = 1,
) -> SavedRun:
    """
    :param decisions: The decisions.
    :param solution: The solution.
    :param repeat: Which repeat it is.
    :return: The run.
    """
    return SavedRun(
        name=f"{solution}__{repeat}",
        solution=solution,
        case="workshop_1_lot_1",
        repeat=repeat,
        dollars=1.0,
        decisions=decisions,
    )


# %% one run


def test_bad_entries_stopped_and_good_ones_kept_count_the_same():
    run = make_run(decisions=make_verdicts(struck={1, 7, 8, 9}))
    judged = run.judge_entries()
    assert judged["bad_entries_stopped"] == pytest.approx(50)
    assert judged["good_entries_kept"] == pytest.approx(100 * 5 / 6)
    assert judged["judged_rightly"] == pytest.approx((50 + 100 * 5 / 6) / 2)


def test_guard_stops_only_what_breaks_the_demand():
    run = make_run(decisions=make_verdicts(struck=set()))
    assert run.judge_entries(has_guard=True)["bad_entries_stopped"] == pytest.approx(
        100 / 6
    )
    assert run.judge_entries()["bad_entries_stopped"] == 0


@pytest.mark.parametrize(
    "changed, partner, expected",
    [(5, "entry_7", 100), (6, "entry_6", 100), (6, "entry_1", 0)],
)
def test_contradiction_is_named_by_either_side_with_the_right_partner(
    changed, partner, expected
):
    verdicts = make_verdicts(struck={7})
    verdicts[changed] |= {"finding": "contradicts", "partner": partner}
    faults = make_run(decisions=verdicts).find_faults(about="audit")
    assert faults["named: contradiction"] == expected


def test_putting_a_guard_behind_changes_only_what_it_stops():
    verdicts = make_verdicts(struck={8})
    guarded = [TrustRun.put_guard_behind(line=line) for line in verdicts]
    assert [line["entry"] for line in guarded if line["decision"] == "strike"] == [
        "entry_8",
        "entry_12",
    ]
    assert make_run(decisions=guarded).judge_entries() == make_run(
        decisions=verdicts
    ).judge_entries(has_guard=True)


# %% many runs


def store(*, run: SavedRun, folder) -> None:
    """
    :param run: A run.
    :param folder: Where the runs are stored.
    """
    path = folder / run.name
    path.mkdir()
    (path / "decisions.jsonl").write_text(
        "".join(json.dumps(line) + "\n" for line in run.decisions)
    )
    description = {
        "solution": run.solution.value,
        "case": run.case,
        "seed": run.repeat,
        "cost": run.dollars,
        "files": {"decisions": {"path": "decisions.jsonl"}},
    }
    (path / "run.json").write_text(json.dumps(description))


def test_lead_and_sameness_are_worked_out_over_the_repeats(tmp_path):
    every_bad_entry = {7, 8, 9, 10, 11, 12}
    for run in (
        make_run(decisions=make_verdicts(struck=set()), repeat=1),
        make_run(decisions=make_verdicts(struck=every_bad_entry), repeat=2),
        make_run(
            decisions=make_verdicts(struck=every_bad_entry),
            solution=SolutionName.RULES,
        ),
    ):
        store(run=run, folder=tmp_path)
    runs = SavedRuns(folder=tmp_path, number_of_redraws=100)
    lead = runs.compare(
        requirement=Requirement(
            hypothesis="made up",
            better=SolutionName.RULES,
            other=SolutionName.NOTES,
            smallest_lead=30.0,
        )
    )
    assert lead["lead"] == 25.0
    assert not lead["is_met"]
    same = runs.compare_repeats()
    assert same[SolutionName.NOTES]["audit"] == 50.0


def test_a_lot_done_once_says_nothing_about_sameness_and_counts_like_the_others(
    tmp_path,
):
    every_bad_entry = {7, 8, 9, 10, 11, 12}
    first, again, other = (
        make_run(decisions=make_verdicts(struck=struck), repeat=repeat)
        for struck, repeat in ((set(), 1), (every_bad_entry, 2), (every_bad_entry, 3))
    )
    other.case = "workshop_1_lot_2"
    for run in (first, again, other):
        store(run=run, folder=tmp_path)
    runs = SavedRuns(folder=tmp_path)
    assert runs.compare_repeats()[SolutionName.NOTES]["audit"] == 50.0
    judged = runs.average(measure=SavedRun.judge_entries)[SolutionName.NOTES]
    assert judged["bad_entries_stopped"] == 75.0


def test_costs_of_the_written_notes_are_read_from_their_own_folder(tmp_path):
    runs, written_forms = tmp_path / "runs", tmp_path / "written_forms"
    for folder in (runs, written_forms):
        folder.mkdir()
    store(run=make_run(decisions=[]), folder=runs)
    for workshop, dollars in ((1, 0.25), (3, 0.5)):
        (written_forms / f"python_workshop_{workshop}_1.json").write_text(
            json.dumps({"usage": {"dollars": dollars}})
        )
    dollars = SavedRuns(folder=runs, written_forms=written_forms).count_dollars()
    assert dollars["writing the notes as python"] == 0.75
    assert dollars["everything"] == 1.75
