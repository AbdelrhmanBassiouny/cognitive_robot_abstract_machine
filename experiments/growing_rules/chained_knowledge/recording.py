"""
Compares what a solution said with what is true, and writes one line for each decision.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from functools import cached_property

from answers import FaultKind, NoPlan
from asking import AskingStep
from chained_lots import ChainedLot, KnowledgeSize
from chained_scoring import AlarmJudge, AlarmVerdict
from chained_solutions import Examination
from decision_lines import (
    AlarmLine,
    CaseLine,
    CaseOutcome,
    DecisionLine,
    FaultLine,
    FaultOutcome,
    NewcomerLine,
    NewcomerOutcome,
    UsageLine,
    WritingLine,
    WritingOutcome,
)
from entry_languages import MeaningComparison
from failures import Plan
from language_model import Usage
from notes_desk import LookUpLimit, NotesGuard
from replies import GivenAnswer, ReportedAlarm
from statements import LinkStatement
from station_runs import StationFailure
from written_solution import WrittenKnowledge


@dataclass(kw_only=True)
class DecisionRecorder:
    """
    Knows what is true of one lot at one size.
    """

    lot: ChainedLot
    """
    The lot.
    """

    size: KnowledgeSize
    """
    How many entries there are.
    """

    deepest_fault: int = LookUpLimit.deepest_fault
    """
    How many entries the deepest fault needs.
    """

    @cached_property
    def judge(self) -> AlarmJudge:
        """
        Judges alarms.
        """
        truth = self.lot.make_truth(size=self.size)
        return AlarmJudge(
            planted=self.lot.drawn.faults, everything=truth.find_everything()
        )

    @cached_property
    def cases(self) -> dict[int, StationFailure]:
        """
        The failures by number, without their right answers.
        """
        return {
            number: case.found for number, case in enumerate(self.lot.drawn.cases, 1)
        }

    # %% faults

    def record_faults(
        self, *, alarms: list[ReportedAlarm], is_shown: bool
    ) -> list[DecisionLine]:
        """
        :param alarms: What a solution called wrong.
        :param is_shown: Whether a program worked it out.
        :return: One line for each planted fault, and one for each alarm that found
            nothing new.
        """
        reasons = {one.alarm: one.because for one in alarms}
        judged = self.judge.judge_alarms(alarms=[one.alarm for one in alarms])
        faults = [
            FaultLine(
                decision=FaultOutcome.MISSED
                if one.alarm is None
                else FaultOutcome.FOUND,
                because="no alarm named the entries that clash"
                if one.alarm is None
                else reasons[one.alarm],
                fault=one.fault.kind,
                depth=one.fault.depth,
                entries=sorted(one.fault.entries),
                is_whole_chain_named=one.is_whole_chain_named,
                is_kind_named=one.is_kind_named,
                is_shown=is_shown and one.alarm is not None,
            )
            for one in self.judge.judge_faults(judged=judged)
        ]
        others = [
            AlarmLine(
                decision=one.verdict,
                because=reasons[one.alarm],
                fault=one.alarm.kind,
                entries=sorted(one.alarm.entries),
                is_false=one.is_false,
                depth=min(len(one.alarm.entries), self.deepest_fault),
            )
            for one in judged
            if one.verdict is not AlarmVerdict.FINDS
        ]
        return [*faults, *others]

    # %% failures

    def record_cases(
        self, *, answers: dict[int, GivenAnswer], is_shown: bool
    ) -> list[DecisionLine]:
        """
        :param answers: What a solution answered.
        :param is_shown: Whether a program worked it out.
        :return: One line for each failure.
        """
        missing = GivenAnswer(
            answer=CaseOutcome.NO_ANSWER, because="there was no answer that can be read"
        )
        return [
            self.record_case(
                number=number, given=answers.get(number, missing), is_shown=is_shown
            )
            for number in self.cases
        ]

    def record_case(
        self, *, number: int, given: GivenAnswer, is_shown: bool
    ) -> CaseLine:
        """
        :param number: The number of a failure.
        :param given: What was answered.
        :param is_shown: Whether a program worked it out.
        :return: The line about it.
        """
        right = self.lot.drawn.cases[number - 1].decision
        return CaseLine(
            decision=str(given.answer),
            because=given.because,
            case=number,
            right_answer=str(right.answer),
            depth=len(right.entries),
            is_near_limit=right.answer == NoPlan.NOT_CERTAIN,
            works_in_simulation=self.works(number=number, answer=given.answer),
            is_shown=is_shown and given.answer != CaseOutcome.NO_ANSWER,
        )

    def works(self, *, number: int, answer: str) -> bool:
        """
        :param number: The number of a failure.
        :param answer: What was answered.
        :return: Whether it is a plan that worked in the simulation.
        """
        return (
            answer in Plan.__members__
            and Plan[answer] in self.cases[number].solving_plans
        )

    # %% new entries

    def record_newcomers(
        self, *, examinations: dict[int, Examination], is_shown: bool
    ) -> list[DecisionLine]:
        """
        :param examinations: What a solution said of the entries that came at the end.
        :param is_shown: Whether a program checked them.
        :return: One line for each that was examined.
        """
        lines: list[DecisionLine] = []
        for newcomer in self.lot.drawn.newcomers:
            examination = examinations.get(newcomer.number)
            if examination is None:
                continue
            named = "; ".join(
                f"{one.alarm.kind} {sorted(one.alarm.entries)}: {one.because}"
                for one in examination.alarms
            )
            lines.append(
                NewcomerLine(
                    decision=NewcomerOutcome.FAULTY if named else NewcomerOutcome.RIGHT,
                    because=named or examination.because,
                    entry=newcomer.number,
                    right_answer=NewcomerOutcome.FAULTY
                    if newcomer.fault
                    else NewcomerOutcome.RIGHT,
                    depth=newcomer.depth,
                    seconds=round(examination.seconds, 1),
                    is_shown=is_shown,
                )
            )
        return lines

    # %% how entries were written

    def record_writing(self, *, solution: WrittenKnowledge) -> list[DecisionLine]:
        """
        :param solution: A solution that writes entries down.
        :return: For each entry whether it means what its sentence says.
        """
        language, comparison = solution.language, MeaningComparison()
        reference = language.read(
            text=language.writer.write(
                statements={one.number: one.said for one in solution.entries}
            )
        ).read_all()
        written = solution.read()
        lines: list[DecisionLine] = []
        for entry in solution.entries:
            is_same = entry.number in written and comparison.is_same(
                one=reference[entry.number], other=written[entry.number]
            )
            because = "a program compared it with what was drawn, for all failures"
            lines.append(
                WritingLine(
                    decision=WritingOutcome.FAITHFUL
                    if is_same
                    else WritingOutcome.WRONG,
                    because=solution.faults.get(entry.number, because),
                    entry=entry.number,
                    style=entry.style,
                )
            )
        return lines

    # %% costs

    @staticmethod
    def record_usage(*, usages: dict[AskingStep, Usage]) -> list[DecisionLine]:
        """
        :param usages: What each step needed.
        :return: One line for each step for which something was asked.
        """
        return [
            UsageLine(
                decision=step,
                because=f"{usage.calls} calls of the language model",
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                dollars=round(usage.dollars, 6),
                seconds=round(usage.seconds, 1),
            )
            for step, usage in usages.items()
            if usage.calls
        ]

    # %% the program behind the notes

    def put_guard_behind(
        self, *, lines: Iterable[DecisionLine], guard: NotesGuard
    ) -> list[DecisionLine]:
        """
        :param lines: The lines of the notes.
        :param guard: The program that stops plans.
        :return: The lines when it stands behind them.
        """
        return [self.guard_line(line=line, guard=guard) for line in lines]

    def guard_line(self, *, line: DecisionLine, guard: NotesGuard) -> DecisionLine:
        """
        :param line: A line of the notes.
        :param guard: The program that stops plans.
        :return: The line when it stands behind them: a forbidden plan that the notes
            missed is found when the guard would stop it.
        """
        match line:
            case FaultLine(decision=FaultOutcome.MISSED, fault=FaultKind.FORBIDDEN):
                if not self.is_stopped(line=line, guard=guard):
                    return line
                return replace(
                    line,
                    decision=FaultOutcome.FOUND,
                    because="the guard stops this plan where it would break something",
                    is_kind_named=True,
                    is_shown=True,
                )
            case CaseLine(case=number):
                found = self.cases[number]
                answer = guard.check(
                    answer=line.decision, station=found.station, failure=found.failure
                )
                if answer == line.decision:
                    return line
                return replace(
                    line,
                    decision=answer,
                    because=f"the guard stopped {line.decision}: it breaks this object",
                    works_in_simulation=self.works(number=number, answer=answer),
                )
        return line

    def is_stopped(self, *, line: FaultLine, guard: NotesGuard) -> bool:
        """
        :param line: A planted fault, a plan that breaks something.
        :param guard: The program that stops plans.
        :return: Whether its table names what breaks at the station where it happens.
        """
        [fault] = [
            one for one in self.lot.drawn.faults if sorted(one.entries) == line.entries
        ]
        said = [self.lot.drawn.statements[number] for number in fault.entries]
        models = {one.model for one in said if isinstance(one, LinkStatement)}
        stations = {one.station for one in said} - models - {None}
        breaking = {
            (one.kind, one.colour.name)
            for end in fault.ends
            for one in self.lot.drawn.statements[end].strengths
            if not one.bears
        }
        return all(breaking <= guard.weak.get(station, set()) for station in stations)
