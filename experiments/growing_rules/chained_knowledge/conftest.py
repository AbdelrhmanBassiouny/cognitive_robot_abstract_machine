"""
What the tests of the chained knowledge share.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import ChainedRun, RunFolders, SolutionMaker
from chained_settings import SettingsToTry
from made_up_model import MadeUpModelMaker, RightAnswers
from money import MoneyLedger, MoneyPurpose, PriceList


@pytest.fixture(scope="session")
def practice_lot() -> ChainedLot:
    """
    :return: A practice lot as it was saved; it is never counted.
    """
    return ChainedLot.load(lot_number=101)


# %% runs with a made up language model


def make_models(*, folders: RunFolders, lot: ChainedLot) -> MadeUpModelMaker:
    """
    :param folders: Where everything is stored; an empty ledger is put there.
    :param lot: A lot.
    :return: Makes language models that know the right answers for it.
    """
    folders.costs.mkdir()
    path = folders.costs / "ledger.jsonl"
    path.touch()
    return MadeUpModelMaker(
        name="made up",
        prices=PriceList(dollars_for_input=1.0, dollars_for_output=1.0),
        ledger=MoneyLedger(path=path, pause=0.001),
        answers=RightAnswers(lot=lot),
    )


@pytest.fixture
def folders(tmp_path: Path) -> RunFolders:
    """
    :param tmp_path: An empty folder.
    :return: Places for everything that a run stores.
    """
    return RunFolders(home=tmp_path)


@pytest.fixture
def models(folders: RunFolders, practice_lot: ChainedLot) -> MadeUpModelMaker:
    """
    :param folders: Where the ledger is put.
    :param practice_lot: A practice lot.
    :return: Makes language models that know the right answers for it.
    """
    return make_models(folders=folders, lot=practice_lot)


@pytest.fixture(scope="session", params=list(SettingsToTry.load().changes))
def finished_run(
    request: pytest.FixtureRequest,
    practice_lot: ChainedLot,
    tmp_path_factory: pytest.TempPathFactory,
) -> ChainedRun:
    """
    :param request: The test, for one solution after the other.
    :param practice_lot: A practice lot.
    :param tmp_path_factory: Makes empty folders.
    :return: A whole run of the solution with the smaller knowledge and only right
        answers.
    """
    folders = RunFolders(home=tmp_path_factory.mktemp("finished"))
    models = make_models(folders=folders, lot=practice_lot)
    model = models.make(purpose=MoneyPurpose.COUNTED)
    run = ChainedRun(
        maker=SolutionMaker(lot=practice_lot, language_model=model),
        name=request.param,
        size=KnowledgeSize.SMALL,
        settings=SettingsToTry.make_first(solution=request.param),
        folders=folders,
    )
    run.carry_out()
    return run
