"""
Tests of the one call about all practice entries, with made up answers.
"""

from __future__ import annotations

import json

import pytest

from chained_lots import ChainedLot
from chained_runs import RunFolders
from chained_settings import SettingsToTry
from count import SolutionName
from gate_model import GateBook, GateKey
from made_up_model import MadeUpModelMaker
from money import MoneyPurpose, PriceList
from one_look import LookVerdict, OneLook


@pytest.fixture
def look(
    models: MadeUpModelMaker, folders: RunFolders, practice_lot: ChainedLot
) -> OneLook:
    """
    :param models: Makes language models that know the right answers for the lot.
    :param folders: Where everything is stored.
    :param practice_lot: A practice lot.
    :return: The one call, after the settings of only this solution were found.
    """
    book = GateBook(folders=folders)
    first = SettingsToTry.make_first(solution=SolutionName.MODEL_ALONE)
    book.write(
        path=book.find_settings_path(solution=SolutionName.MODEL_ALONE),
        result={GateKey.BEST: first.describe()},
    )
    return OneLook(models=models, book=book, lot=practice_lot)


# %% what the answer means


@pytest.mark.parametrize(
    ("overlooked_depths", "verdict"),
    [(set(), LookVerdict.TOO_EASY), ({4}, LookVerdict.ROOM_LEFT)],
)
def test_one_call_says_whether_the_task_is_too_easy(
    look: OneLook, overlooked_depths: set[int], verdict: LookVerdict
) -> None:
    look.models.answers.overlooked_depths = overlooked_depths
    assert look.carry_out() == f"one_look: {verdict}"
    [model] = look.models.made
    assert model.purpose is MoneyPurpose.ONE_LOOK
    assert len(model.asked) == 1


@pytest.mark.parametrize(
    ("deep", "false_alarms", "verdict"),
    [
        (100 * 14 / 16, 0, LookVerdict.TOO_EASY),
        (100 * 13 / 16, 0, LookVerdict.ROOM_LEFT),
        (100 * 14 / 16, 30, LookVerdict.ROOM_LEFT),
    ],
)
def test_reading_rule(
    look: OneLook, deep: float, false_alarms: int, verdict: LookVerdict
) -> None:
    outcome = {
        "found_of_100_at_depths_3_and_4": deep,
        "faults_found": 30,
        "false_alarms": false_alarms,
    }
    assert look.judge(outcome=outcome) is verdict


# %% never a second call


def test_answer_that_cannot_be_read_is_not_asked_for_again(
    look: OneLook, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        type(look.models.answers), "reply", lambda self, **asked: "no list at all"
    )
    assert look.carry_out() == f"one_look: {LookVerdict.NO_ANSWER}"
    assert len(look.models.made[0].asked) == 1


def test_it_is_not_done_a_second_time(look: OneLook) -> None:
    look.carry_out()
    assert look.carry_out() == "one_look was done already"
    assert len(look.models.made) == 1


def test_result_is_written_down_with_what_it_has_cost(look: OneLook) -> None:
    look.carry_out()
    written = json.loads((look.book.folders.gate / "one_look.json").read_text())
    assert written[GateKey.MEASURED]["faults_found"] == 32
    assert written[GateKey.USAGE]["calls"] == 1


# %% the money


def test_money_is_enough_for_one_call_and_not_for_two(
    look: OneLook, practice_lot: ChainedLot
) -> None:
    look.lot = ChainedLot.load(lot_number=102)
    look.models.answers.lot = look.lot
    look.carry_out()
    [(instructions, question)] = look.models.made[0].asked
    prices = PriceList(dollars_for_input=4.0, dollars_for_output=10.0)
    most = prices.find_most_dollars(
        characters=len(instructions) + len(question), output_tokens=128000
    )
    assert most <= MoneyPurpose.ONE_LOOK.most_dollars < 2 * most
