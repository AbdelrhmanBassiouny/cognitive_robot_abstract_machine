"""
The realization of literal values: concrete objects, and collections of them.
"""

from __future__ import annotations

import enum
from collections.abc import Collection
from dataclasses import fields, is_dataclass

from typing_extensions import Any

from krrood.entity_query_language.core.variable import Literal
from krrood.entity_query_language.verbalization.fragments.base import (
    CardinalNumber,
    NounPhrase,
    oxford_comma,
    PhraseFragment,
    RoleFragment,
    VerbalizationFragment,
    WordFragment,
)
from krrood.entity_query_language.verbalization.fragments.features import (
    Definiteness,
    GrammaticalNumber,
)
from krrood.entity_query_language.verbalization.grammar.conditions.recognition import (
    is_concrete_object,
    is_worded_collection,
)
from krrood.entity_query_language.verbalization.grammar.framework.assembler import (
    Assembler,
)
from krrood.entity_query_language.verbalization.grammar_metadata import GrammarMetadata
from krrood.entity_query_language.verbalization.microplanning.coordination import (
    MAX_SET_MEMBERS,
    one_of,
)
from krrood.entity_query_language.verbalization.value_lexicon import type_members
from krrood.entity_query_language.verbalization.vocabulary.english import (
    Conjunctions,
    Prepositions,
    SetMembership,
    Specificity,
)
from krrood.patterns.classproperty import classproperty


class LiteralAssembler(Assembler[Literal, None]):
    """
    Realise a literal value: a plain value as itself, a concrete object by its identity, and a
    collection holding such objects by naming its members.

    >>> robot = variable(Robot, [])
    >>> verbalize_expression(robot.battery == 42)
    'the battery of a Robot is 42'
    """

    @classproperty
    def _conventional_identity_fields(cls) -> tuple[str, ...]:
        """
        Field names tried, in order, to identify a concrete object whose class marks no
        field with :attr:`GrammarMetadata.is_identifying_field`; the first one present
        names it.
        """
        return ("name", "id", "label", "key", "uuid")

    @classproperty
    def _scalar_identity_types(cls) -> tuple[type, ...]:
        """
        The types an identifying value is shown for; a nested object would bring back
        the long ``repr`` that *"a specific <Type>"* avoids.
        """
        return (str, int, float, bool, enum.Enum)

    def realize(self, *, node: Literal, plan: None) -> VerbalizationFragment:
        value = node._value_
        if is_worded_collection(value):
            return self._conjunction(members=value)
        return self._single_value(value=value)

    def membership_set(self, *, members: Collection[Any]) -> VerbalizationFragment:
        """
        :param members: The admissible values.
        :return: *"one of A, B, or C"*, the lone member itself, or *"one of"* and a count when there
            are too many to list.

        >>> robot = variable(Robot, [])
        >>> first, second = [Robot(name=name, battery=80, operational=True) for name in ("A", "B")]
        >>> verbalize_expression(a(entity(robot).where(in_(robot, [first, second]))))
        "Find a Robot such that the Robot is one of a specific Robot with name 'A' or a specific Robot with name 'B'"
        """
        if len(members) > MAX_SET_MEMBERS:
            return PhraseFragment(
                parts=[
                    SetMembership.ONE_OF.as_fragment(),
                    self._member_count(members=members),
                ]
            )
        return one_of([self._member(value=member) for member in members])

    def _conjunction(self, *, members: Collection[Any]) -> VerbalizationFragment:
        """
        :param members: The members of a collection.
        :return: *"A, B, and C"*, or the count of *members* when there are too many to list.
        """
        if len(members) > MAX_SET_MEMBERS:
            return self._member_count(members=members)
        return oxford_comma(
            [self._member(value=member) for member in members],
            Conjunctions.AND.as_fragment(),
        )

    def _member(self, *, value: Any) -> VerbalizationFragment:
        """
        :param value: A member of a collection.
        :return: The member as it reads on its own; a nested collection reads as its count, so its
            members never run together with those of the collection around it.
        """
        if is_worded_collection(value):
            return self._member_count(members=value)
        return self._single_value(value=value)

    @staticmethod
    def _member_count(*, members: Collection[Any]) -> VerbalizationFragment:
        """
        :param members: The members of a collection.
        :return: *"seven Robots"* when all members share one type, else *"seven types"* or
            *"seven values"*.
        """
        count = len(members)
        member_types = {type(member) for member in members}
        if type_members(members) is not None:
            noun = WordFragment(text="types")
        elif len(member_types) == 1:
            noun = RoleFragment.for_type(
                type_=member_types.pop(),
                number=GrammaticalNumber.of(is_plural=count > 1),
            )
        else:
            noun = WordFragment(text="values")
        return PhraseFragment(parts=[CardinalNumber(count=count), noun])

    def _single_value(self, *, value: Any) -> VerbalizationFragment:
        """
        :param value: A value read as one thing.
        :return: *"a specific <Type>"* for a concrete object, a linked reference for a class, and the
            literal otherwise.
        """
        if is_concrete_object(value):
            return self._concrete_object(value=value)
        return RoleFragment.for_value(value=value)

    def _concrete_object(self, *, value: Any) -> VerbalizationFragment:
        """:return: *"a specific <Type>"* for a concrete object literal — identity, not its (possibly
        huge) repr — qualified by its identifying field(s) when any are known (*"a specific Body with
        name 'door'"*). The fields are those marked with :attr:`GrammarMetadata.is_identifying_field`,
        else the first present :attr:`conventional identity field <_conventional_identity_fields>`.

        This method builds the whole *"a specific Robot with name 'R2D2'"* noun phrase — the
        identity head plus the qualifying detail :meth:`_identifying_fields` supplies:

        >>> robot = variable(Robot, [])
        >>> verbalize_expression(a(entity(robot).where(robot == Robot(name="R2D2", battery=80, operational=True))))
        "Find a Robot such that the Robot is a specific Robot with name 'R2D2'"
        """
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
            head=RoleFragment.for_type(type_=type(value)),
            definiteness=Definiteness.INDEFINITE,
            pre_head=Specificity.SPECIFIC.as_fragment(),
            modifiers=modifiers,
        )

    @classmethod
    def _identifying_fields(cls, *, value: Any) -> list[tuple]:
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
        names = cls._declared_identifying_names(value=value)
        return [
            (name, getattr(value, name))
            for name in names
            if hasattr(value, name)
            and isinstance(getattr(value, name), cls._scalar_identity_types)
        ]

    @classmethod
    def _declared_identifying_names(cls, *, value: Any) -> list[str]:
        """:return: The identifying attribute names for *value* — the dataclass fields its class marks
        with :attr:`GrammarMetadata.is_identifying_field`, else the first present conventional
        identity field."""
        marked = cls._identifying_attribute_fields(value=value)
        return (
            marked
            or [
                name
                for name in cls._conventional_identity_fields
                if hasattr(value, name)
            ][:1]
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
