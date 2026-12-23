"""
The phrase of a value that a condition chooses.
"""

from __future__ import annotations

from krrood.entity_query_language.operators.conditionals import CaseWhen
from krrood.entity_query_language.verbalization.fragments.base import (
    PhraseFragment,
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    PhraseRule,
    RuleContext,
)
from krrood.entity_query_language.verbalization.vocabulary.english import (
    ConditionalPhrases,
    Punctuation,
)

# %% a value chosen by a condition


class CaseWhenRule(PhraseRule):
    """
    *"<then> if <condition>"*, or with an else value *"<then> if <condition>, otherwise
    <else>"*, in parentheses where it is part of another expression.
    """

    construct = CaseWhen

    def build(self, *, node: CaseWhen, context: RuleContext) -> VerbalizationFragment:
        """
        :return: The value and its condition, followed by the else value if there is one.
            Parentheses show which value the condition chooses.

        >>> robot = variable(Robot, [])
        >>> verbalize_expression(case_when(robot.battery > 50, 1, 0))
        '1 if the battery of a Robot is greater than 50, otherwise 0'
        >>> verbalize_expression(case_when(robot.battery > 50, 1))
        '1 if the battery of a Robot is greater than 50'
        >>> verbalize_expression(sum(case_when(robot.battery > 50, robot.battery, 0)))
        'the sum of (batteries of Robots if the battery of a Robot is greater than 50, otherwise 0)'
        """
        parts = [
            context.child(node=node.then_value, number=context.number),
            ConditionalPhrases.IF.as_fragment(),
            context.child(node=node.condition),
        ]
        if node.else_value is not None:
            parts += [
                Punctuation.COMMA.as_fragment(),
                ConditionalPhrases.OTHERWISE.as_fragment(),
                context.child(
                    node=node.else_value, number=context.number, as_value=True
                ),
            ]
        if node._parent_ is not None:
            parts = [
                Punctuation.OPEN_PAREN.as_fragment(),
                *parts,
                Punctuation.CLOSE_PAREN.as_fragment(),
            ]
        return PhraseFragment(parts=parts)
