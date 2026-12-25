"""
Steps 2 to 5 of the gate, for which a language model is asked.
"""

from __future__ import annotations

import itertools
import json
import random
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from typing_extensions import Any

from asking import AskingStep, Interviewer, Task
from attempts import Attempt
from chained_entries import ChainedEntry
from chained_exceptions import MoneySpentError, NothingFitsError, TooEarlyError
from chained_lots import ChainedLot, KnowledgeSize
from chained_prompts import ChainedPrompt, describe_entries
from chained_runs import ChainedRun, RunFolders, SolutionMaker
from chained_scoring import AlarmJudge, JudgedFault
from chained_settings import Settings, SettingsToTry
from count import SolutionName
from language_model import LanguageModel
from money import MoneyPurpose, PaidModelMaker
from replies import AlarmReader
from statements import Statements
from truth import Fault, Truth

# %% what is written down


class GateStep(StrEnum):
    """
    The steps, by the name under which their results are written down.
    """

    SETTINGS = "settings"
    """
    Step 2: the best settings of each solution.
    """

    NOT_IMPOSSIBLE = "not_impossible"
    """
    Step 3: whether the model sees each fault among twelve entries.
    """

    FORECAST = "forecast"
    """
    Before step 4: whether the money is enough for everything that is still to come.
    """

    DIFFICULTY = "difficulty"
    """
    Step 4: whether the task is neither too easy nor impossible for the notes.
    """


class GateKey(StrEnum):
    """
    The parts of what a step writes down.
    """

    VERDICT = "verdict"
    """
    How the step came out.
    """

    BEST = "best"
    """
    The best settings, ``None`` when no try was finished.
    """

    TRIES = "tries"
    """
    Everything that was tried.
    """

    CHANGED = "changed"
    """
    What was changed about the task before the step was done again.
    """

    MEASURED = "measured"
    """
    What came out.
    """

    NOT_FINISHED = "not_finished"
    """
    Why something was not finished.
    """

    WITHOUT_ANSWER = "without_answer"
    """
    How many interviews ended without an answer.
    """

    USAGE = "usage"
    """
    What each step of asking has cost.
    """


class GateVerdict(StrEnum):
    """
    How a step of the gate can come out.
    """

    PASSED = "passed"
    """
    Everything came out as it has to.
    """

    NOT_PASSED = "not passed"
    """
    Something did not.
    """

    NOT_DECIDED = "not decided"
    """
    The money ended the step, so nobody knows; nothing further may begin.
    """


@dataclass(kw_only=True)
class GateBook:
    """
    What the steps of the gate have shown so far, and what may come next.
    """

    folders: RunFolders = field(default_factory=RunFolders)
    """
    Where it is written down.
    """

    change: str | None = None
    """
    What was changed about the task before steps 3 and 4 are done once more, ``None``
    when they are done for the first time.
    """

    def find_path(self, *, step: GateStep, is_after_change: bool) -> Path:
        """
        :param step: Step 3 or 4.
        :param is_after_change: Whether the one after the change is meant.
        :return: Where its result is written down.
        """
        name = f"{step}_after_change" if is_after_change else step
        return self.folders.gate / f"{name}.json"

    def find_settings_path(self, *, solution: SolutionName) -> Path:
        """
        :param solution: A solution with prompts of its own.
        :return: Where the search for its settings is written down.
        """
        return self.folders.gate / f"{GateStep.SETTINGS}_{solution}.json"

    @staticmethod
    def write(*, path: Path, result: dict[str, Any]) -> None:
        """
        :param path: Where.
        :param result: What came out.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=1) + "\n")

    def read_verdict(
        self, *, step: GateStep, is_after_change: bool
    ) -> GateVerdict | None:
        """
        :param step: Step 3, the forecast or step 4.
        :param is_after_change: Whether the one after the change is meant.
        :return: How it came out, ``None`` when it was not done.
        """
        path = self.find_path(step=step, is_after_change=is_after_change)
        if not path.exists():
            return None
        return GateVerdict(json.loads(path.read_text())[GateKey.VERDICT])

    def read_settings(self, *, solution: SolutionName) -> Settings:
        """
        :param solution: A solution with prompts of its own.
        :return: Its best settings.
        :raises TooEarlyError: When they were not searched to the end.
        """
        path = self.find_settings_path(solution=solution)
        best = json.loads(path.read_text())[GateKey.BEST] if path.exists() else None
        if best is None:
            raise TooEarlyError(
                step="everything after step 2",
                missing=f"there are no best settings of {solution}",
            )
        return SettingsToTry.make_first(solution=solution).change(changes=best)

    def read_best_try(self, *, solution: SolutionName) -> dict[str, Any]:
        """
        :param solution: A solution with prompts of its own, whose settings were searched
            to the end.
        :return: Everything about the try that was kept.
        """
        path = self.find_settings_path(solution=solution)
        written = json.loads(path.read_text())
        return next(
            one
            for one in written[GateKey.TRIES]
            if one["settings"] == written[GateKey.BEST]
        )

    # %% what may come next

    def check_order(self, *, step: GateStep) -> None:
        """
        :param step: Step 3, the forecast or step 4, which is about to begin.
        :raises TooEarlyError: When something else has to come first.
        """
        for solution in SettingsToTry.load().changes:
            self.read_settings(solution=solution)
        is_later = self.change is not None
        first = [
            self.read_verdict(step=one, is_after_change=False)
            for one in (GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY)
        ]
        if is_later and GateVerdict.NOT_PASSED not in first:
            raise TooEarlyError(
                step="step 5", missing="neither step 3 nor step 4 has failed"
            )
        order = [GateStep.NOT_IMPOSSIBLE, GateStep.FORECAST, GateStep.DIFFICULTY]
        for before in order[: order.index(step)]:
            verdict = self.read_verdict(step=before, is_after_change=is_later)
            if verdict is not GateVerdict.PASSED:
                raise TooEarlyError(
                    step=step, missing=f"{before} is {verdict or 'not done'}"
                )

    def check_counted(self) -> None:
        """
        :raises TooEarlyError: When the gate is not passed.
        """
        rounds = [
            [
                self.read_verdict(step=step, is_after_change=is_later)
                for step in (GateStep.NOT_IMPOSSIBLE, GateStep.DIFFICULTY)
            ]
            for is_later in (False, True)
        ]
        if [GateVerdict.PASSED] * 2 not in rounds:
            raise TooEarlyError(step="a counted run", missing="the gate is not passed")


# %% step 2


@dataclass(kw_only=True)
class SettingsSearch:
    """
    Tries settings of one solution with the smaller practice knowledge until its money
    is gone or two tries in a row were not better.
    """

    solution: SolutionName
    """
    The solution.
    """

    models: PaidModelMaker
    """
    Makes the language model.
    """

    book: GateBook
    """
    Where every try is written down.
    """

    to_try: SettingsToTry = field(default_factory=SettingsToTry.load)
    """
    What is tried.
    """

    lot: ChainedLot = field(default_factory=lambda: ChainedLot.load(lot_number=101))
    """
    The practice lot.
    """

    most_misses: int = 2
    """
    After how many tries in a row that were not better the search ends.
    """

    tries: list[dict[str, Any]] = field(default_factory=list)
    """
    Everything that was tried, that of an interrupted search included.
    """

    @property
    def path(self) -> Path:
        """
        Where the search is written down.
        """
        return self.book.find_settings_path(solution=self.solution)

    @property
    def purpose(self) -> MoneyPurpose:
        """
        Whose money is used.
        """
        return {
            SolutionName.MODEL_ALONE: MoneyPurpose.SETTINGS_MODEL_ALONE,
            SolutionName.NOTES: MoneyPurpose.SETTINGS_NOTES,
            SolutionName.PYTHON: MoneyPurpose.SETTINGS_PYTHON,
            SolutionName.RULES: MoneyPurpose.SETTINGS_RULES,
        }[self.solution]

    def search(self) -> str:
        """
        :return: What came out, in one line.
        """
        if self.path.exists():
            self.tries = json.loads(self.path.read_text())[GateKey.TRIES]
        changes = self.to_try.changes[self.solution]
        while len(self.tries) < len(changes) and not self.is_over:
            self.tries.append(self.make_try(changes=changes[len(self.tries)]))
            self.write(is_finished=False)
        self.write(is_finished=True)
        return f"{self.solution}: best settings {self.best and self.best['settings']}"

    @property
    def best(self) -> dict[str, Any] | None:
        """
        The finished try with the highest main measure, the cheaper one of two equal.
        """
        finished = [one for one in self.tries if GateKey.NOT_FINISHED not in one]
        return max(
            finished,
            key=lambda one: (one["outcome"]["main_measure"], -one["dollars"]),
            default=None,
        )

    @property
    def is_over(self) -> bool:
        """
        Whether the money is gone or enough tries were not better.
        """
        if self.tries and GateKey.NOT_FINISHED in self.tries[-1]:
            return True
        since_best = self.tries[::-1].index(self.best) if self.tries else 0
        return since_best >= self.most_misses

    def make_try(self, *, changes: dict[str, Any]) -> dict[str, Any]:
        """
        :param changes: What is changed about the best settings so far.
        :return: What came out.
        """
        first = SettingsToTry.make_first(solution=self.solution)
        start = first.change(changes=self.best["settings"]) if self.best else first
        settings = start.change(changes=changes)
        model = self.models.make(
            purpose=self.purpose,
            most_output_tokens=self.models.find_longest_reply(solution=self.solution),
        )
        name = f"{GateStep.SETTINGS}_{self.solution}_{len(self.tries) + 1}"
        model.transcript = self.book.folders.start_transcript(name=name)
        run = ChainedRun(
            maker=SolutionMaker(lot=self.lot, language_model=model),
            name=self.solution,
            size=KnowledgeSize.SMALL,
            settings=settings,
            folders=self.book.folders,
        )
        described = {"changes": changes, "settings": settings.describe()}
        found = finish_or_run_out(
            work=lambda: run.sum_up(lines=run.record_only_faults())
        )
        self.book.folders.keep_transcript(transcript=model.transcript, name=name)
        described["dollars"] = round(model.usage.dollars, 4)
        if found.error is not None:
            return described | {GateKey.NOT_FINISHED: found.fault}
        interviewer = run.solution.interviewer
        usages = {step: interviewer.add_up(steps={step}) for step in AskingStep}
        return described | {
            "outcome": found.result,
            GateKey.WITHOUT_ANSWER: interviewer.count_without_answer(),
            GateKey.USAGE: {step: vars(one) for step, one in usages.items()},
        }

    def write(self, *, is_finished: bool) -> None:
        """
        :param is_finished: Whether nothing more will be tried.
        """
        best = self.best["settings"] if self.best and is_finished else None
        self.book.write(
            path=self.path, result={GateKey.BEST: best, GateKey.TRIES: self.tries}
        )


def finish_or_run_out(*, work: Callable[[], dict[str, Any]]) -> Attempt[dict[str, Any]]:
    """
    :param work: Something that asks a language model.
    :return: What came out, or that the money was not enough; everything else that goes
        wrong is raised.
    """
    return Attempt.make(work=work, expected=MoneySpentError)


# %% step 3


@dataclass(kw_only=True, frozen=True)
class SmallGroup:
    """
    A few entries among which exactly one thing is wrong.
    """

    fault: Fault
    """
    The fault.
    """

    entries: list[ChainedEntry]
    """
    The entries in the order in which they came.
    """


@dataclass(kw_only=True)
class SmallGroupDrawer:
    """
    Puts each planted fault of a lot among a few entries that are right.
    """

    lot: ChainedLot
    """
    The lot.
    """

    entries_in_group: int = 12
    """
    How many entries there are in a group, those of the fault included.
    """

    def draw(self) -> list[SmallGroup]:
        """
        :return: One group for each planted fault, in a drawn order.
        """
        draws = random.Random(f"small groups of lot {self.lot.lot_number}")
        groups = [
            self.fill_up(fault=fault, draws=draws) for fault in self.lot.drawn.faults
        ]
        draws.shuffle(groups)
        return groups

    def fill_up(self, *, fault: Fault, draws: random.Random) -> SmallGroup:
        """
        :param fault: A planted fault.
        :param draws: Where chance comes from.
        :return: Its entries with others, half of them from the same stations, as long
            as nothing else becomes wrong by them.
        """
        everything = self.lot.take(size=KnowledgeSize.LARGE)
        stations = {
            self.lot.drawn.statements[number].station for number in fault.entries
        } - {None}
        others = [one for one in everything if one.number not in fault.entries]
        near = [one for one in others if one.said.station in stations]
        missing = self.entries_in_group - len(fault.entries)
        chosen = set(fault.entries)
        for some, most in ((near, missing // 2), (others, missing)):
            for one in draws.sample(some, len(some)):
                if len(chosen) >= len(fault.entries) + most:
                    break
                if self.is_only_fault(fault=fault, numbers=chosen | {one.number}):
                    chosen.add(one.number)
        if len(chosen) < self.entries_in_group:
            raise NothingFitsError(
                lot_number=self.lot.lot_number,
                wanted=f"a small group around {sorted(fault.entries)}",
            )
        return SmallGroup(
            fault=fault, entries=[one for one in everything if one.number in chosen]
        )

    def is_only_fault(self, *, fault: Fault, numbers: set[int]) -> bool:
        """
        :param fault: A fault.
        :param numbers: The numbers of some entries, its own included.
        :return: Whether nothing else is wrong with them.
        """
        statements = self.lot.drawn.statements
        said = Statements(by_number={one: statements[one] for one in sorted(numbers)})
        found = Truth(said=said).find_everything()
        return {(one.kind, one.ends) for one in found} == {(fault.kind, fault.ends)}


@dataclass(kw_only=True)
class SmallGroupsCheck:
    """
    Asks whether the language model sees each fault when it need not look for the
    entries.
    """

    language_model: LanguageModel
    """
    Who is asked.
    """

    lots: list[ChainedLot]
    """
    The practice lots.
    """

    groups_at_once: int = 4
    """
    How many groups it gets together.
    """

    fewest_found_at_depth: int = 14
    """
    How many faults of each depth it has to find, of 16 in two lots.
    """

    smallest_share: float = 90.0
    """
    How many of 100 faults of all depths it has to find.
    """

    def make_tasks(self, *, groups: list[SmallGroup]) -> list[Task]:
        """
        :param groups: The groups of one lot.
        :return: The tasks to find what is wrong within each.
        """
        return [
            self.make_task(groups=some)
            for some in itertools.batched(groups, self.groups_at_once)
        ]

    def make_task(self, *, groups: tuple[SmallGroup, ...]) -> Task:
        """
        :param groups: Some groups.
        :return: The task to find what is wrong within each.
        """
        known = {entry.number for group in groups for entry in group.entries}
        return Task(
            instructions=ChainedPrompt.FIND_IN_SMALL_GROUPS.fill_in(
                group_count=len(groups)
            ),
            question="\n\n".join(
                f"Group {place}:\n{describe_entries(entries=group.entries)}"
                for place, group in enumerate(groups, 1)
            ),
            find_fault=AlarmReader(known=known).find_fault,
        )

    def judge_lot(self, *, lot: ChainedLot) -> tuple[list[JudgedFault], int]:
        """
        :param lot: A practice lot.
        :return: What became of each fault, and the number of false alarms.
        """
        groups = SmallGroupDrawer(lot=lot).draw()
        interviewer = Interviewer(language_model=self.language_model)
        held = interviewer.hold_all(
            step=AskingStep.FAULTS, tasks=self.make_tasks(groups=groups)
        )
        reader = AlarmReader(known={one.number for one in lot.entries})
        alarms = [one.alarm for some in held for one in reader.read(reply=some.reply)]
        planted = [group.fault for group in groups]
        judge = AlarmJudge(planted=planted, everything=planted)
        judged = judge.judge_alarms(alarms=alarms)
        return judge.judge_faults(judged=judged), sum(one.is_false for one in judged)

    def measure(self) -> dict[str, Any]:
        """
        :return: How many faults were found, by depth and together.
        """
        judged = [self.judge_lot(lot=lot) for lot in self.lots]
        faults = [one for some, _ in judged for one in some]
        planted = Counter(one.fault.depth for one in faults)
        found = Counter(one.fault.depth for one in faults if one.alarm is not None)
        return {
            "found_by_depth": {str(depth): found[depth] for depth in sorted(planted)},
            "planted_by_depth": {
                str(depth): planted[depth] for depth in sorted(planted)
            },
            "found_of_100": 100 * found.total() / planted.total(),
            "false_alarms": sum(false_alarms for _, false_alarms in judged),
        }

    def is_passed(self, *, measured: dict[str, Any]) -> bool:
        """
        :param measured: What :meth:`measure` returned.
        :return: Whether enough was found at every depth and together.
        """
        return (
            min(measured["found_by_depth"].values()) >= self.fewest_found_at_depth
            and measured["found_of_100"] >= self.smallest_share
        )


# %% step 4


@dataclass(kw_only=True)
class DifficultyCheck:
    """
    Asks whether there is room above and below the notes with the larger knowledge.
    """

    run: ChainedRun
    """
    The notes in their best setting with a practice lot.
    """

    smallest_shallow_share: float = 80.0
    """
    How many of 100 faults of depth 1 they have to find.
    """

    smallest_deep_share: float = 20.0
    """
    How many of 100 faults of depth 3 and 4 they have to find.
    """

    largest_deep_share: float = 85.0
    """
    How many they may find.
    """

    def measure(self) -> dict[str, Any]:
        """
        :return: What they found.
        """
        outcome = self.run.sum_up(lines=self.run.record_only_faults())
        return outcome | {
            "found_of_100_at_depth_1": self.find_share(outcome=outcome, depths=(1,)),
            "found_of_100_at_depths_3_and_4": self.find_share(
                outcome=outcome, depths=(3, 4)
            ),
        }

    @staticmethod
    def find_share(*, outcome: dict[str, Any], depths: tuple[int, ...]) -> float:
        """
        :param outcome: What came out.
        :param depths: Some depths.
        :return: How many of 100 faults of these depths were found.
        """
        found, planted = (
            sum(outcome[name][str(depth)] for depth in depths)
            for name in ("found_by_depth", "planted_by_depth")
        )
        return 100 * found / planted

    def is_passed(self, *, measured: dict[str, Any]) -> bool:
        """
        :param measured: What :meth:`measure` returned.
        :return: Whether it is neither too easy nor impossible.
        """
        deep = measured["found_of_100_at_depths_3_and_4"]
        return (
            measured["found_of_100_at_depth_1"] >= self.smallest_shallow_share
            and self.smallest_deep_share <= deep <= self.largest_deep_share
        )


# %% steps 3 to 5


@dataclass(kw_only=True)
class GateWithModel:
    """
    Carries out steps 3 and 4, for the first time or, as step 5, after a change.
    """

    models: PaidModelMaker
    """
    Makes the language model.
    """

    book: GateBook
    """
    Where the results are written down.
    """

    lot: ChainedLot = field(default_factory=lambda: ChainedLot.load(lot_number=102))
    """
    The practice lot of step 4.
    """

    small_group_lots: list[ChainedLot] = field(
        default_factory=lambda: [
            ChainedLot.load(lot_number=number) for number in (101, 102)
        ]
    )
    """
    The practice lots of step 3.
    """

    def make_check(self, *, step: GateStep) -> SmallGroupsCheck | DifficultyCheck:
        """
        :param step: Step 3 or 4.
        :return: What is to be checked, with the money for it.
        """
        purpose = {
            GateStep.NOT_IMPOSSIBLE: MoneyPurpose.NOT_IMPOSSIBLE,
            GateStep.DIFFICULTY: MoneyPurpose.DIFFICULTY,
        }[step]
        if self.book.change is not None:
            purpose = MoneyPurpose.AFTER_CHANGE
        if step is GateStep.NOT_IMPOSSIBLE:
            # Short answers are enough, and less has to be put aside for each call.
            model = self.models.make(purpose=purpose, most_output_tokens=12000)
            return SmallGroupsCheck(language_model=model, lots=self.small_group_lots)
        return DifficultyCheck(
            run=ChainedRun(
                maker=SolutionMaker(
                    lot=self.lot, language_model=self.models.make(purpose=purpose)
                ),
                name=SolutionName.NOTES,
                size=KnowledgeSize.LARGE,
                settings=self.book.read_settings(solution=SolutionName.NOTES),
                folders=self.book.folders,
            )
        )

    def carry_out(self, *, step: GateStep) -> str:
        """
        :param step: Step 3 or 4.
        :return: What came out, in one line.
        :raises TooEarlyError: When something else has to come first.
        """
        path = self.book.find_path(
            step=step, is_after_change=self.book.change is not None
        )
        if path.exists():
            return f"{path.stem} was done already"
        self.book.check_order(step=step)
        check = self.make_check(step=step)
        model = (
            check.language_model
            if isinstance(check, SmallGroupsCheck)
            else check.run.maker.language_model
        )
        model.transcript = self.book.folders.start_transcript(name=path.stem)
        found = finish_or_run_out(work=check.measure)
        self.book.folders.keep_transcript(transcript=model.transcript, name=path.stem)
        if found.error is not None:
            verdict = GateVerdict.NOT_DECIDED
        elif check.is_passed(measured=found.result):
            verdict = GateVerdict.PASSED
        else:
            verdict = GateVerdict.NOT_PASSED
        self.book.write(
            path=path,
            result={
                GateKey.VERDICT: verdict,
                GateKey.CHANGED: self.book.change,
                GateKey.NOT_FINISHED: found.fault,
                GateKey.MEASURED: found.result,
                "dollars": round(model.usage.dollars, 4),
            },
        )
        return f"{path.stem}: {verdict}"
