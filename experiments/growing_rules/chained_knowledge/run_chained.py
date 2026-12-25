"""
Starts the steps of the gate that ask a language model, and the runs that count.

Each step begins only when what comes before it is passed, and asks nothing more once
the money for it could run out.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from chained_lots import ChainedLot
from chained_runs import ChainedRun, PlannedRun, RunFolders, SolutionMaker
from cost_forecast import CostForecast
from count import SolutionName
from gate_model import GateBook, GateStep, GateWithModel, SettingsSearch
from money import MoneyLedger, MoneyPurpose, PaidModelMaker, PriceList
from one_look import OneLook
from rule_engine import LoadedEngine, PlannedEngine


@dataclass(kw_only=True)
class CountedRuns:
    """
    Every run that counts, one lot after the other, each with all solutions.
    """

    models: PaidModelMaker
    """
    Makes the language model.
    """

    book: GateBook
    """
    Knows whether the gate is passed, and the settings.
    """

    lot_numbers: list[int] = field(default_factory=lambda: [1, 2, 3])
    """
    The lots.
    """

    def carry_out(self) -> None:
        """
        Carry out every run that is not there yet.

        :raises TooEarlyError: When the gate is not passed.
        :raises MoneySpentError: When the money could run out.
        """
        self.book.check_counted()
        for lot_number in self.lot_numbers:
            lot = ChainedLot.load(lot_number=lot_number)
            for planned in PlannedRun.list_all():
                model = self.models.make(
                    purpose=MoneyPurpose.COUNTED,
                    most_output_tokens=self.models.find_longest_reply(
                        solution=planned.name
                    ),
                )
                run = ChainedRun(
                    maker=SolutionMaker(lot=lot, language_model=model),
                    name=planned.name,
                    size=planned.size,
                    settings=self.book.read_settings(solution=planned.name),
                    folders=self.book.folders,
                )
                print(run.carry_out(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dollars-for-input", type=float, required=True)
    parser.add_argument("--dollars-for-output", type=float, required=True)
    steps = parser.add_subparsers(dest="step", required=True)
    settings_parser = steps.add_parser(GateStep.SETTINGS)
    settings_parser.add_argument("solution", type=SolutionName)
    for gate_step in (GateStep.NOT_IMPOSSIBLE, GateStep.FORECAST, GateStep.DIFFICULTY):
        steps.add_parser(gate_step).add_argument("--after-change", default=None)
    steps.add_parser("counted")
    steps.add_parser(OneLook.name)
    arguments = parser.parse_args()
    PlannedEngine.load().check_loaded(engine=LoadedEngine())
    folders = RunFolders()
    models = PaidModelMaker(
        name=arguments.model,
        prices=PriceList(
            dollars_for_input=arguments.dollars_for_input,
            dollars_for_output=arguments.dollars_for_output,
        ),
        ledger=MoneyLedger(path=folders.costs / "ledger.jsonl"),
        longest_replies={SolutionName.MODEL_ALONE: 128000},
    )
    if arguments.step == "counted":
        CountedRuns(models=models, book=GateBook(folders=folders)).carry_out()
    elif arguments.step == OneLook.name:
        print(OneLook(models=models, book=GateBook(folders=folders)).carry_out())
    elif arguments.step == GateStep.SETTINGS:
        book = GateBook(folders=folders)
        search = SettingsSearch(solution=arguments.solution, models=models, book=book)
        print(search.search())
    elif arguments.step == GateStep.FORECAST:
        book = GateBook(folders=folders, change=arguments.after_change)
        print(CostForecast(models=models, book=book).carry_out())
    else:
        book = GateBook(folders=folders, change=arguments.after_change)
        gate = GateWithModel(models=models, book=book)
        print(gate.carry_out(step=GateStep(arguments.step)))
