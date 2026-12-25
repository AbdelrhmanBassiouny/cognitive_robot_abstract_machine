"""
Compares the engine with plain Python over the rules saved for the rule questions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import Any

from comparing import Comparison
from krrood.entity_query_language.rdr.observer import classify_case
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from plain_rules import PlainRules
from practice_cases import PracticeCase

# %% asking about one case at a time


def number_by_first_use(*, names: list[Any]) -> list[int]:
    """
    :param names: Names, such as which rule decided about each case.
    :return: The same with numbers in the order in which the names come up, so that two
        ways of naming can be compared.
    """
    numbers: dict[Any, int] = {}
    return [numbers.setdefault(name, len(numbers)) for name in names]


@dataclass(kw_only=True)
class SavedRulesComparison:
    """
    Compares what saved rules conclude for every stored case.
    """

    cases: list[PracticeCase]
    """
    The stored cases.
    """

    conclusions: Comparison = field(
        default_factory=lambda: Comparison(about="conclusions of the saved rules")
    )
    """
    What is concluded.
    """

    deciding_rules: Comparison = field(
        default_factory=lambda: Comparison(about="the rule that decides")
    )
    """
    Which rule decides, told by the cases that share it.
    """

    single_rows: Comparison = field(
        default_factory=lambda: Comparison(about="rows given for one case, against one")
    )
    """
    How many rows the query gives when it is asked about one case, where one is right
    for a case with a conclusion.
    """

    single_conclusions: Comparison = field(
        default_factory=lambda: Comparison(
            about="conclusions drawn for one case, against one"
        )
    )
    """
    How many different conclusions the engine draws for one case.
    """

    def compare(
        self, *, engine: EQLSingleClassRDR, plain: PlainRules, name: str
    ) -> None:
        """
        :param engine: Some rules in the engine.
        :param plain: The same rules in plain Python.
        :param name: What they are called.
        """
        traces = [engine.trace_classification(case=one.case) for one in self.cases]
        counting = [plain.find_counting(case=one.case) for one in self.cases]
        for position, (trace, rule) in enumerate(zip(traces, counting)):
            self.conclusions.compare(
                engine=None if trace.conclusion is ... else trace.conclusion.name,
                plain=None if rule is None else rule.conclusion,
                question=f"{name}, case {position}",
            )
        numbers = number_by_first_use(names=[one.firing_anchor_id for one in traces])
        others = number_by_first_use(names=[id(one) for one in counting])
        for position, (number, other) in enumerate(zip(numbers, others)):
            self.deciding_rules.compare(
                engine=number, plain=other, question=f"{name}, case {position}"
            )

    def count_rows(
        self, *, engine: EQLSingleClassRDR, plain: PlainRules, name: str
    ) -> None:
        """
        :param engine: Some rules in the engine.
        :param plain: The same rules in plain Python.
        :param name: What the rules are called.
        """
        for position, one in enumerate(self.cases):
            wanted = 0 if plain.find_counting(case=one.case) is None else 1
            question = f"{name}, case {position}"
            observer = classify_case(
                engine.query, engine.case_variable, engine.conclusion_variable, one.case
            )
            self.single_conclusions.compare(
                engine=len(observer.distinct_conclusions),
                plain=wanted,
                question=question,
            )
            engine.case_variable._update_domain_(domain=[one.case])
            self.single_rows.compare(
                engine=len(engine.query.tolist()), plain=wanted, question=question
            )

    @property
    def all(self) -> list[Comparison]:
        """
        Everything that was compared.
        """
        return [
            self.conclusions,
            self.deciding_rules,
            self.single_conclusions,
            self.single_rows,
        ]
