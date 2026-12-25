"""
Rendering the rules of a query: the condition of each rule, what it concludes, and how
it relates to the rules before it.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.rules.conclusion import Add
from krrood.entity_query_language.rules.conclusion_selector import (
    Next,
    Refinement,
)
from krrood.entity_query_language.rules.decomposition import DecomposedRuleTree
from krrood.entity_query_language.verbalization.exceptions import (
    UnverbalizableExpressionError,
)
from krrood.entity_query_language.verbalization.fragments.base import (
    BlockFragment,
    oxford_comma,
    PhraseFragment,
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.fragments.features import Separator
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    RuleContext,
)
from krrood.entity_query_language.verbalization.vocabulary.english import (
    Conjunctions,
    Copulas,
    Keywords,
    Punctuation,
    RuleConnectives,
)


@dataclass(kw_only=True)
class RuleTreeAssembler:
    """
    Realise the rules of a query as *"by these rules: if …, then … (but if …, then …),
    otherwise if …, then …, and also if …, then …"*.

    >>> from krrood.entity_query_language.factories import add
    >>> robot = variable(Robot, [])
    >>> query = entity(robot).where(robot.battery > 50)
    >>> with query:
    ...     _ = add(robot.name, "charged")
    >>> verbalize_expression(query)
    "Find a Robot by these rules: if its battery is greater than 50, then its name is 'charged'"
    """

    context: RuleContext
    """
    The per-node context (recursion entry and microplanning services).
    """

    selections: list[SymbolicExpression]
    """
    What the query selects, whose order the conclusions of a rule are said in.
    """

    def realize(self, *, rule_tree: DecomposedRuleTree) -> VerbalizationFragment:
        """
        :param rule_tree: The rules of a query.
        :return: The introduction, with one item for every rule that refines no other.
        :raises UnverbalizableExpressionError: when a rule has no wording.
        """
        return BlockFragment(
            header=RuleConnectives.BY_THESE_RULES.as_fragment(),
            items=self._rules(rule_tree=rule_tree, connective=RuleConnectives.IF),
        )

    def _rules(
        self, *, rule_tree: DecomposedRuleTree, connective: RuleConnectives
    ) -> list[VerbalizationFragment]:
        """
        :param rule_tree: A rule with its branches.
        :param connective: What relates the rule to the ones before it.
        :return: The rule with its refinements, then its alternatives and next rules.
        """
        if not rule_tree.can_be_written_in_blocks:
            raise UnverbalizableExpressionError(node=rule_tree.base_condition._parent_)
        refinements: list[VerbalizationFragment] = []
        other_rules: list[VerbalizationFragment] = []
        for branch in rule_tree.branches:
            selector_type = branch.conclusion_selector_type
            if selector_type is Refinement:
                refinements += self._rules(
                    rule_tree=branch.subtree,
                    connective=(
                        RuleConnectives.OTHERWISE_IF
                        if refinements
                        else RuleConnectives.BUT_IF
                    ),
                )
                continue
            other_rules += self._rules(
                rule_tree=branch.subtree,
                connective=(
                    RuleConnectives.AND_ALSO_IF
                    if selector_type is Next
                    else RuleConnectives.OTHERWISE_IF
                ),
            )
        rule = [self._rule(condition=rule_tree.base_condition, connective=connective)]
        if refinements:
            rule += [
                Punctuation.OPEN_PAREN.as_fragment(),
                PhraseFragment(parts=refinements, separator=Separator.COMMA),
                Punctuation.CLOSE_PAREN.as_fragment(),
            ]
        return [PhraseFragment(parts=rule), *other_rules]

    def _rule(
        self, *, condition: SymbolicExpression, connective: RuleConnectives
    ) -> VerbalizationFragment:
        """
        :param condition: The condition of a rule, which holds its conclusions.
        :param connective: What relates the rule to the ones before it.
        :return: *"if <condition>, then <variable> is <value>"*.
        """
        conclusions = sorted(
            condition._conclusions_,
            key=lambda conclusion: self._position(conclusion=conclusion),
        )
        if not conclusions:
            raise UnverbalizableExpressionError(node=condition._parent_)
        return PhraseFragment(
            parts=[
                connective.as_fragment(),
                self.context.child(node=condition),
                Punctuation.COMMA.as_fragment(),
                Keywords.THEN.as_fragment(),
                oxford_comma(
                    [
                        self._conclusion(conclusion=conclusion)
                        for conclusion in conclusions
                    ],
                    Conjunctions.AND.as_fragment(),
                ),
            ]
        )

    def _position(self, *, conclusion: Add) -> tuple[int, str]:
        """
        :param conclusion: What a rule concludes.
        :return: The position of its variable among the selections, or after them, and the
            name of the variable.
        """
        variable = conclusion.variable
        selected_ids = [selection._id_ for selection in self.selections]
        return [*selected_ids, variable._id_].index(variable._id_), variable._name_

    def _conclusion(self, *, conclusion: Add) -> VerbalizationFragment:
        """
        :param conclusion: What a rule concludes.
        :return: *"<variable> is <value>"*.
        """
        return PhraseFragment(
            parts=[
                self.context.child(node=conclusion.variable),
                Copulas.IS.as_fragment(),
                self.context.child(node=conclusion.value),
            ]
        )
