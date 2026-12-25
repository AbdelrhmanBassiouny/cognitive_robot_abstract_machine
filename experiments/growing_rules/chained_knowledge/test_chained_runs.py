"""
Tests of whole runs with a made up language model that knows the right answers.
"""

from __future__ import annotations

import json
import pytest

from answers import FaultKind
from asking import AskingStep
from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import ChainedRun, RunFolders, SolutionMaker, StoredFile
from chained_settings import Guide, PageLayout, Settings, SettingsToTry
from count import SavedRun, SolutionName
from decision_lines import (
    CaseLine,
    DecisionLine,
    FaultOutcome,
    NewcomerLine,
    UsageLine,
    WritingLine,
)
from made_up_model import MadeUpModelMaker
from money import MoneyPurpose
from notes_desk import NotesGuard
from recording import DecisionRecorder
from replies import GivenAnswer
from rule_engine import LoadedEngine
from written_solution import WrittenKnowledge

# %% making runs


def make_run(
    *,
    models: MadeUpModelMaker,
    folders: RunFolders,
    solution: SolutionName,
    size: KnowledgeSize = KnowledgeSize.SMALL,
    settings: Settings | None = None,
) -> ChainedRun:
    """
    :param models: Makes language models.
    :param folders: Where everything is stored.
    :param solution: The solution.
    :param size: How many entries there are.
    :param settings: Its settings, ``None`` for those with which the gate begins.
    :return: A run with the practice lot.
    """
    model = models.make(purpose=MoneyPurpose.COUNTED)
    return ChainedRun(
        maker=SolutionMaker(lot=models.answers.lot, language_model=model),
        name=solution,
        size=size,
        settings=settings or SettingsToTry.make_first(solution=solution),
        folders=folders,
    )


def read_run(
    *, run: ChainedRun, solution: SolutionName | None = None
) -> tuple[SavedRun, dict]:
    """
    :param run: A run that was carried out.
    :param solution: The solution, ``None`` for that of the run.
    :return: The run as it is counted, and its description.
    """
    folder = run.find_folder(solution=solution or run.name, size=run.size)
    path = folder / "run.json"
    return SavedRun.read(path=path), json.loads(path.read_text())


# %% right answers


def test_right_answers_get_all_points(finished_run: ChainedRun):
    saved, description = read_run(run=finished_run)
    assert saved.add_up(depth=None).mark == 100
    assert len(saved.faults) == len(finished_run.lot.drawn.faults)
    assert all(one.is_whole_chain_named for one in saved.faults.values())
    assert len(saved.cases) == len(finished_run.lot.drawn.cases)
    assert all(one.is_right for one in saved.cases.values())
    newcomers = [one for one in saved.lines if isinstance(one, NewcomerLine)]
    assert all(one.is_right for one in newcomers)
    is_alone = finished_run.name is SolutionName.MODEL_ALONE
    assert len(newcomers) == (0 if is_alone else len(finished_run.lot.drawn.newcomers))
    assert description["outcome"]["main_measure"] == 100


def test_everything_is_stored(finished_run: ChainedRun):
    saved, description = read_run(run=finished_run)
    folder = finished_run.find_folder(
        solution=finished_run.name, size=finished_run.size
    )
    assert {one.name for one in folder.iterdir()} == {
        "run.json",
        *(file.path for file in StoredFile),
    }
    assert all(one.because for one in saved.lines)
    usage = sum(one.dollars for one in saved.lines if isinstance(one, UsageLine))
    assert description["cost"] == pytest.approx(usage)
    assert not list(finished_run.folders.unfinished.iterdir())
    assert "was there already" in finished_run.carry_out()


def test_a_run_knows_its_engine(finished_run: ChainedRun):
    _, description = read_run(run=finished_run)
    assert description["engine_commit"] == LoadedEngine().commit


def test_every_entry_that_is_written_down_is_written_faithfully(
    finished_run: ChainedRun,
):
    saved, _ = read_run(run=finished_run)
    writing = [one for one in saved.lines if isinstance(one, WritingLine)]
    is_written = isinstance(finished_run.solution, WrittenKnowledge)
    expected = finished_run.solution.numbers if is_written else set()
    assert {one.entry for one in writing} == expected
    assert not any(one.is_wrong for one in writing)


# %% entries that cannot be used


@pytest.mark.parametrize("solution", [SolutionName.PYTHON, SolutionName.RULES])
def test_only_entries_that_stay_wrong_are_left_out(
    models: MadeUpModelMaker, folders: RunFolders, solution: SolutionName
):
    lot = models.answers.lot
    placed = [
        one.number
        for one in lot.take(size=KnowledgeSize.SMALL)
        if one.said.station is not None
    ]
    mended, lost = placed[:2]
    models.answers.spoiled = {mended: 3, lost: 4}
    run = make_run(models=models, folders=folders, solution=solution)
    run.solution.prepare()
    writing = run.recorder.record_writing(solution=run.solution)
    assert [one.entry for one in writing if one.is_wrong] == [lost]
    assert run.solution.faults.keys() == {lost}


# %% both sizes


@pytest.mark.parametrize("solution", [SolutionName.NOTES, SolutionName.PYTHON])
def test_larger_run_only_brings_the_other_entries_into_the_form(
    models: MadeUpModelMaker, folders: RunFolders, solution: SolutionName
):
    small = make_run(models=models, folders=folders, solution=solution)
    small.carry_out()
    large = make_run(
        models=models, folders=folders, solution=solution, size=KnowledgeSize.LARGE
    )
    large.take_over_smaller()
    large.solution.prepare()
    asked = large.solution.interviewer.held
    known = {entry.text for entry in small.solution.entries}
    questions = [one.interview.question.splitlines() for one in asked]
    new = {line for some in questions for line in some}
    assert new == {entry.text for entry in large.solution.entries} - known


# %% settings


@pytest.mark.parametrize(
    ("solution", "changes"),
    [
        (SolutionName.MODEL_ALONE, {"parts": 2}),
        (SolutionName.MODEL_ALONE, {"readings": 2}),
        (SolutionName.NOTES, {"layout": PageLayout.CHAIN, "readings": 2}),
        (SolutionName.NOTES, {"sorted_at_once": 50}),
        (SolutionName.PYTHON, {"guide": Guide.EXAMPLES}),
        (SolutionName.RULES, {"guide": Guide.EXAMPLES, "entries_at_once": 80}),
    ],
)
def test_other_settings_find_the_same_with_right_answers(
    models: MadeUpModelMaker,
    folders: RunFolders,
    solution: SolutionName,
    changes: dict,
):
    settings = SettingsToTry.make_first(solution=solution).change(changes=changes)
    run = make_run(models=models, folders=folders, solution=solution, settings=settings)
    assert run.sum_up(lines=run.record_only_faults())["main_measure"] == 100


# %% the program behind the notes


def test_guard_is_stored_as_a_run_of_its_own(
    models: MadeUpModelMaker, folders: RunFolders
):
    run = make_run(models=models, folders=folders, solution=SolutionName.NOTES)
    run.carry_out()
    notes, _ = read_run(run=run)
    guarded, _ = read_run(run=run, solution=SolutionName.GUARDED_NOTES)
    steps = [one.decision for one in guarded.lines if isinstance(one, UsageLine)]
    assert steps == [AskingStep.GUARD]
    assert notes.dollars > guarded.dollars > 0
    assert guarded.add_up(depth=None).mark == 100


@pytest.fixture
def recorder(practice_lot: ChainedLot) -> DecisionRecorder:
    """
    :param practice_lot: A practice lot.
    :return: What knows the truth about its smaller knowledge.
    """
    return DecisionRecorder(lot=practice_lot, size=KnowledgeSize.SMALL)


def make_full_guard(*, recorder: DecisionRecorder) -> NotesGuard:
    """
    :param recorder: What knows the truth.
    :return: A guard whose table is right.
    """
    truth = recorder.lot.make_truth(size=recorder.size)
    return NotesGuard.from_strengths(
        strengths={
            station: [one.strength for one in view.strengths]
            for station, view in truth.views.items()
        }
    )


def test_guard_finds_only_the_forbidden_plans_that_notes_missed(
    recorder: DecisionRecorder,
):
    missed = recorder.record_faults(alarms=[], is_shown=False)
    guard = make_full_guard(recorder=recorder)
    lines = recorder.put_guard_behind(lines=missed, guard=guard)
    found = [one for one in lines if one.decision == FaultOutcome.FOUND]
    assert found == [one for one in lines if one.fault == FaultKind.FORBIDDEN]
    assert not any(one.is_whole_chain_named for one in found)


def test_guard_with_an_empty_table_changes_nothing(recorder: DecisionRecorder):
    missed = recorder.record_faults(alarms=[], is_shown=False)
    assert recorder.put_guard_behind(lines=missed, guard=NotesGuard()) == missed


def test_guard_stops_a_plan_that_breaks_the_object(recorder: DecisionRecorder):
    guard = make_full_guard(recorder=recorder)
    number, case = next(
        (number, case)
        for number, case in recorder.cases.items()
        if case.failure.kind.name == "CUP"
        and (case.failure.kind, case.failure.colour.name)
        in guard.weak.get(case.station, set())
    )
    squeeze = GivenAnswer(answer="SQUEEZE", because="made up")
    lines: list[DecisionLine] = recorder.record_cases(
        answers={number: squeeze}, is_shown=False
    )
    guarded = recorder.put_guard_behind(lines=lines, guard=guard)
    [changed] = [new for old, new in zip(lines, guarded, strict=True) if old != new]
    assert isinstance(changed, CaseLine)
    assert (changed.case, changed.decision) == (number, "nothing")


# %% answers that are missing


def test_missing_answer_is_saved_with_a_reason(recorder: DecisionRecorder):
    lines = recorder.record_cases(answers={}, is_shown=True)
    assert len(lines) == len(recorder.cases)
    assert not any(one.is_right or one.is_shown for one in lines)
    assert all(one.because for one in lines)
