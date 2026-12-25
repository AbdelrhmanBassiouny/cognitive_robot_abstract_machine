"""
Mimics of cases whose rule trees ask other rule trees, or themselves, what they conclude
while they are being evaluated.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import Any, Callable

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.factories import add, entity, variable
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rdr.observer import ConclusionObserver, classify_case

# %% case


@dataclass(kw_only=True, eq=False)
class NumberedCase:
    """
    A case that can ask a rule tree about itself and about the case before it.
    """

    number: int
    """
    The number rules tell cases apart by.
    """

    predecessor: NumberedCase | None = None
    """
    The case before this one, if any.
    """

    label: str | None = None
    """
    What a rule tree concludes.
    """

    def label_by(self, *, rule_tree: LabellingRuleTree) -> Any:
        """
        :param rule_tree: The rule tree to ask.
        :return: The label *rule_tree* concludes for this case.
        """
        return rule_tree.classify(case=self).conclusion

    def label_of_predecessor_by(self, *, rule_tree: LabellingRuleTree) -> Any:
        """
        :param rule_tree: The rule tree to ask.
        :return: The label *rule_tree* concludes for the predecessor, or ``None`` when
            there is none.
        """
        if self.predecessor is None:
            return None
        return self.predecessor.label_by(rule_tree=rule_tree)


# %% rule tree


@dataclass(kw_only=True, eq=False)
class LabellingRuleTree:
    """
    A rule tree that concludes the label of a :class:`NumberedCase`.
    """

    build_first_condition: Callable[[NumberedCase], SymbolicExpression]
    """
    Builds the condition of the first rule from the variable the rules are about.
    """

    first_label: str
    """
    What the first rule concludes.
    """

    case_variable: NumberedCase = field(init=False)
    """
    The variable the rules are about.
    """

    query: Query = field(init=False)
    """
    The query holding the rules.
    """

    def __post_init__(self) -> None:
        """
        Write the first rule over a new variable.
        """
        self.case_variable = variable(NumberedCase, domain=[])
        self.query = entity(self.case_variable).where(
            self.build_first_condition(self.case_variable)
        )
        with self.query:
            add(self.case_variable.label, self.first_label)

    def classify(self, *, case: NumberedCase) -> ConclusionObserver:
        """
        :param case: The case to classify.
        :return: The observer holding what the rules conclude for *case*.
        """
        return classify_case(
            self.query, self.case_variable, self.case_variable.label, case
        )
