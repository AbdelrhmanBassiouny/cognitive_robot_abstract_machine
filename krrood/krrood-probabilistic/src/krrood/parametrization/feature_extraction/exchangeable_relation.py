"""
The exchangeable relations of a class, the concrete classes of their parts, and the
number of parts of each class, which a relational circuit models without the developer
declaring it.
"""

from __future__ import annotations

import itertools
from collections.abc import Collection, Sequence, Set
from dataclasses import dataclass, is_dataclass

from typing_extensions import Any

from krrood.class_diagrams.class_diagram import (
    Association,
    ClassDiagram,
    WrappedClass,
)
from krrood.class_diagrams.wrapped_field import WrappedField
from krrood.parametrization.feature_extraction.aggregations import get_aggregation_class


@dataclass(kw_only=True, eq=False)
class ExchangeableRelation(Association):
    """
    A collection association of a class, with the concrete classes of the parts its
    objects hold in it.
    """

    wrapped_field: WrappedField[Collection]
    """
    The field of the owner class that holds the parts.
    """

    part_classes: tuple[type, ...]
    """
    The concrete classes of the parts, ordered by their qualified name.
    """

    @property
    def is_ordered(self) -> bool:
        """
        Whether the order of the parts carries meaning: it does for every collection but
        a set, so a list or a tuple is ordered and a set is not.
        """
        return not issubclass(self.wrapped_field.container_type, Set)

    @property
    def counted_part_classes(self) -> tuple[type, ...]:
        """
        The part classes whose number of parts is modelled: every one, unless the parts
        are of one class and the owner declares aggregation statistics of the relation,
        which then describe it.
        """
        aggregation_class = get_aggregation_class(self.source.clazz)
        if (
            len(self.part_classes) == 1
            and aggregation_class is not None
            and aggregation_class.aggregation_features_of_field(
                field_name=self.wrapped_field.name
            )
        ):
            return ()
        return self.part_classes

    def count_name(self, *, part_class: type) -> str:
        """
        :param part_class: A concrete class of the parts.
        :return: The name of the column and the variable that hold the number of parts
            of exactly that class.
        """
        return (
            f"{self.source.name}.{self.wrapped_field.name}.{part_class.__name__}_count"
        )

    @property
    def counted_transitions(self) -> list[tuple[type, type]]:
        """
        The pairs of part classes whose number of direct successions is modelled, which
        tell the orders of the parts apart: every pair of the
        :attr:`counted_part_classes` of an ordered relation of several of them.
        """
        if not self.is_ordered or len(self.counted_part_classes) < 2:
            return []
        return list(itertools.product(self.counted_part_classes, repeat=2))

    def transition_count_name(
        self, *, predecessor_class: type, successor_class: type
    ) -> str:
        """
        :param predecessor_class: The class of a part.
        :param successor_class: The class of the part directly after it.
        :return: The name of the column and the variable that hold how often a part of
            the successor class directly follows one of the predecessor class.
        """
        return (
            f"{self.source.name}.{self.wrapped_field.name}."
            f"{predecessor_class.__name__}_followed_by_{successor_class.__name__}_count"
        )

    @property
    def transition_count_names(self) -> list[str]:
        """
        The names of the counts of the :attr:`counted_transitions`, in their order.
        """
        return [
            self.transition_count_name(
                predecessor_class=predecessor_class, successor_class=successor_class
            )
            for predecessor_class, successor_class in self.counted_transitions
        ]

    def transition_counts_of_part_classes(
        self, *, part_classes: Sequence[type]
    ) -> dict[str, int]:
        """
        :param part_classes: The concrete class of every part of the relation, in order.
        :return: How often each of the :attr:`counted_transitions` occurs among them,
            keyed by the name of its count.
        """
        successions = list(zip(part_classes, part_classes[1:]))
        return {
            self.transition_count_name(
                predecessor_class=predecessor_class, successor_class=successor_class
            ): successions.count((predecessor_class, successor_class))
            for predecessor_class, successor_class in self.counted_transitions
        }

    def transition_counts_in(self, *, instance: Any) -> dict[str, int]:
        """
        :param instance: An object of the owner class.
        :return: How often each of the :attr:`counted_transitions` occurs in the
            relation of the object, keyed by the name of its count.
        """
        return self.transition_counts_of_part_classes(
            part_classes=self.part_classes_in(instance=instance)
        )

    @property
    def count_names(self) -> list[str]:
        """
        The names of the counts of the :attr:`counted_part_classes`, in their order.
        """
        return [
            self.count_name(part_class=part_class)
            for part_class in self.counted_part_classes
        ]

    def parts_in(self, *, instance: Any) -> list[Any]:
        """
        :param instance: An object of the owner class.
        :return: The parts the relation of the object holds, in their order in it; none
            if the relation is ``None``.
        """
        return list(getattr(instance, self.wrapped_field.name) or [])

    def parts_of_class_in(self, *, instance: Any, part_class: type) -> list[Any]:
        """
        :param instance: An object of the owner class.
        :param part_class: A concrete class of the parts; parts of its subclasses are
            not included.
        :return: The parts of exactly that class in the relation of the object, in their
            order in it.
        """
        return [
            part
            for part in self.parts_in(instance=instance)
            if type(part) is part_class
        ]

    def part_classes_in(self, *, instance: Any) -> list[type]:
        """
        :param instance: An object of the owner class.
        :return: The concrete class of every part the relation of the object holds, in
            their order in it.
        """
        return [type(part) for part in self.parts_in(instance=instance)]

    def counts_in(self, *, instance: Any) -> dict[str, int]:
        """
        :param instance: An object of the owner class.
        :return: The number of parts of each of the :attr:`counted_part_classes` in the
            relation of the object, keyed by the name of the count.
        """
        return self.counts_of_part_classes(
            part_classes=self.part_classes_in(instance=instance)
        )

    def counts_of_part_classes(self, *, part_classes: Sequence[type]) -> dict[str, int]:
        """
        :param part_classes: The concrete class of every part of a relation.
        :return: The number of parts of each of the :attr:`counted_part_classes` among
            them, keyed by the name of the count.
        """
        return {
            self.count_name(part_class=counted_class): sum(
                part_class is counted_class for part_class in part_classes
            )
            for counted_class in self.counted_part_classes
        }

    @classmethod
    def relations_holding_parts(
        cls, *, owner_class: type, instances: list[Any]
    ) -> list[ExchangeableRelation]:
        """
        :param owner_class: The class of the instances.
        :param instances: Objects of the class.
        :return: Every collection association of the class in its class diagram in
            which any of the instances holds a part, in the order the class declares
            them. A relation that is ``None`` holds none.
        """
        class_diagram = cls.class_diagram_of_collections(owner_class=owner_class)
        relations = []
        for association in class_diagram.get_outgoing_relations(clazz=owner_class):
            if not (
                isinstance(association, Association)
                and association.wrapped_field.is_container
            ):
                continue
            relation = cls(
                source=association.source,
                target=association.target,
                wrapped_field=association.wrapped_field,
                part_classes=(),
            )
            part_classes = {
                type(part)
                for instance in instances
                for part in relation.parts_in(instance=instance)
            }
            if part_classes:
                relation.part_classes = tuple(
                    sorted(part_classes, key=lambda part_class: part_class.__qualname__)
                )
                relations.append(relation)
        return relations

    @staticmethod
    def class_diagram_of_collections(*, owner_class: type) -> ClassDiagram:
        """
        :param owner_class: A class.
        :return: The subgraph of the class diagram made of the class and the declared
            element classes of its collections of dataclasses.
        """
        element_classes = [
            wrapped_field.type_endpoint
            for wrapped_field in WrappedClass(clazz=owner_class).fields
            if wrapped_field.is_container and is_dataclass(wrapped_field.type_endpoint)
        ]
        return ClassDiagram(classes=[owner_class, *element_classes])

    def __hash__(self) -> int:
        """
        Hash the relation by its field and part classes rather than by the indices of
        its classes in a class diagram, as :meth:`Association.__hash__` does.
        """
        return hash((self.wrapped_field, self.part_classes))

    def __eq__(self, other: object) -> bool:
        """
        Compare the relation by its field and part classes rather than by the indices of
        its classes in a class diagram, as :meth:`Association.__eq__` does.
        """
        if not isinstance(other, ExchangeableRelation):
            return False
        return (self.wrapped_field, self.part_classes) == (
            other.wrapped_field,
            other.part_classes,
        )
