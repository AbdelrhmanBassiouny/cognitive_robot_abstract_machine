"""
The one call after step 2 of the gate: the model that reads everything gets all
practice entries once, to see whether the task is too easy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from typing_extensions import Any

from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import ChainedRun, SolutionMaker
from count import SolutionName
from gate_model import DifficultyCheck, GateBook, GateKey, finish_or_run_out
from money import MoneyPurpose, PaidModelMaker


class LookVerdict(StrEnum):
    """
    What the one call says about the task.
    """

    TOO_EASY = "too easy"
    """
    Nearly all deep faults were found, so the experiment ends.
    """

    ROOM_LEFT = "room left"
    """
    Deep faults were missed; what comes next is for the owner to decide.
    """

    NO_ANSWER = "no answer"
    """
    Nothing was said that could be read, so nobody knows.
    """


@dataclass(kw_only=True)
class OneLook:
    """
    Asks once and never again, whatever comes back.
    """

    models: PaidModelMaker
    """
    Makes the language model.
    """

    book: GateBook
    """
    Knows the best settings, and where the result is written down.
    """

    lot: ChainedLot = field(default_factory=lambda: ChainedLot.load(lot_number=102))
    """
    The practice lot.
    """

    name: str = "one_look"
    """
    Under which name everything about it is stored.
    """

    def judge(self, *, outcome: dict[str, Any]) -> LookVerdict:
        """
        :param outcome: What was found, as step 4 of the gate measures it.
        :return: Too easy when more deep faults were found than step 4 allows, and more
            alarms were right than false.
        """
        deep = outcome["found_of_100_at_depths_3_and_4"]
        is_easy = deep > DifficultyCheck.largest_deep_share
        if is_easy and outcome["faults_found"] > outcome["false_alarms"]:
            return LookVerdict.TOO_EASY
        return LookVerdict.ROOM_LEFT

    def carry_out(self) -> str:
        """
        :return: What came out, in one line.
        """
        path = self.book.folders.gate / f"{self.name}.json"
        if path.exists():
            return f"{self.name} was done already"
        solution = SolutionName.MODEL_ALONE
        model = self.models.make(
            purpose=MoneyPurpose.ONE_LOOK,
            most_output_tokens=self.models.find_longest_reply(solution=solution),
        )
        run = ChainedRun(
            maker=SolutionMaker(lot=self.lot, language_model=model),
            name=solution,
            size=KnowledgeSize.LARGE,
            settings=self.book.read_settings(solution=solution),
            folders=self.book.folders,
        )
        interviewer = run.solution.interviewer
        # A correction would be a second call.
        interviewer.most_corrections = 0
        model.transcript = self.book.folders.start_transcript(name=self.name)
        found = finish_or_run_out(work=DifficultyCheck(run=run).measure)
        self.book.folders.keep_transcript(transcript=model.transcript, name=self.name)
        is_answered = found.error is None and not interviewer.count_without_answer()
        verdict = (
            self.judge(outcome=found.result) if is_answered else LookVerdict.NO_ANSWER
        )
        self.book.write(
            path=path,
            result={
                GateKey.VERDICT: verdict,
                GateKey.NOT_FINISHED: found.fault,
                GateKey.MEASURED: found.result,
                GateKey.USAGE: vars(model.usage),
            },
        )
        return f"{self.name}: {verdict}"
