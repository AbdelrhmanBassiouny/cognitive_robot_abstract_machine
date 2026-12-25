"""
Starts the steps of the gate that ask a language model, and the runs that count.

Each step begins only when what comes before it is passed, and asks nothing more once
the money for it could run out.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field

from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import ChainedRun, RunFolders, SolutionMaker
from chained_settings import SettingsToTry
from count import SolutionName
from gate_model import GateBook, GateStep, GateWithModel, SettingsSearch
from money import MoneyLedger, MoneyPurpose, PaidModelMaker, PriceList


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
            for name in SettingsToTry.load().changes:
                for size in KnowledgeSize:
                    run = ChainedRun(
                        maker=SolutionMaker(
                            lot=lot,
                            language_model=self.models.make(
                                purpose=MoneyPurpose.COUNTED
                            ),
                        ),
                        name=name,
                        size=size,
                        settings=self.book.read_settings(solution=name),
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
    for gate_step in (GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY):
        steps.add_parser(gate_step).add_argument("--after-change", default=None)
    steps.add_parser("counted")
    arguments = parser.parse_args()
    folders = RunFolders()
    models = PaidModelMaker(
        name=arguments.model,
        prices=PriceList(
            dollars_for_input=arguments.dollars_for_input,
            dollars_for_output=arguments.dollars_for_output,
        ),
        ledger=MoneyLedger(path=folders.costs / "ledger.jsonl"),
    )
    if arguments.step == "counted":
        CountedRuns(models=models, book=GateBook(folders=folders)).carry_out()
    elif arguments.step == GateStep.SETTINGS:
        book = GateBook(folders=folders)
        search = SettingsSearch(solution=arguments.solution, models=models, book=book)
        print(search.search())
    else:
        book = GateBook(folders=folders, change=arguments.after_change)
        gate = GateWithModel(models=models, book=book)
        print(gate.carry_out(step=GateStep(arguments.step)))
