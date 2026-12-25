"""
Tests of the steps of the gate that ask a language model, with made up answers.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass, field, replace

import pytest
from typing_extensions import Any

from attempts import Attempt
from chained_exceptions import MoneySpentError, TooEarlyError
from chained_lots import ChainedLot
from chained_runs import RunFolders
from chained_settings import PageLayout, SettingsToTry
from count import SolutionName
from gate_model import (
    GateBook,
    GateKey,
    GateStep,
    GateVerdict,
    GateWithModel,
    SettingsSearch,
    SmallGroupDrawer,
    SmallGroupsCheck,
    finish_or_run_out,
)
from made_up_model import MadeUpModelMaker
from money import MoneyPurpose
from run_chained import CountedRuns

# %% what the steps start from


@pytest.fixture
def book(folders: RunFolders) -> GateBook:
    """
    :param folders: Where everything is stored.
    :return: The book of a gate of which nothing is done yet.
    """
    return GateBook(folders=folders)


@pytest.fixture
def book_with_settings(book: GateBook) -> GateBook:
    """
    :param book: The book of a gate of which nothing is done yet.
    :return: The book after step 2.
    """
    for solution in SettingsToTry.load().changes:
        book.write(
            path=book.find_settings_path(solution=solution),
            result={GateKey.BEST: {}, GateKey.TRIES: []},
        )
    return book


def write_verdict(
    *,
    book: GateBook,
    step: GateStep,
    verdict: GateVerdict = GateVerdict.PASSED,
    is_after_change: bool = False,
) -> None:
    """
    :param book: The book.
    :param step: Step 3, the forecast or step 4.
    :param verdict: How it came out.
    :param is_after_change: Whether the one after the change is meant.
    """
    book.write(
        path=book.find_path(step=step, is_after_change=is_after_change),
        result={GateKey.VERDICT: verdict},
    )


# %% step 2: which settings are kept


@dataclass(kw_only=True)
class ScriptedSearch(SettingsSearch):
    """
    A search whose tries come out as it was told.
    """

    script: list[dict[str, Any]]
    """
    What comes out of each try.
    """

    made: list[int] = field(default_factory=list)
    """
    The places of the tries that were made and not read from the file.
    """

    def make_try(self, *, changes: dict[str, Any]) -> dict[str, Any]:
        place = len(self.tries)
        self.made.append(place)
        return {"settings": {"place": place}} | self.script[place]


def came_out(*, points: float, dollars: float = 1.0) -> dict[str, Any]:
    """
    :param points: The main measure.
    :param dollars: What the try cost.
    :return: What a finished try writes down.
    """
    return {"dollars": dollars, "outcome": {"main_measure": points}}


def ran_out() -> dict[str, Any]:
    """
    :return: What a try writes down when the money was not enough.
    """
    return {"dollars": 1.0, GateKey.NOT_FINISHED: "the money is gone"}


@pytest.mark.parametrize(
    ("script", "best", "count"),
    [
        pytest.param(
            [came_out(points=50), came_out(points=60), came_out(points=55)],
            1,
            3,
            id="the best is kept",
        ),
        pytest.param(
            [came_out(points=50, dollars=2), came_out(points=50, dollars=1)],
            1,
            2,
            id="the cheaper one of two equal is kept",
        ),
        pytest.param(
            [came_out(points=50), came_out(points=40), came_out(points=45), {}],
            0,
            3,
            id="two tries that were not better end it",
        ),
        pytest.param(
            [came_out(points=50), ran_out(), {}],
            0,
            2,
            id="a try without enough money ends it and is not kept",
        ),
        pytest.param([ran_out(), {}], None, 1, id="nothing was finished"),
    ],
)
def test_search_for_settings(
    models: MadeUpModelMaker,
    book: GateBook,
    practice_lot: ChainedLot,
    script: list[dict[str, Any]],
    best: int | None,
    count: int,
):
    solution = SolutionName.NOTES
    search = ScriptedSearch(
        solution=solution,
        models=models,
        book=book,
        lot=practice_lot,
        to_try=SettingsToTry(changes={solution: [{}] * len(script)}),
        script=script,
    )
    search.search()
    written = json.loads(book.find_settings_path(solution=solution).read_text())
    expected = None if best is None else {"place": best}
    assert written[GateKey.BEST] == expected
    assert len(written[GateKey.TRIES]) == count


def test_interrupted_search_goes_on_where_it_stopped(
    models: MadeUpModelMaker, book: GateBook, practice_lot: ChainedLot
):
    solution = SolutionName.NOTES
    first = {"settings": {"place": 0}} | came_out(points=50)
    book.write(
        path=book.find_settings_path(solution=solution),
        result={GateKey.BEST: None, GateKey.TRIES: [first]},
    )
    search = ScriptedSearch(
        solution=solution,
        models=models,
        book=book,
        lot=practice_lot,
        to_try=SettingsToTry(changes={solution: [{}, {}]}),
        script=[{}, came_out(points=70)],
    )
    search.search()
    assert search.made == [1]
    assert search.best["settings"] == {"place": 1}


def test_search_that_is_not_finished_gives_no_settings(book: GateBook):
    solution = SolutionName.NOTES
    book.write(
        path=book.find_settings_path(solution=solution),
        result={GateKey.BEST: None, GateKey.TRIES: []},
    )
    with pytest.raises(TooEarlyError):
        book.read_settings(solution=solution)


@pytest.mark.parametrize("solution", list(SettingsToTry.load().changes))
def test_settings_are_the_same_after_they_were_written_down(
    book_with_settings: GateBook, solution: SolutionName
):
    first = SettingsToTry.make_first(solution=solution)
    book = book_with_settings
    book.write(
        path=book.find_settings_path(solution=solution),
        result={GateKey.BEST: first.describe(), GateKey.TRIES: []},
    )
    read = vars(book.read_settings(solution=solution))
    assert read == vars(first)
    assert {name: type(one) for name, one in read.items()} == {
        name: type(one) for name, one in vars(first).items()
    }


# %% step 2: whole tries


def test_each_try_builds_on_the_best_so_far(
    models: MadeUpModelMaker, book: GateBook, practice_lot: ChainedLot
):
    solution = SolutionName.NOTES
    changes = [{}, {"layout": PageLayout.CHAIN}]
    search = SettingsSearch(
        solution=solution,
        models=models,
        book=book,
        lot=practice_lot,
        to_try=SettingsToTry(changes={solution: changes}),
    )
    search.search()
    assert [one["outcome"]["main_measure"] for one in search.tries] == [100, 100]
    assert [one["settings"]["layout"] for one in search.tries] == [
        PageLayout.STATION,
        PageLayout.CHAIN,
    ]
    kept = [f"settings_notes_{one}.jsonl.gz" for one in (1, 2)]
    asked = book.folders.gate / "asked"
    assert sorted(one.name for one in asked.iterdir()) == kept
    calls = sum(
        len(gzip.decompress((asked / name).read_bytes()).splitlines()) for name in kept
    )
    assert calls == sum(len(one.asked) for one in models.made)
    assert not list(book.folders.unfinished.iterdir())


@pytest.mark.parametrize("solution", list(SettingsToTry.load().changes))
def test_search_stops_before_its_money_is_gone(
    models: MadeUpModelMaker,
    book: GateBook,
    practice_lot: ChainedLot,
    solution: SolutionName,
):
    models.dollars_for_call = 3.7
    models.prices = replace(models.prices, dollars_for_output=110.0)
    search = SettingsSearch(
        solution=solution, models=models, book=book, lot=practice_lot
    )
    search.search()
    assert MoneySpentError.__name__ in search.tries[-1][GateKey.NOT_FINISHED]
    spending = models.ledger.find_spending(purpose=search.purpose)
    assert spending.spent <= search.purpose.most_dollars
    assert sum(len(one.asked) for one in models.made) == 1


def test_only_missing_money_is_written_down_instead_of_raised():
    def fail() -> dict[str, Any]:
        raise ZeroDivisionError

    with pytest.raises(ZeroDivisionError):
        finish_or_run_out(work=fail)


# %% step 3


@pytest.fixture
def two_lots(practice_lot: ChainedLot) -> list[ChainedLot]:
    """
    :param practice_lot: The first practice lot.
    :return: Both practice lots.
    """
    return [practice_lot, ChainedLot.load(lot_number=102)]


def test_each_small_group_holds_exactly_its_fault(practice_lot: ChainedLot):
    drawer = SmallGroupDrawer(lot=practice_lot)
    groups = drawer.draw()
    planted = [one.entries for one in practice_lot.drawn.faults]
    assert sorted(map(sorted, planted)) == sorted(
        sorted(one.fault.entries) for one in groups
    )
    for group in groups:
        numbers = {one.number for one in group.entries}
        assert len(group.entries) == len(numbers) == drawer.entries_in_group
        assert group.fault.entries <= numbers
        assert drawer.is_only_fault(fault=group.fault, numbers=numbers)


def test_step_3_asks_about_the_faults_of_both_lots(
    models: MadeUpModelMaker, two_lots: list[ChainedLot]
):
    models.answers.overlooked_depths = {4}
    model = models.make(purpose=MoneyPurpose.NOT_IMPOSSIBLE)
    [first, second] = two_lots
    check = SmallGroupsCheck(language_model=model, lots=[first])
    assert check.measure() == {
        "found_by_depth": {"1": 8, "2": 8, "3": 8, "4": 0},
        "planted_by_depth": {"1": 8, "2": 8, "3": 8, "4": 8},
        "found_of_100": 75,
        "false_alarms": 0,
    }
    models.answers.lot = second
    models.answers.overlooked_depths = set()
    faults, _ = check.judge_lot(lot=second)
    assert all(one.alarm is not None for one in faults)
    gate = GateWithModel(models=models, book=GateBook())
    asked = gate.make_check(step=GateStep.NOT_IMPOSSIBLE).lots
    assert [one.lot_number for one in asked] == [one.lot_number for one in two_lots]


@pytest.mark.parametrize(
    ("found", "is_passed"),
    [
        ([16, 16, 16, 16], True),
        ([16, 14, 14, 14], True),
        ([14, 14, 14, 14], False),
        ([16, 16, 16, 13], False),
    ],
)
def test_step_3_allows_few_slips(
    models: MadeUpModelMaker, found: list[int], is_passed: bool
):
    model = models.make(purpose=MoneyPurpose.NOT_IMPOSSIBLE)
    check = SmallGroupsCheck(language_model=model, lots=[])
    measured = {
        "found_by_depth": {str(depth): one for depth, one in enumerate(found, 1)},
        "found_of_100": 100 * sum(found) / 64,
    }
    assert check.is_passed(measured=measured) is is_passed


# %% step 4


@pytest.mark.parametrize(
    ("shallow", "deep", "is_passed"),
    [
        (80, 20, True),
        (80, 85, True),
        (79, 50, False),
        (100, 19, False),
        (100, 86, False),
    ],
)
def test_task_has_to_be_neither_too_easy_nor_impossible(
    models: MadeUpModelMaker,
    book_with_settings: GateBook,
    practice_lot: ChainedLot,
    shallow: float,
    deep: float,
    is_passed: bool,
):
    gate = GateWithModel(models=models, book=book_with_settings, lot=practice_lot)
    check = gate.make_check(step=GateStep.DIFFICULTY)
    measured = {
        "found_of_100_at_depth_1": shallow,
        "found_of_100_at_depths_3_and_4": deep,
    }
    assert check.is_passed(measured=measured) is is_passed


def make_gate(
    *, models: MadeUpModelMaker, book: GateBook, lot: ChainedLot
) -> GateWithModel:
    """
    :param models: Makes language models that know the right answers for the lot.
    :param book: The book.
    :param lot: The one lot that is used.
    :return: Steps 3 and 4; step 3 gets the lot twice, since the language model only
        knows this one.
    """
    return GateWithModel(models=models, book=book, lot=lot, small_group_lots=[lot, lot])


def test_whole_gate_with_a_model_that_overlooks_some_faults(
    models: MadeUpModelMaker, book_with_settings: GateBook, practice_lot: ChainedLot
):
    book = book_with_settings
    gate = make_gate(models=models, book=book, lot=practice_lot)
    assert gate.carry_out(step=GateStep.NOT_IMPOSSIBLE) == "not_impossible: passed"
    write_verdict(book=book, step=GateStep.FORECAST)
    models.answers.overlooked_depths = {4}
    assert gate.carry_out(step=GateStep.DIFFICULTY) == "difficulty: passed"
    path = book.find_path(step=GateStep.DIFFICULTY, is_after_change=False)
    written = json.loads(path.read_text())
    assert written[GateKey.MEASURED]["found_of_100_at_depth_1"] == 100
    assert written[GateKey.MEASURED]["found_of_100_at_depths_3_and_4"] == 50
    purposes = [one.purpose for one in models.made]
    assert purposes == [MoneyPurpose.NOT_IMPOSSIBLE, MoneyPurpose.DIFFICULTY]
    book.check_counted()


# %% a step that the money ends


@pytest.mark.parametrize("step", [GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY])
def test_step_without_enough_money_is_not_decided(
    models: MadeUpModelMaker,
    book_with_settings: GateBook,
    practice_lot: ChainedLot,
    step: GateStep,
):
    book = book_with_settings
    if step is GateStep.DIFFICULTY:
        write_verdict(book=book, step=GateStep.NOT_IMPOSSIBLE)
        write_verdict(book=book, step=GateStep.FORECAST)
    models.dollars_for_call = 0.4
    models.prices = replace(models.prices, dollars_for_output=40.0)
    gate = make_gate(models=models, book=book, lot=practice_lot)
    assert gate.carry_out(step=step) == f"{step}: not decided"
    assert book.read_verdict(step=step, is_after_change=False) is (
        GateVerdict.NOT_DECIDED
    )
    with pytest.raises(TooEarlyError):
        book.check_counted()


@pytest.mark.parametrize("step", [GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY])
def test_nothing_follows_a_step_that_is_not_decided(
    book_with_settings: GateBook, step: GateStep
):
    book = book_with_settings
    write_verdict(book=book, step=GateStep.NOT_IMPOSSIBLE)
    write_verdict(book=book, step=step, verdict=GateVerdict.NOT_DECIDED)
    if step is GateStep.NOT_IMPOSSIBLE:
        with pytest.raises(TooEarlyError):
            book.check_order(step=GateStep.FORECAST)
    book.change = "shorter sentences"
    with pytest.raises(TooEarlyError):
        book.check_order(step=GateStep.NOT_IMPOSSIBLE)


# %% the order of the steps


def test_step_that_was_done_is_not_done_again(
    models: MadeUpModelMaker, book_with_settings: GateBook, practice_lot: ChainedLot
):
    write_verdict(
        book=book_with_settings,
        step=GateStep.NOT_IMPOSSIBLE,
        verdict=GateVerdict.NOT_PASSED,
    )
    gate = make_gate(models=models, book=book_with_settings, lot=practice_lot)
    assert "was done already" in gate.carry_out(step=GateStep.NOT_IMPOSSIBLE)
    assert not models.made


def test_step_3_waits_for_all_settings(book: GateBook):
    with pytest.raises(TooEarlyError):
        book.check_order(step=GateStep.NOT_IMPOSSIBLE)


@pytest.mark.parametrize("verdict", [None, GateVerdict.NOT_PASSED])
@pytest.mark.parametrize("missing", [GateStep.NOT_IMPOSSIBLE, GateStep.FORECAST])
def test_step_4_waits_for_step_3_and_the_forecast(
    book_with_settings: GateBook, missing: GateStep, verdict: GateVerdict | None
):
    book = book_with_settings
    for step in (GateStep.NOT_IMPOSSIBLE, GateStep.FORECAST):
        write_verdict(book=book, step=step)
    book.check_order(step=GateStep.DIFFICULTY)
    if verdict is None:
        book.find_path(step=missing, is_after_change=False).unlink()
    else:
        write_verdict(book=book, step=missing, verdict=verdict)
    with pytest.raises(TooEarlyError):
        book.check_order(step=GateStep.DIFFICULTY)


def test_step_5_only_after_a_failure(
    models: MadeUpModelMaker, book_with_settings: GateBook, practice_lot: ChainedLot
):
    book = book_with_settings
    write_verdict(book=book, step=GateStep.NOT_IMPOSSIBLE)
    write_verdict(book=book, step=GateStep.FORECAST, verdict=GateVerdict.NOT_PASSED)
    book.change = "shorter sentences"
    with pytest.raises(TooEarlyError):
        book.check_order(step=GateStep.NOT_IMPOSSIBLE)
    write_verdict(book=book, step=GateStep.DIFFICULTY, verdict=GateVerdict.NOT_PASSED)
    gate = make_gate(models=models, book=book, lot=practice_lot)
    gate.carry_out(step=GateStep.NOT_IMPOSSIBLE)
    path = book.find_path(step=GateStep.NOT_IMPOSSIBLE, is_after_change=True)
    assert json.loads(path.read_text())[GateKey.CHANGED] == book.change
    assert [one.purpose for one in models.made] == [MoneyPurpose.AFTER_CHANGE]
    book.check_order(step=GateStep.FORECAST)


def test_counted_runs_wait_for_the_gate(
    models: MadeUpModelMaker, book_with_settings: GateBook
):
    book = book_with_settings
    write_verdict(book=book, step=GateStep.NOT_IMPOSSIBLE)
    write_verdict(book=book, step=GateStep.DIFFICULTY, verdict=GateVerdict.NOT_PASSED)
    with pytest.raises(TooEarlyError):
        CountedRuns(models=models, book=book).carry_out()
    assert not models.made
    for step in (GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY):
        write_verdict(book=book, step=step, is_after_change=True)
    book.check_counted()


# %% runs that the money stops


def test_run_without_enough_money_keeps_what_was_asked_and_stores_no_result(
    models: MadeUpModelMaker, book_with_settings: GateBook
):
    book = book_with_settings
    for step in (GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY):
        write_verdict(book=book, step=step)
    models.dollars_for_call = 60.0
    models.prices = replace(models.prices, dollars_for_output=1900.0)
    stopped = Attempt.make(work=CountedRuns(models=models, book=book).carry_out)
    assert isinstance(stopped.error, MoneySpentError)
    assert not list(book.folders.runs.glob("*/run.json"))
    [transcript] = book.folders.unfinished.iterdir()
    assert len(transcript.read_text().splitlines()) == 1
