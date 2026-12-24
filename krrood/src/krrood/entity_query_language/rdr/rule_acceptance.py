"""
The checks a new rule has to pass before it joins the rule tree.

A :class:`RecordedCases` keeps every case whose conclusion is known, where the rule tree
itself keeps one corner case per rule. :class:`RuleAcceptance` reads them to tell whether
a condition would do harm, before anything is inserted.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import TYPE_CHECKING, Any, Self

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.rdr.exceptions import (
    ChangesRecordedConclusion,
    RuleObjection,
    UnknownCaseNumber,
)

if TYPE_CHECKING:
    from krrood.entity_query_language.rdr.interface import CaseContext
    from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR

# %% the cases seen so far


@dataclass(kw_only=True, frozen=True)
class RecordedCase:
    """
    A case whose conclusion is known.
    """

    number: int
    """
    The number it is referred to by, which no other case of the same record had before.
    """

    case: Any
    """
    The case.
    """

    conclusion: Any
    """
    What the rules have to conclude for it.
    """


@dataclass(kw_only=True)
class RecordedCases:
    """
    Every case the rules have to keep their conclusion for, oldest first.
    """

    entries: list[RecordedCase] = field(default_factory=list)
    """
    The cases that count now.
    """

    next_number: int = field(init=False, default=1)
    """
    The number the next new case gets.
    """

    @classmethod
    def from_pairs(cls, *, pairs: list[tuple[Any, Any]]) -> Self:
        """
        :param pairs: Cases, each with its conclusion.
        :return: The cases, numbered in their order.
        """
        recorded = cls()
        for case, conclusion in pairs:
            recorded.record(case=case, conclusion=conclusion)
        return recorded

    def record(self, *, case: Any, conclusion: Any) -> RecordedCase:
        """
        Remember the conclusion of a case, replacing what was recorded for the same
        object.

        :param case: The case.
        :param conclusion: What the rules have to conclude for it.
        :return: The recorded case.
        """
        for position, entry in enumerate(self.entries):
            if entry.case is case:
                self.entries[position] = RecordedCase(
                    number=entry.number, case=case, conclusion=conclusion
                )
                return self.entries[position]
        entry = RecordedCase(number=self.next_number, case=case, conclusion=conclusion)
        self.next_number += 1
        self.entries.append(entry)
        return entry

    def find(self, *, number: int) -> RecordedCase:
        """
        :param number: The number of a case.
        :return: The case.
        :raises UnknownCaseNumber: When no recorded case has that number.
        """
        for entry in self.entries:
            if entry.number == number:
                return entry
        raise UnknownCaseNumber(
            number=number, known_numbers=[entry.number for entry in self.entries]
        )

    def find_changed(self, *, rdr: EQLSingleClassRDR) -> list[RecordedCase]:
        """
        Replay every case.

        :param rdr: The rules to classify them with.
        :return: The cases for which the rules conclude something else than recorded.
        """
        return [
            entry
            for entry in self.entries
            if rdr.classify(entry.case) != entry.conclusion
        ]


# %% judging a rule


@dataclass(kw_only=True, frozen=True)
class RuleAcceptance:
    """
    Tells whether a rule may join the rule tree.

    A rule has to hold for the case it is written for, must not hold for the corner case
    of the rule it corrects, and must keep the conclusion of every recorded case.
    """

    rdr: EQLSingleClassRDR
    """
    The rules the new one would join.
    """

    recorded_cases: RecordedCases
    """
    The cases whose conclusion has to stay.
    """

    def find_objection(
        self, *, context: CaseContext, condition: SymbolicExpression
    ) -> RuleObjection | None:
        """
        :param context: The case the rule is written for.
        :param condition: The condition the rule would fire on.
        :return: The first reason not to accept the rule, or ``None``.
        """
        objection = context.find_own_case_objection(condition=condition)
        if objection is not None:
            return objection
        for entry in self.recorded_cases.entries:
            if self.changes_conclusion(
                context=context, condition=condition, entry=entry
            ):
                return ChangesRecordedConclusion(
                    example=entry.case, case_number=entry.number
                )
        return None

    def changes_conclusion(
        self,
        *,
        context: CaseContext,
        condition: SymbolicExpression,
        entry: RecordedCase,
    ) -> bool:
        """
        :param context: The case the rule is written for.
        :param condition: The condition the rule would fire on.
        :param entry: A recorded case.
        :return: Whether it is another case that has its recorded conclusion now and
            would lose it.
        """
        return (
            entry.case is not context.case_instance
            and entry.conclusion == context.current_conclusion
            and entry.conclusion != context.target_conclusion
            and context.holds_for(condition=condition, case=entry.case)
            and self.is_reached_by(context=context, case=entry.case)
        )

    def is_reached_by(self, *, context: CaseContext, case: Any) -> bool:
        """
        :param context: The case a rule is written for.
        :param case: Another case.
        :return: Whether the rule would be asked about the other case, which is so when
            the same rule fires for both or none fires for either.
        """
        if self.rdr.query is None:
            return True
        return (
            self.rdr.trace_classification(case=case).firing_anchor_id
            == context.trace.firing_anchor_id
        )
