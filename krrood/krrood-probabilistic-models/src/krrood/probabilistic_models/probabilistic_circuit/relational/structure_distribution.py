"""
The distribution over the structures a query of a relational circuit allows: which parts
of which concrete classes each relation holds, and in which order.
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
from scipy.special import logsumexp
from typing_extensions import TYPE_CHECKING, Any

from krrood.entity_query_language.factories import and_
from krrood.entity_query_language.operators.core_logical_operators import (
    OR,
    flatten_operands,
)
from krrood.entity_query_language.query.match import Match
from krrood.entity_query_language.query.query import MatchedEntity
from krrood.parametrization.feature_extraction.exchangeable_relation import (
    EmptyPosition,
)
from krrood.probabilistic_models.distributions.distributions import SymbolicDistribution
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    AlternativeIsNotAPatternError,
    NoPossibleStructureError,
    SameStructureTwiceError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.open_structure_limits import (
    OpenStructureLimits,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.structure_conditions import (
    PartClassConditionTranslator,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    ProductUnit,
    SumUnit,
    leaf,
)
from krrood.random_events.variable import Variable

if TYPE_CHECKING:
    from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
        ExchangeableDistributionTemplate,
        RelationalProbabilisticCircuit,
    )

# %% the distribution over structures


@dataclass(kw_only=True)
class DrawnStructure:
    """
    A structure drawn from a :class:`StructureDistribution`, with how often it was
    drawn.
    """

    query: Match
    """
    The query with the parts of every relation stated.
    """

    number_of_draws: int
    """
    How often the structure was drawn.
    """


@dataclass(kw_only=True)
class StructureDistribution:
    """
    The distribution over the structures a query allows, as a circuit over the class of
    the part at every position of every relation, with the query of each structure.
    """

    circuit: ProbabilisticCircuit
    """
    The distribution over the classes at the positions of every relation; a position
    past the last part of its relation holds
    :attr:`~krrood.parametrization.feature_extraction.exchangeable_relation.EmptyPosition.PAST_THE_LAST_PART`.
    """

    structure_queries: dict[tuple[type | EmptyPosition, ...], Match]
    """
    The query of every structure with a probability, with the parts of every relation
    stated, keyed by the value of every variable of :attr:`circuit`, in their order.
    """

    @property
    def structures(self) -> list[Match]:
        """
        The query of every structure, in the order of :attr:`structure_queries`.
        """
        return list(self.structure_queries.values())

    @property
    def probabilities(self) -> npt.NDArray[np.float64]:
        """
        The probability of every structure, in the order of :attr:`structures`.
        """
        return np.exp(
            self.circuit.log_likelihood(
                events=np.array(list(self.structure_queries), dtype=object)
            )
        )

    def most_probable_structure(self) -> Match:
        """
        :return: The query of the structure of the highest probability.
        """
        return self.structures[int(np.argmax(self.probabilities))]

    def sample_structures(self, *, number_of_samples: int) -> list[DrawnStructure]:
        """
        :param number_of_samples: How many structures to draw from :attr:`circuit`, which
            gives the hash of the value of every position.
        :return: Every structure drawn at least once, with how often.
        """
        positions_of_sample = {
            tuple(float(hash(position)) for position in positions): positions
            for positions in self.structure_queries
        }
        drawn = Counter(
            positions_of_sample[tuple(float(value) for value in sample)]
            for sample in self.circuit.sample(number_of_samples)
        )
        return [
            DrawnStructure(
                query=self.structure_queries[positions], number_of_draws=number
            )
            for positions, number in drawn.items()
        ]


# %% the parts a query states for a relation


@dataclass(kw_only=True)
class StatedParts(ABC):
    """
    The parts a query states for a relation, among which ``...`` stands for any number
    of further parts, of any class the relation was fitted on.
    """

    parts: list[Any]
    """
    The stated parts, in order; ``[...]`` for a relation left open.
    """

    @classmethod
    def from_value(cls, *, value: Any, is_ordered: bool) -> StatedParts:
        """
        :param value: What a query assigns a relation: its parts, or ``...``.
        :param is_ordered: Whether the order of the parts of the relation carries
            meaning.
        :return: The parts the value states.
        """
        parts = [...] if value is ... else list(value)
        if is_ordered:
            return StatedSequence(parts=parts)
        return StatedCollection(parts=parts)

    @property
    def is_open(self) -> bool:
        """
        Whether the relation may have parts besides the stated ones.
        """
        return any(part is ... for part in self.parts)

    @abstractmethod
    def parts_of(self, *, part_classes: Sequence[type]) -> list[Any] | None:
        """
        :param part_classes: The classes of the parts of a structure of the relation,
            in order.
        :return: The parts of that structure: every stated part, and a pattern of its
            class with all of its fields left to be drawn for every other part;
            ``None`` if the stated parts do not allow the structure.
        """

    @staticmethod
    def class_of(*, part: Any) -> type:
        """
        :param part: A part, or a pattern of one.
        :return: The class of the part.
        """
        return part._type_ if isinstance(part, Match) else type(part)

    @staticmethod
    def drawn_part(*, part_class: type) -> Match:
        """
        :param part_class: The class of a part no query states.
        :return: The pattern of the part, with all of its fields left to be drawn.
        """
        return Match(_factory_=part_class)(...)


@dataclass(kw_only=True)
class StatedSequence(StatedParts):
    """
    The parts a query states for an ordered relation, where every ``...`` stands for
    further parts at its place, as in ``[a(WindUp)(...), ...]`` for the structures that
    begin with a wind-up.
    """

    def parts_of(self, *, part_classes: Sequence[type]) -> list[Any] | None:
        """
        The first ``...`` takes as few parts as it can.
        """
        return self.aligned_parts(parts=self.parts, part_classes=list(part_classes))

    def aligned_parts(
        self, *, parts: list[Any], part_classes: list[type]
    ) -> list[Any] | None:
        """
        :param parts: Stated parts, among them ``...``.
        :param part_classes: The classes of the parts the stated parts are aligned with.
        :return: The parts, as :meth:`parts_of` gives them.
        """
        if not parts:
            return None if part_classes else []
        first, *rest = parts
        if first is not ...:
            if not part_classes or self.class_of(part=first) is not part_classes[0]:
                return None
            tail = self.aligned_parts(parts=rest, part_classes=part_classes[1:])
            return None if tail is None else [first, *tail]
        for number_drawn in range(len(part_classes) + 1):
            tail = self.aligned_parts(
                parts=rest, part_classes=part_classes[number_drawn:]
            )
            if tail is not None:
                return [
                    *(
                        self.drawn_part(part_class=part_class)
                        for part_class in part_classes[:number_drawn]
                    ),
                    *tail,
                ]
        return None


@dataclass(kw_only=True)
class StatedCollection(StatedParts):
    """
    The parts a query states for an unordered relation, where a ``...`` allows further
    parts besides them.
    """

    def parts_of(self, *, part_classes: Sequence[type]) -> list[Any] | None:
        stated = [part for part in self.parts if part is not ...]
        remaining = list(part_classes)
        for part in stated:
            part_class = self.class_of(part=part)
            if part_class not in remaining:
                return None
            remaining.remove(part_class)
        if remaining and not self.is_open:
            return None
        return [
            *stated,
            *(self.drawn_part(part_class=part_class) for part_class in remaining),
        ]


# %% grounding the structures of a query


@dataclass(kw_only=True)
class WeighedStructure:
    """
    A structure a query allows, with its unnormalized log probability.
    """

    query: Match
    """
    The query with the parts of every relation stated.
    """

    part_classes: dict[str, list[type]]
    """
    The concrete class of every part of every relation, in order, keyed by the name of
    the relation.
    """

    log_weight: float = 0.0
    """
    The log of the unnormalized probability of the structure.
    """


@dataclass(kw_only=True)
class StructureGrounding:
    """
    Gives the distribution over the structures a query of a relational circuit allows.

    A relation of the query is given its parts, among which ``...`` allows further parts
    of the classes the relation was fitted on, as :class:`StatedParts` reads them; the
    query's conditions constrain the classes of the parts, as
    :class:`PartClassConditionTranslator` reads them, and alternative structures are the
    alternatives of an :func:`~krrood.entity_query_language.factories.or_` of patterns.
    """

    relational_circuit: RelationalProbabilisticCircuit
    """
    The fitted relational circuit whose structures are weighed.
    """

    open_structure_limits: OpenStructureLimits = field(
        default_factory=OpenStructureLimits
    )
    """
    How many structures of a relation left open are weighed.
    """

    @property
    def templates(self) -> dict[str, ExchangeableDistributionTemplate]:
        """
        The fitted template of every relation of the circuit, keyed by its name.
        """
        return self.relational_circuit.exchangeable_distribution_templates

    def leaves_structure_open(self, *, query: Match | OR) -> bool:
        """
        :param query: A query of the class of the circuit, or alternatives of them.
        :return: Whether the query allows more than the one structure it states; a
            query of another class states no structure of the circuit.
        """
        if isinstance(query, OR):
            return True
        if query._type_ is not self.relational_circuit.class_:
            return False
        return any(
            name in query._kwargs_
            and StatedParts.from_value(
                value=query._kwargs_[name], is_ordered=template.relation.is_ordered
            ).is_open
            for name, template in self.templates.items()
        )

    def ground(self, *, query: Match | OR) -> StructureDistribution:
        """
        :param query: A query of the class of the circuit, or alternatives of them.
        :return: The distribution over the structures the query allows, the impossible
            ones left out.
        :raises NoPossibleStructureError: If every structure is impossible.
        :raises SameStructureTwiceError: If two alternatives have the same structure.
        """
        structures = self.weighed_structures(query=query)
        possible = [
            structure for structure in structures if structure.log_weight > -np.inf
        ]
        if not possible:
            raise NoPossibleStructureError(query=query)
        number_of_positions = {
            name: max(len(structure.part_classes[name]) for structure in possible) + 1
            for name in self.templates
        }
        positions = [
            variable
            for name, template in self.templates.items()
            for variable in template.relation.position_variables(
                number_of_positions=number_of_positions[name]
            )
        ]
        structure_queries = {}
        log_weights = []
        for structure in possible:
            key = tuple(
                position
                for name, template in self.templates.items()
                for position in template.relation.positions_of_part_classes(
                    part_classes=structure.part_classes[name],
                    number_of_positions=number_of_positions[name],
                )
            )
            if key in structure_queries:
                raise SameStructureTwiceError(
                    first=structure_queries[key], second=structure.query
                )
            structure_queries[key] = structure.query
            log_weights.append(structure.log_weight)
        return StructureDistribution(
            circuit=self.circuit_of_structures(
                positions=positions,
                keys=list(structure_queries),
                log_weights=np.array(log_weights) - logsumexp(log_weights),
            ),
            structure_queries=structure_queries,
        )

    @staticmethod
    def circuit_of_structures(
        *,
        positions: list[Variable],
        keys: list[tuple[type | EmptyPosition, ...]],
        log_weights: npt.NDArray[np.float64],
    ) -> ProbabilisticCircuit:
        """
        :param positions: The variables of the positions of every relation.
        :param keys: The value of every variable for every structure.
        :param log_weights: The log of the probability of every structure.
        :return: The mixture that gives every structure its probability.
        """
        circuit = ProbabilisticCircuit()
        mixture = SumUnit(probabilistic_circuit=circuit)
        for key, log_weight in zip(keys, log_weights):
            structure = ProductUnit(probabilistic_circuit=circuit)
            for variable, value in zip(positions, key):
                structure.add_subcircuit(
                    leaf(
                        SymbolicDistribution(
                            variable=variable, probabilities={hash(value): 1.0}
                        ),
                        probabilistic_circuit=circuit,
                    )
                )
            mixture.add_subcircuit(structure, log_weight)
        return circuit

    def weighed_structures(self, *, query: Match | OR) -> list[WeighedStructure]:
        """
        :param query: A query of the class of the circuit, or alternatives of them.
        :return: Every structure the query allows, with its unnormalized log
            probability.
        """
        structures = [
            structure
            for alternative in self.alternatives(query=query)
            for structure in self.structures_of_alternative(alternative=alternative)
        ]
        order_log_probabilities = sum(
            template.order_log_probabilities(
                sequences=[structure.part_classes[name] for structure in structures]
            )
            for name, template in self.templates.items()
        )
        for structure, order_log_probability in zip(
            structures, order_log_probabilities
        ):
            structure.log_weight = self.structure_log_weight(
                structure=structure, order_log_probability=order_log_probability
            )
        return structures

    @staticmethod
    def alternatives(*, query: Match | OR) -> list[Match]:
        """
        :param query: A query, or alternatives of them.
        :return: The patterns of the alternatives.
        :raises AlternativeIsNotAPatternError: If an alternative is not a pattern.
        """
        if isinstance(query, Match):
            return [query]
        alternatives = flatten_operands(query, OR)
        for alternative in alternatives:
            if (
                not isinstance(alternative, MatchedEntity)
                or alternative._match_ is None
            ):
                raise AlternativeIsNotAPatternError(alternative=alternative)
        return [alternative._match_ for alternative in alternatives]

    def structures_of_alternative(
        self, *, alternative: Match
    ) -> list[WeighedStructure]:
        """
        :param alternative: A query of the class of the circuit.
        :return: The query of every structure it allows that satisfies its conditions;
            the alternative itself, if it gives every relation its parts.
        """
        if not self.leaves_structure_open(query=alternative):
            return [
                WeighedStructure(
                    query=alternative,
                    part_classes=self.classes_of_parts(
                        parts={
                            name: alternative._kwargs_[name] for name in self.templates
                        }
                    ),
                )
            ]
        condition = self.part_class_condition(alternative=alternative)
        parts_of_relations = [
            [
                (name, parts)
                for parts in self.alternative_parts(
                    name=name, value=alternative._kwargs_[name], condition=condition
                )
            ]
            for name in self.templates
        ]
        structures = []
        for parts_of_each_relation in itertools.product(*parts_of_relations):
            parts = dict(parts_of_each_relation)
            part_classes = self.classes_of_parts(parts=parts)
            if not condition.admits(part_classes=part_classes):
                continue
            structures.append(
                WeighedStructure(
                    query=alternative._pattern_copy_(
                        replaced_values=parts,
                        satisfied_conditions=tuple(alternative._where_conditions_),
                    ),
                    part_classes=part_classes,
                )
            )
        return structures

    @staticmethod
    def classes_of_parts(*, parts: dict[str, Sequence[Any]]) -> dict[str, list[type]]:
        """
        :param parts: The parts of every relation, in order, keyed by its name.
        :return: The class of every part of every relation, in the same order.
        """
        return {
            name: [StatedParts.class_of(part=part) for part in relation_parts]
            for name, relation_parts in parts.items()
        }

    def part_class_condition(
        self, *, alternative: Match
    ) -> PartClassConditionTranslator:
        """
        :param alternative: A query of the class of the circuit.
        :return: The translator of the alternative's conditions on the classes of its
            parts.
        :raises UnsupportedConditionOnOpenStructureError: If a condition of the
            alternative is on something else.
        """
        condition = PartClassConditionTranslator(
            conditions_root=(
                and_(*alternative._where_conditions_)
                if alternative._where_conditions_
                else None
            ),
            owner_class=self.relational_circuit.class_,
            templates=self.templates,
        )
        condition.check_every_condition_is_on_part_classes()
        return condition

    def alternative_parts(
        self, *, name: str, value: Any, condition: PartClassConditionTranslator
    ) -> list[list[Any]]:
        """
        :param name: The name of a relation of the circuit.
        :param value: What the query assigns the relation.
        :param condition: The query's conditions on the classes of its parts.
        :return: The alternative parts of the relation the value and the conditions
            allow, as :meth:`StatedParts.parts_of` gives them.
        """
        template = self.templates[name]
        stated = StatedParts.from_value(
            value=value, is_ordered=template.relation.is_ordered
        )
        if not stated.is_open:
            return [list(value)]
        return [
            stated.parts_of(part_classes=part_classes)
            for part_classes in template.part_classes_left_open(
                class_circuit=self.relational_circuit.class_probabilistic_circuit,
                limits=self.open_structure_limits,
                admitted=lambda part_classes: (
                    stated.parts_of(part_classes=part_classes) is not None
                    and condition.admits(part_classes={name: part_classes})
                ),
            )
        ]

    def structure_log_weight(
        self, *, structure: WeighedStructure, order_log_probability: float
    ) -> float:
        """
        :param structure: A structure of the relations of the circuit.
        :param order_log_probability: The log of the probability of the order of the
            parts of every relation, as :meth:`ExchangeableDistributionTemplate.order_log_probabilities`
            gives it.
        :return: The log of the unnormalized probability of the structure: the
            probability the class circuit gives its counts, with the counts every
            relation's order explains replaced by the probability of that order.
        """
        all_counts: dict[str, int] = {}
        counts_explained_by_order: dict[str, int] = {}
        for name, template in self.templates.items():
            part_classes = structure.part_classes[name]
            all_counts.update(
                template.relation.counts_of_part_classes(part_classes=part_classes)
            )
            all_counts.update(
                template.relation.transition_counts_of_part_classes(
                    part_classes=part_classes
                )
            )
            counts_explained_by_order.update(
                template.counts_explained_by_order(part_classes=part_classes)
            )
        counts_log_probability = self.counts_log_probability(counts=all_counts)
        if counts_log_probability == -np.inf or order_log_probability == -np.inf:
            return -np.inf
        if counts_explained_by_order == all_counts:
            return order_log_probability
        return (
            counts_log_probability
            - self.counts_log_probability(counts=counts_explained_by_order)
            + order_log_probability
        )

    def counts_log_probability(self, *, counts: dict[str, int]) -> float:
        """
        :param counts: Numbers of parts or of successions of part classes, keyed by
            the name of their count.
        :return: The log of the probability the class circuit gives exactly these
            counts.
        """
        if not counts:
            return 0.0
        class_circuit = self.relational_circuit.class_probabilistic_circuit
        return class_circuit.marginal_log_likelihood(
            point={
                class_circuit.get_variable_by_name(name): count
                for name, count in counts.items()
            }
        )
