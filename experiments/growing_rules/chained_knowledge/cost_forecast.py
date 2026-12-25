"""
Works out before step 4 of the gate what everything that is still to come will cost,
from what the calls of step 2 really cost.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

from typing_extensions import Any

from asking import AskingStep
from chained_lots import ChainedLot, KnowledgeSize
from chained_runs import PlannedRun, SolutionMaker
from chained_settings import Settings, SettingsToTry
from chained_solutions import Solution
from count import SolutionName
from gate_model import GateBook, GateKey, GateStep, GateVerdict
from language_model import Usage
from made_up_model import MadeUpProgram, RightAnswers
from money import MoneyPurpose, PaidModelMaker
from notes_solution import NotesInOrder
from recording import DecisionRecorder
from written_solution import WrittenKnowledge

# %% counting without paying


@dataclass(kw_only=True)
class CountedQuestions:
    """
    How much a solution asks when every answer is right at once.
    """

    usages: dict[AskingStep, Usage]
    """
    The calls and tokens of each step of asking.
    """

    most_characters: int
    """
    How long the longest question is with its instructions.
    """

    solution: Solution
    """
    The solution that asked.
    """


@dataclass(kw_only=True)
class QuestionCounter:
    """
    Lets a solution ask a made up model, which costs nothing.
    """

    lot: ChainedLot
    """
    The practice lot that stands for every other one.
    """

    def count(
        self,
        *,
        run: PlannedRun,
        settings: Settings,
        only_faults: bool,
        smaller: Solution | None = None,
    ) -> CountedQuestions:
        """
        :param run: Which solution at which size.
        :param settings: Its settings.
        :param only_faults: Whether it only looks for faults, as in the gate.
        :param smaller: The same solution with fewer entries, whose work is used again,
            ``None`` for none.
        :return: What it asks.
        """
        model = MadeUpProgram(
            name="made up",
            effort="none",
            most_dollars=float("inf"),
            answers=RightAnswers(lot=self.lot),
            dollars_for_call=0.0,
        )
        solution = SolutionMaker(lot=self.lot, language_model=model).make(
            name=run.name, size=run.size, settings=settings
        )
        if smaller is not None:
            solution.take_over(state=smaller.describe_state())
        solution.prepare()
        is_written = isinstance(solution, WrittenKnowledge)
        # A program finds the faults and decides the failures in what is written.
        if not is_written:
            solution.find_faults()
        if not only_faults:
            self.ask_the_rest(solution=solution, is_written=is_written)
        interviewer = solution.interviewer
        return CountedQuestions(
            usages={step: interviewer.add_up(steps={step}) for step in AskingStep},
            most_characters=max(len(one) + len(other) for one, other in model.asked),
            solution=solution,
        )

    def ask_the_rest(self, *, solution: Solution, is_written: bool) -> None:
        """
        :param solution: A solution that has looked for faults.
        :param is_written: Whether a program decides the failures.
        """
        if not is_written:
            recorder = DecisionRecorder(lot=self.lot, size=KnowledgeSize.LARGE)
            solution.decide(cases=recorder.cases)
        if isinstance(solution, NotesInOrder):
            solution.make_guard()
        solution.examine(newcomers=self.lot.newcomers)


# %% what a call really costs


@dataclass(kw_only=True)
class RealPrices:
    """
    What the kept try of step 2 has cost, compared with the same questions counted.
    """

    real: dict[AskingStep, Usage]
    """
    What each step of asking really needed, corrections and look-ups included.
    """

    counted: dict[AskingStep, Usage]
    """
    What the same questions need when every answer is right at once.
    """

    dollars_for_output: float
    """
    For a million tokens that the language model writes.
    """

    is_written: bool
    """
    Whether the solution only asks for entries in its form.
    """

    def estimate(self, *, step: AskingStep, usage: Usage) -> float:
        """
        Reading costs in proportion to what is read.

        Writing entries or cards costs in proportion to them, and every other answer as
        much as one about faults.

        :param step: A step of asking.
        :param usage: What it needs when every answer is right at once.
        :return: What it will cost.
        """
        is_writing = self.is_written or step is AskingStep.PREPARE
        like = AskingStep.PREPARE if is_writing else AskingStep.FAULTS
        real, counted = self.real[like], self.counted[like]
        if not usage.calls:
            return 0.0
        written = real.output_tokens * self.dollars_for_output / 1e6
        read = real.dollars - written
        share = (
            usage.output_tokens / counted.output_tokens
            if is_writing
            else usage.calls / counted.calls
        )
        return read * usage.input_tokens / counted.input_tokens + written * share


# %% everything that is still to come


@dataclass(kw_only=True)
class CostForecast:
    """
    Compares what is still to come with the money that is left.
    """

    models: PaidModelMaker
    """
    Knows the prices and the ledger.
    """

    book: GateBook
    """
    Knows what step 2 has shown.
    """

    tried_lot: ChainedLot = field(
        default_factory=lambda: ChainedLot.load(lot_number=101)
    )
    """
    The practice lot of step 2.
    """

    lot: ChainedLot = field(default_factory=lambda: ChainedLot.load(lot_number=102))
    """
    The practice lot of step 4, which also stands for the lots that count.
    """

    count_of_lots: int = 3
    """
    How many lots count.
    """

    @cached_property
    def settings(self) -> dict[SolutionName, Settings]:
        """
        The kept settings of each solution.
        """
        return {
            name: self.book.read_settings(solution=name)
            for name in SettingsToTry.load().changes
        }

    @cached_property
    def real_prices(self) -> dict[SolutionName, RealPrices]:
        """
        What the calls of each solution really cost.
        """
        counter = QuestionCounter(lot=self.tried_lot)
        found = {}
        for name, settings in self.settings.items():
            counted = counter.count(
                run=PlannedRun(name=name, size=KnowledgeSize.SMALL),
                settings=settings,
                only_faults=True,
            )
            best = self.book.read_best_try(solution=name)
            found[name] = RealPrices(
                real={
                    AskingStep(step): Usage(**one)
                    for step, one in best[GateKey.USAGE].items()
                },
                counted=counted.usages,
                dollars_for_output=self.models.prices.dollars_for_output,
                is_written=isinstance(counted.solution, WrittenKnowledge),
            )
        return found

    def estimate(self, *, name: SolutionName, counted: CountedQuestions) -> float:
        """
        :param name: A solution.
        :param counted: What it asks.
        :return: What that will cost.
        """
        prices = self.real_prices[name]
        return sum(
            prices.estimate(step=step, usage=usage)
            for step, usage in counted.usages.items()
        )

    def find_most_for_a_call(
        self, *, name: SolutionName, counted: CountedQuestions
    ) -> float:
        """
        :param name: A solution.
        :param counted: What a solution asks.
        :return: What has to be put aside for its longest question.
        """
        return self.models.prices.find_most_dollars(
            characters=counted.most_characters,
            output_tokens=self.models.find_longest_reply(solution=name),
        )

    # %% the two parts

    @cached_property
    def step_4(self) -> tuple[float, float]:
        """
        What step 4 will cost, and what has to be put aside for its longest call.
        """
        name = SolutionName.NOTES
        counted = QuestionCounter(lot=self.lot).count(
            run=PlannedRun(name=name, size=KnowledgeSize.LARGE),
            settings=self.settings[name],
            only_faults=True,
        )
        return (
            self.estimate(name=name, counted=counted),
            self.find_most_for_a_call(name=name, counted=counted),
        )

    @cached_property
    def counted_lot(self) -> tuple[dict[str, float], float]:
        """
        What each planned run with one lot will cost, and what has to be put aside for
        the longest call.
        """
        counter = QuestionCounter(lot=self.lot)
        dollars: dict[str, float] = {}
        most = 0.0
        before: dict[SolutionName, Solution] = {}
        for run in PlannedRun.list_all():
            counted = counter.count(
                run=run,
                settings=self.settings[run.name],
                only_faults=False,
                smaller=before.get(run.name),
            )
            before[run.name] = counted.solution
            dollars[f"{run.name} with {int(run.size)}"] = self.estimate(
                name=run.name, counted=counted
            )
            most = max(most, self.find_most_for_a_call(name=run.name, counted=counted))
        return dollars, most

    # %% the comparison

    def compare(
        self, *, purpose: MoneyPurpose, dollars: float, most_for_a_call: float
    ) -> dict[str, Any]:
        """
        :param purpose: What money is for.
        :param dollars: What is still to come for it.
        :param most_for_a_call: What has to be left for the last call.
        :return: The comparison with what is left.
        """
        spent = self.models.ledger.find_spending(purpose=purpose).spent
        return {
            "limit": purpose.most_dollars,
            "spent": round(spent, 2),
            "to_come": round(dollars, 2),
            "put_aside_for_the_last_call": round(most_for_a_call, 2),
            "fits": spent + dollars + most_for_a_call <= purpose.most_dollars,
        }

    def carry_out(self) -> str:
        """
        Write down the forecast; it can be made again, since it costs nothing.

        :return: What came out, in one line.
        :raises TooEarlyError: When step 2 or 3 is not passed.
        """
        self.book.check_order(step=GateStep.FORECAST)
        is_later = self.book.change is not None
        step_3 = MoneyPurpose.AFTER_CHANGE if is_later else MoneyPurpose.NOT_IMPOSSIBLE
        step_3_dollars = self.models.ledger.find_spending(purpose=step_3).spent
        step_4_dollars, most = self.step_4
        by_run, most_counted = self.counted_lot
        # Step 5 would need steps 3 and 4 once more.
        once_more = step_4_dollars if is_later else step_3_dollars + step_4_dollars
        parts = {
            GateStep.DIFFICULTY: (MoneyPurpose.DIFFICULTY, step_4_dollars, most),
            "after_change": (MoneyPurpose.AFTER_CHANGE, once_more, most),
            "counted": (
                MoneyPurpose.COUNTED,
                self.count_of_lots * sum(by_run.values()),
                most_counted,
            ),
        }
        if is_later:
            del parts[GateStep.DIFFICULTY]
        compared = {
            name: self.compare(purpose=purpose, dollars=dollars, most_for_a_call=aside)
            for name, (purpose, dollars, aside) in parts.items()
        }
        fits = all(one["fits"] for one in compared.values())
        path = self.book.find_path(step=GateStep.FORECAST, is_after_change=is_later)
        self.book.write(
            path=path,
            result={
                GateKey.VERDICT: GateVerdict.PASSED if fits else GateVerdict.NOT_PASSED,
                GateKey.MEASURED: compared,
                "one_counted_lot": {
                    name: round(dollars, 2) for name, dollars in by_run.items()
                },
            },
        )
        if fits:
            return f"{path.stem}: everything fits"
        missing = [name for name, one in compared.items() if not one["fits"]]
        return f"{path.stem}: STOP and ask, too little money for {', '.join(missing)}"
