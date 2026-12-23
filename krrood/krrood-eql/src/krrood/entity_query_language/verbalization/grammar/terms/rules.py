"""
The phrase rules that verbalize the terms of a query, such as variables, literals and
flattened collections.
"""

from __future__ import annotations

import enum
import itertools

from krrood.entity_query_language.core.variable import (
    ExpressionDomain,
    ExternallySetVariable,
    Literal,
    Variable,
)
from krrood.entity_query_language.verbalization.fragments.base import (
    VerbalizationFragment,
    NounPhrase,
    RoleFragment,
)
from krrood.entity_query_language.verbalization.fragments.features import (
    Definiteness,
    GrammaticalNumber,
)
from krrood.entity_query_language.verbalization.microplanning.coordination import (
    MAX_SET_MEMBERS,
    one_of,
)
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    PhraseRule,
    RuleContext,
)
from krrood.entity_query_language.verbalization.grammar.terms.assembler import (
    LiteralAssembler,
)
from krrood.entity_query_language.verbalization.vocabulary.english import FallbackNouns

#: The value types whose explicit domain is listed (*"one of 1, 2, or 3"*); an entity / ``Symbol``
#: type's domain is the inferred population, which must never be listed.
_PRIMITIVE_VALUE_TYPES = (int, float, str, bool)


class VariableRule(PhraseRule):
    """
    *"a/an Robot"* (first mention) or *"the Robot"* (subsequent) — a determiner-
    distinguished form (*"another Robot"* / *"a second Robot"*) when its noun is shared
    with another referent is decided later, by the coreference pass.

    >>> verbalize_expression(variable(Robot, []))
    'a Robot'
    """

    construct = Variable

    def build(self, *, node: Variable, context: RuleContext) -> VerbalizationFragment:
        """
        :return: The variable noun phrase (*"a Robot"* / *"the Robot"*), or, for a
            variable given no type over an expression, the expression's rendering.

        >>> verbalize_expression(variable_from(variable(Worker, []).tasks))
        'the tasks of a Worker'
        """
        domain = node._values_domain_
        if isinstance(domain, ExpressionDomain) and domain.element_type is None:
            return context.child(node=domain.expression, number=context.number)
        if context.as_value:
            choice = self._domain_choice(node=node, context=context)
            if choice is not None:
                return choice
        if context.number is GrammaticalNumber.PLURAL:
            return self._plural(node=node, context=context)
        noun_form = context.refer.noun_for_parts(variable=node)
        if noun_form.type_alternatives:
            first, *rest = noun_form.type_alternatives
            head = RoleFragment.for_type(type_=first)
            additional_heads = [
                RoleFragment.for_type(type_=alternative) for alternative in rest
            ]
        else:
            head = RoleFragment.for_variable(label=noun_form.label, expression=node)
            additional_heads = []
        return NounPhrase(
            head=head,
            additional_heads=additional_heads,
            definiteness=noun_form.definiteness,
            referent_id=node._id_,
        )

    @staticmethod
    def _domain_choice(
        *, node: Variable, context: RuleContext
    ) -> VerbalizationFragment | None:
        """In value position, a domain-constrained value-type variable says its candidate set —
        *"one of OPTION_A, OPTION_B, or OPTION_C"* (an enum) / *"one of 1, or 2"* (a primitive), or
        just the value for a singleton domain. ``None`` (use the type-name noun) unless the type is
        an ``enum`` / primitive value type and its domain is a small, bounded set — an entity type's
        domain is the inferred population and is never listed.

        :param node: The variable in value position.
        :param context: The per-node context (for value lexicalisation).
        :return: The candidate-set fragment, or ``None`` to fall back to the noun form.

        >>> employee = variable(Employee, [])
        >>> verbalize_expression(a(entity(employee).where(employee.department == variable(str, ["Sales", "Eng"]))))
        "Find an Employee whose department is one of 'Sales' or 'Eng'"
        """
        type_ = node._type_
        is_enum = isinstance(type_, type) and issubclass(type_, enum.Enum)
        if not (is_enum or type_ in _PRIMITIVE_VALUE_TYPES):
            return None
        values = itertools.islice(
            node._values_domain_.listed_values, MAX_SET_MEMBERS + 1
        )
        return one_of([RoleFragment.for_literal(value=value) for value in values])

    @staticmethod
    def _plural(*, node: Variable, context: RuleContext) -> VerbalizationFragment:
        """
        Bare plural variable noun phrase (*"Robots"*); the determiner phase drops the
        article and the morphology pass inflects the head.

        >>> verbalize_expression(count(variable(Robot, [])))
        'the number of Robots'
        """
        return NounPhrase(
            head=RoleFragment.for_variable(
                label=context.refer.head_noun_of(variable=node), expression=node
            ),
            number=GrammaticalNumber.PLURAL,
            definiteness=Definiteness.INDEFINITE,
            referent_id=node._id_,
        )


class LiteralRule(PhraseRule):
    """
    A literal value (e.g. ``42``, ``"hello"``, ``True``), or *"a specific <Type>"* for a
    concrete object literal — we mean its identity, and its ``repr`` can be arbitrarily
    large. A collection of such objects names each of them the same way.

    >>> verbalize_expression(variable(Robot, []).battery == 42)
    'the battery of a Robot is 42'
    """

    construct = Literal

    def build(self, *, node: Literal, context: RuleContext) -> VerbalizationFragment:
        """
        :return: The value as :class:`LiteralAssembler` words it.

        A tuple is a *value* here: reading it as a membership set (*"one of …"*) is the consuming
        predicate's call, so ``x == (Robot, Task)`` is not mis-read as membership.
        """
        return LiteralAssembler(context=context).assemble(node=node)


class ExternalVariableRule(PhraseRule):
    """
    *"a/an TypeName"* for an opaque externally-set variable (no coreference).

    >>> verbalize_expression(ExternallySetVariable(_type_=Robot))
    'a Robot'
    """

    construct = ExternallySetVariable

    def build(
        self, *, node: ExternallySetVariable, context: RuleContext
    ) -> VerbalizationFragment:
        """:return: The indefinite type-name noun phrase for the externally-set variable."""
        type_name = FallbackNouns.VARIABLE.name_of(node=node)
        return NounPhrase(head=RoleFragment.for_type(type_=node._type_, text=type_name))
