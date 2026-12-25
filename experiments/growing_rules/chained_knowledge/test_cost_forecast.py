"""
Tests of the forecast that is made before step 4, with a made up price for each token.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from asking import AskingStep
from chained_exceptions import TooEarlyError
from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import PlannedRun, RunFolders
from chained_settings import SettingsToTry
from conftest import make_models
from cost_forecast import CostForecast, RealPrices
from count import SolutionName
from gate_model import (
    GateBook,
    GateKey,
    GateStep,
    GateVerdict,
    GateWithModel,
    SettingsSearch,
)
from language_model import Usage
from made_up_model import MadeUpModelMaker
from money import MoneyPurpose

# %% a gate whose first steps are done


@pytest.fixture(scope="module")
def models(
    practice_lot: ChainedLot, tmp_path_factory: pytest.TempPathFactory
) -> MadeUpModelMaker:
    """
    :param practice_lot: A practice lot.
    :param tmp_path_factory: Makes empty folders.
    :return: Makes language models that cost something for each token they read and
        nothing else.
    """
    folders = RunFolders(home=tmp_path_factory.mktemp("forecast"))
    models = make_models(folders=folders, lot=practice_lot)
    models.dollars_for_call = 0.0
    models.dollars_for_token_read = 1e-6
    models.prices = replace(models.prices, dollars_for_output=0.0)
    return models


@pytest.fixture(scope="module")
def forecast(models: MadeUpModelMaker, practice_lot: ChainedLot) -> CostForecast:
    """
    :param models: Makes language models.
    :param practice_lot: The lot that is used for everything.
    :return: The forecast after steps 2 and 3, with one finished try of each solution.
    """
    book = GateBook(folders=RunFolders(home=models.ledger.path.parent.parent))
    for solution in SettingsToTry.load().changes:
        SettingsSearch(
            solution=solution,
            models=models,
            book=book,
            lot=practice_lot,
            to_try=SettingsToTry(changes={solution: [{}]}),
        ).search()
    gate = GateWithModel(models=models, book=book, small_group_lots=[practice_lot] * 2)
    gate.carry_out(step=GateStep.NOT_IMPOSSIBLE)
    return CostForecast(
        models=models, book=book, tried_lot=practice_lot, lot=practice_lot
    )


@pytest.fixture(scope="module")
def written(forecast: CostForecast) -> dict:
    """
    :param forecast: The forecast.
    :return: What it writes down.
    """
    forecast.carry_out()
    path = forecast.book.find_path(step=GateStep.FORECAST, is_after_change=False)
    return json.loads(path.read_text())


# %% what the calls cost


def make_prices(*, is_written: bool) -> RealPrices:
    """
    :param is_written: Whether the solution writes entries in a form.
    :return: Prices of a solution that needed three calls where one is enough: reading
        cost 3 dollars and writing 6 for each kind of question.
    """
    real = Usage(calls=3, input_tokens=300, output_tokens=60, dollars=9.0)
    counted = Usage(calls=1, input_tokens=100, output_tokens=10)
    steps = (AskingStep.PREPARE, AskingStep.FAULTS)
    return RealPrices(
        real=dict.fromkeys(steps, real),
        counted=dict.fromkeys(steps, counted),
        dollars_for_output=1e5,
        is_written=is_written,
    )


@pytest.mark.parametrize(
    ("is_written", "step", "expected"),
    [
        pytest.param(False, AskingStep.FAULTS, 3 * 4 + 6 * 2, id="by calls"),
        pytest.param(False, AskingStep.CASES, 3 * 4 + 6 * 2, id="never asked before"),
        pytest.param(False, AskingStep.PREPARE, 3 * 4 + 6 * 5, id="by cards"),
        pytest.param(True, AskingStep.NEWCOMERS, 3 * 4 + 6 * 5, id="by entries"),
    ],
)
def test_corrections_and_look_ups_of_step_2_are_expected_again(
    is_written: bool, step: AskingStep, expected: float
):
    usage = Usage(calls=2, input_tokens=400, output_tokens=50)
    prices = make_prices(is_written=is_written)
    assert prices.estimate(step=step, usage=usage) == pytest.approx(expected)


def test_step_that_asks_nothing_costs_nothing():
    prices = make_prices(is_written=True)
    assert prices.estimate(step=AskingStep.CASES, usage=Usage()) == 0


# %% the whole forecast


def test_forecast_of_step_4_is_what_it_costs_then(
    models: MadeUpModelMaker,
    forecast: CostForecast,
    written: dict,
    practice_lot: ChainedLot,
):
    assert written[GateKey.VERDICT] == GateVerdict.PASSED
    gate = GateWithModel(models=models, book=forecast.book, lot=practice_lot)
    gate.carry_out(step=GateStep.DIFFICULTY)
    spent = models.ledger.find_spending(purpose=MoneyPurpose.DIFFICULTY).spent
    expected, _ = forecast.step_4
    assert spent == pytest.approx(expected, rel=1e-3)
    assert written[GateKey.MEASURED][GateStep.DIFFICULTY]["to_come"] == round(
        expected, 2
    )


def test_forecast_covers_every_planned_run(written: dict):
    planned = {f"{one.name} with {int(one.size)}" for one in PlannedRun.list_all()}
    assert written["one_counted_lot"].keys() == planned
    assert all(dollars > 0 for dollars in written["one_counted_lot"].values())
    total = written[GateKey.MEASURED]["counted"]["to_come"]
    assert total == pytest.approx(
        3 * sum(written["one_counted_lot"].values()), abs=0.05
    )


@pytest.mark.parametrize(
    ("dollars", "fits"), [(8.4, True), (8.6, False)], ids=["enough", "too little"]
)
def test_money_for_the_last_call_has_to_be_left(
    models: MadeUpModelMaker, folders: RunFolders, dollars: float, fits: bool
):
    fresh = make_models(folders=folders, lot=models.answers.lot)
    forecast = CostForecast(models=fresh, book=GateBook(folders=folders))
    purpose = MoneyPurpose.DIFFICULTY
    compared = forecast.compare(purpose=purpose, dollars=dollars, most_for_a_call=0.5)
    assert compared["fits"] is fits


def test_step_4_does_not_begin_when_the_money_is_too_little(
    forecast: CostForecast, written: dict
):
    lots, forecast.count_of_lots = forecast.count_of_lots, 1000
    said = forecast.carry_out()
    forecast.count_of_lots = lots
    assert "STOP and ask, too little money for counted" in said
    with pytest.raises(TooEarlyError):
        forecast.book.check_order(step=GateStep.DIFFICULTY)


def test_forecast_waits_for_step_3(folders: RunFolders, models: MadeUpModelMaker):
    with pytest.raises(TooEarlyError):
        CostForecast(models=models, book=GateBook(folders=folders)).carry_out()


# %% the plan


def test_runs_are_those_of_the_plan():
    plan = yaml.safe_load((Path(__file__).parent / "plan.yaml").read_text())
    asked = {
        (solution, case)
        for group in plan["runs"]
        for solution in group["solutions"]
        for case in group["cases"]
    }
    carried_out = {
        (name, f"lot_{lot}_size_{int(run.size)}")
        for lot in (1, 2, 3)
        for run in PlannedRun.list_all()
        for name in (
            [run.name, SolutionName.GUARDED_NOTES]
            if run.name is SolutionName.NOTES
            else [run.name]
        )
    }
    assert carried_out == asked


def test_only_notes_run_with_few_entries():
    small = [one for one in PlannedRun.list_all() if one.size is KnowledgeSize.SMALL]
    assert [one.name for one in small] == [SolutionName.NOTES]
