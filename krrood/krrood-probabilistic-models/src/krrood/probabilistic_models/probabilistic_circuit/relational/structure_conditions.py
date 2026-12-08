"""
Conditions of a query on the classes of the parts at the positions of its relations.
"""

from __future__ import annotations

import operator
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

from typing_extensions import TYPE_CHECKING

from krrood.entity_query_language.core.base_expressions import (
    BinaryExpression,
    SymbolicExpression,
)
from krrood.entity_query_language.core.mapped_variable import Attribute, IndexByValue
from krrood.entity_query_language.core.variable import InstantiatedVariable, Literal
from krrood.entity_query_language.factories import type_
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    UnsupportedConditionOnOpenStructureError,
)
from krrood.random_events.product_algebra import Event, SimpleEvent
from krrood.random_events.set import SetElement
from krrood.random_events.variable import Variable

if TYPE_CHECKING:
    from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
        ExchangeableDistributionTemplate,
    )

# %% positions of parts


@dataclass(kw_only=True)
class PartPosition:
    """
    A position in a relation, counted from 0.
    """

    relation_name: str
    """
    The name of the relation.
    """

    index: int
    """
    The index of the position.
    """


# %% translating conditions on the classes of parts


@dataclass(kw_only=True)
class PartClassConditionTranslator(WhereExpressionToRandomEventTranslator):
    """
    Translates conditions on the classes of the parts of relations, such as
    ``type_(throw.steps[0]) == WindUp`` combined with ``and_``, ``or_`` and ``not_``,
    into an event over the variables of the positions of the relations.
    """

    owner_class: type
    """
    The class whose relations the conditions constrain.
    """

    templates: dict[str, ExchangeableDistributionTemplate]
    """
    The fitted template of every relation of :attr:`owner_class`, keyed by its name.
    """

    def translates(self, *, expression: SymbolicExpression) -> bool:
        """
        Unlike :meth:`WhereExpressionToRandomEventTranslator.translates`, translates the
        comparisons of the class of a part at a position with a class, for equality or
        inequality.
        """
        return (
            isinstance(expression, Comparator)
            and expression.operation in (operator.eq, operator.ne)
            and isinstance(expression.right, Literal)
            and isinstance(expression.right._value_, type)
            and self.position_of(subject=expression.left) is not None
        )

    def random_variable_of(self, *, comparator: BinaryExpression) -> Variable:
        """
        Unlike :meth:`WhereExpressionToRandomEventTranslator.random_variable_of`, gives
        the variable of the position, as :meth:`ExchangeableRelation.position_variables`
        gives it, whose part's class is compared.
        """
        position = self.position_of(subject=comparator.left)
        return self.templates[position.relation_name].relation.position_variables(
            number_of_positions=position.index + 1
        )[position.index]

    def position_of(self, *, subject: SymbolicExpression) -> PartPosition | None:
        """
        Find the position whose part's class an expression stands for.

        :param subject: The left side of a comparison.
        :return: The position whose part's class the subject is, or ``None`` if it is
            not the class of a part at a position of a relation of :attr:`owner_class`.
        """
        if not isinstance(subject, InstantiatedVariable):
            return None
        if subject._declared_factory_ is not type_:
            return None
        (indexed,) = subject._kwargs_.values()
        if not isinstance(indexed, IndexByValue):
            return None
        if type(indexed._key_) is not int:
            return None
        if indexed._key_ < 0:
            return None
        relation = indexed._child_
        if not isinstance(relation, Attribute):
            return None
        if relation._owner_class_ is not self.owner_class:
            return None
        if relation._attribute_name_ not in self.templates:
            return None
        return PartPosition(
            relation_name=relation._attribute_name_, index=indexed._key_
        )

    def check_every_condition_is_on_part_classes(self) -> None:
        """
        Check that every comparison of the conditions compares the class of a part.

        :raises UnsupportedConditionOnOpenStructureError: If a comparison of the
            conditions is not one :meth:`translates`.
        """
        if self.conditions_root is None:
            return
        for expression in [self.conditions_root, *self.conditions_root._descendants_]:
            self.check_comparison_is_on_part_classes(expression=expression)

    def check_comparison_is_on_part_classes(
        self, *, expression: SymbolicExpression
    ) -> None:
        """
        Check that an expression, if it is a comparison, compares the class of a part.

        :param expression: An expression of the conditions.
        :raises UnsupportedConditionOnOpenStructureError: If the expression is a
            comparison that is not one :meth:`translates`.
        """
        if not isinstance(expression, Comparator):
            return
        if self.translates(expression=expression):
            return
        raise UnsupportedConditionOnOpenStructureError(condition=expression)

    @cached_property
    def positions(self) -> dict[Variable, PartPosition]:
        """
        The position every variable of the conditions stands for.
        """
        return {
            variable: self.position_of(subject=subject)
            for subject, variable in self.variables.items()
        }

    @cached_property
    def event(self) -> Event:
        """
        The event that holds exactly where the conditions hold.
        """
        return self.translate()

    def admits(self, *, part_classes: Mapping[str, Sequence[type]]) -> bool:
        """
        Decide whether parts of the given classes can satisfy the conditions.

        :param part_classes: The classes of the parts of some relations, in order, keyed
            by the name of the relation.
        :return: Whether a structure whose parts of these relations are of these classes
            can satisfy the conditions; given every relation, whether it does.
        """
        if self.conditions_root is None:
            return True
        return any(
            self.simple_event_admits(simple_event=simple_set, part_classes=part_classes)
            for simple_set in self.event.simple_sets
        )

    def simple_event_admits(
        self, *, simple_event: SimpleEvent, part_classes: Mapping[str, Sequence[type]]
    ) -> bool:
        """
        Decide whether parts of the given classes can lie in one simple event.

        :param simple_event: A simple event of :attr:`event`.
        :param part_classes: The classes of the parts of some relations, in order, keyed
            by the name of the relation.
        :return: Whether the class at the position of every variable of the simple event
            whose relation is in ``part_classes`` is in the set of that variable.
        """
        return all(
            self.position_admits(
                simple_event=simple_event, variable=variable, part_classes=part_classes
            )
            for variable in simple_event.variables
        )

    def position_admits(
        self,
        *,
        simple_event: SimpleEvent,
        variable: Variable,
        part_classes: Mapping[str, Sequence[type]],
    ) -> bool:
        """
        Decide whether the class at one position can lie in a simple event.

        :param simple_event: A simple event of :attr:`event`.
        :param variable: A variable of the simple event.
        :param part_classes: The classes of the parts of some relations, in order, keyed
            by the name of the relation.
        :return: Whether the class at the position of the variable is in the set of the
            variable; ``True`` if the relation of the position is not in
            ``part_classes``.
        """
        if self.positions[variable].relation_name not in part_classes:
            return True
        return simple_event[variable].contains(
            item=self.class_at(variable=variable, part_classes=part_classes)
        )

    def class_at(
        self, *, variable: Variable, part_classes: Mapping[str, Sequence[type]]
    ) -> SetElement:
        """
        Give the value the class of a part takes in the variable of its position.

        :param variable: The variable of a position of a relation in ``part_classes``.
        :param part_classes: The classes of the parts of some relations, in order, keyed
            by the name of the relation.
        :return: The value of the variable: the class of the part at its position.
        """
        position = self.positions[variable]
        classes = part_classes[position.relation_name]
        relation = self.templates[position.relation_name].relation
        value = relation.positions_of_part_classes(
            part_classes=classes,
            number_of_positions=max(position.index, len(classes)) + 1,
        )[position.index]
        return variable.make_value(value=value).simple_sets[0]
