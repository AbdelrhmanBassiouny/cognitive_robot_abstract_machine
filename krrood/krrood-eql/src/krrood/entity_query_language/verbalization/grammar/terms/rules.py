"""
The phrase rules that verbalize the terms of a query, such as variables, literals and
flattened collections.
"""

from __future__ import annotations

import enum
import itertools
from dataclasses import fields, is_dataclass

from typing_extensions import Any

from krrood.entity_query_language.core.variable import (
    ExpressionDomain,
    ExternallySetVariable,
    Literal,
    Variable,
)
from krrood.entity_query_language.verbalization.fragments.base import (
    VerbalizationFragment,
    NounPhrase,
    oxford_comma,
    PhraseFragment,
    RoleFragment,
)
from krrood.entity_query_language.verbalization.fragments.roles import SemanticRole
from krrood.entity_query_language.verbalization.grammar_metadata import GrammarMetadata
from krrood.entity_query_language.verbalization.fragments.features import (
    Definiteness,
    GrammaticalNumber,
    Separator,
)
from krrood.entity_query_language.verbalization.grammar.conditions.recognition import (
    is_collection_with_named_members,
    is_concrete_object_literal,
)
from krrood.entity_query_language.verbalization.microplanning.coordination import (
    MAX_SET_MEMBERS,
    one_of,
)
from krrood.entity_query_language.verbalization.grammar.framework.phrase_rule import (
    PhraseRule,
    RuleContext,
)
from krrood.entity_query_language.verbalization.value_lexicon import type_members
from krrood.entity_query_language.verbalization.vocabulary.english import (
    Conjunctions,
    FallbackNouns,
    Prepositions,
    Punctuation,
    Specificity,
)

#: Field names tried, in order, to identify a concrete object whose class marks no field with
#: :attr:`GrammarMetadata.is_identifying_field` — the first one present names it (*"a specific
#: Body with name 'door'"*). Conventional identity fields, so the heuristic is deterministic.
_CONVENTIONAL_ID_FIELDS = ("name", "id", "label", "key", "uuid")

#: Only scalar identifying values are shown — a nested object would re-open the very ``repr`` blow-up
#: that *"a specific <Type>"* exists to avoid.
_SCALAR_ID_TYPES = (str, int, float, bool, enum.Enum)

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
    concrete object literal, also as a member of a collection — we mean its identity,
    and its ``repr`` can be arbitrarily large.

    >>> verbalize_expression(variable(Robot, []).battery == 42)
    'the battery of a Robot is 42'
    """

    construct = Literal

    def build(self, *, node: Literal, context: RuleContext) -> VerbalizationFragment:
        """:return: The literal value, or *"a specific <Type>"* for a concrete object literal.

        A bare class used as a value renders as a linked type reference, and a tuple of classes as a
        coordinated value (*"Robot and Task"*, each linked). A tuple is a *value* here — reading it
        as a membership set (*"one of …"*) is the consuming predicate's call (see
        :meth:`HasTypes._verbalization_fragment_`), not the literal's, so an equality
        ``x == (Robot, Task)`` is not mis-read as membership.
        """
        value = node._value_
        if is_concrete_object_literal(node):
            return self._concrete_object(node=node, context=context)
        if isinstance(value, type):
            return RoleFragment.for_type(type_=value)
        class_members = type_members(value)
        if class_members is not None:
            return oxford_comma(
                [RoleFragment.for_type(type_=member) for member in class_members],
                Conjunctions.AND.as_fragment(),
            )
        if is_collection_with_named_members(value=value):
            return self._collection(members=value, context=context)
        return RoleFragment.for_literal(value=value)

    def _collection(
        self,
        *,
        members: list | tuple | set | frozenset,
        context: RuleContext,
    ) -> VerbalizationFragment:
        """
        :param members: The collection.
        :param context: The per-node context.
        :return: The members as they read on their own, in the brackets of the collection, which
            keep a list apart from its only member and from a list around it.

        >>> robots = [Robot(name=name, battery=80, operational=True) for name in ("A", "B")]
        >>> verbalize_expression(variable(Mission, []).assigned_to == robots)
        "the Robot to which a Mission is assigned is [a specific Robot with name 'A', a specific Robot with name 'B']"
        """
        if isinstance(members, list):
            opening, closing = (
                Punctuation.OPEN_SQUARE_BRACKET,
                Punctuation.CLOSE_SQUARE_BRACKET,
            )
        elif isinstance(members, tuple):
            opening, closing = Punctuation.OPEN_PAREN, Punctuation.CLOSE_PAREN
        else:
            opening, closing = Punctuation.OPEN_BRACE, Punctuation.CLOSE_BRACE
        return PhraseFragment(
            parts=[
                opening.as_fragment(),
                PhraseFragment(
                    parts=[
                        self._member(value=member, context=context)
                        for member in members
                    ],
                    separator=Separator.COMMA,
                ),
                closing.as_fragment(),
            ]
        )

    def _member(self, *, value: Any, context: RuleContext) -> VerbalizationFragment:
        """
        :param value: A member of a collection.
        :param context: The per-node context.
        :return: The member as it reads on its own, except for ``None``, since *"[nothing]"* would
            read as an empty list, and for a nested collection, which always keeps its brackets.
        """
        if is_collection_with_named_members(value=value):
            return self._collection(members=value, context=context)
        if value is None:
            return RoleFragment(text=repr(value), role=SemanticRole.LITERAL)
        return self.build(node=Literal(_value_=value), context=context)

    def _concrete_object(
        self, *, node: Literal, context: RuleContext
    ) -> VerbalizationFragment:
        """:return: *"a specific <Type>"* for a concrete object literal — identity, not its (possibly
        huge) repr — qualified by its identifying field(s) when any are known (*"a specific Body with
        name 'door'"*). The fields are those marked with :attr:`GrammarMetadata.is_identifying_field`,
        else the first present :data:`conventional identity field <_CONVENTIONAL_ID_FIELDS>`.

        This method builds the whole *"a specific Robot with name 'R2D2'"* noun phrase — the
        identity head plus the qualifying detail :meth:`_identifying_fields` supplies:

        >>> robot = variable(Robot, [])
        >>> verbalize_expression(a(entity(robot).where(robot == Robot(name="R2D2", battery=80, operational=True))))
        "Find a Robot such that the Robot is a specific Robot with name 'R2D2'"
        """
        value = node._value_
        details = [
            PhraseFragment(
                parts=[
                    RoleFragment.for_attribute(owner=None, attribute_name=name),
                    RoleFragment.for_literal(value=field_value),
                ]
            )
            for name, field_value in self._identifying_fields(value=value)
        ]
        modifiers: list[VerbalizationFragment] = (
            [
                Prepositions.WITH.as_fragment(),
                oxford_comma(details, Conjunctions.AND.as_fragment()),
            ]
            if details
            else []
        )
        return NounPhrase(
            head=RoleFragment.for_variable(label=type(value).__name__, expression=node),
            definiteness=Definiteness.INDEFINITE,
            pre_head=Specificity.SPECIFIC.as_fragment(),
            modifiers=modifiers,
        )

    @staticmethod
    def _identifying_fields(*, value: Any) -> list[tuple]:
        """:return: The ``(name, value)`` pairs that identify *value* for display — the attributes a
        :class:`HasIdentifyingAttributes` declares, else the first present conventional identity
        field — keeping only scalar values.

        Its contribution is just the identifying detail: it returns ``[("name", "R2D2")]`` here, which
        is what becomes the *"with name 'R2D2'"* qualifier (drop it and the phrase is the bare *"a
        specific Robot"*):

        >>> robot = variable(Robot, [])
        >>> verbalize_expression(a(entity(robot).where(robot == Robot(name="R2D2", battery=80, operational=True))))
        "Find a Robot such that the Robot is a specific Robot with name 'R2D2'"
        """
        names = LiteralRule._declared_identifying_names(value=value)
        return [
            (name, getattr(value, name))
            for name in names
            if hasattr(value, name)
            and isinstance(getattr(value, name), _SCALAR_ID_TYPES)
        ]

    @staticmethod
    def _declared_identifying_names(*, value: Any) -> list[str]:
        """:return: The identifying attribute names for *value* — the dataclass fields its class marks
        with :attr:`GrammarMetadata.is_identifying_field`, else the first present conventional
        identity field."""
        marked = LiteralRule._identifying_attribute_fields(value=value)
        return (
            marked
            or [name for name in _CONVENTIONAL_ID_FIELDS if hasattr(value, name)][:1]
        )

    @staticmethod
    def _identifying_attribute_fields(*, value: Any) -> list[str]:
        """:return: The names of *value*'s dataclass fields marked as identifying attributes, in
        declaration order (empty when *value* is not a dataclass or marks none)."""
        if not is_dataclass(value):
            return []
        return [
            data_field.name
            for data_field in fields(value)
            if (
                grammar := GrammarMetadata.of_field(
                    clazz=value, field_name=data_field.name
                )
            )
            is not None
            and grammar.is_identifying_field
        ]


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
