"""
The distribution over the structures a query of a relational circuit allows: which parts
of which concrete classes each relation holds, and in which order.
"""

from __future__ import annotations

import itertools
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt
from scipy.special import logsumexp
from typing_extensions import TYPE_CHECKING, Any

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

    A relation of the query is given its parts or left open with ``...``, which allows
    any parts of the classes the relation was fitted on; alternative structures are the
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
        return any(query._kwargs_.get(name) is ... for name in self.templates)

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
        :return: The query of every structure it allows; the alternative itself, if it
            gives every relation its parts.
        """
        parts_of_relations = [
            [
                (name, parts)
                for parts in self.alternative_parts(
                    template=template, value=alternative._kwargs_[name]
                )
            ]
            for name, template in self.templates.items()
        ]
        if not self.leaves_structure_open(query=alternative):
            return [
                WeighedStructure(
                    query=alternative,
                    part_classes={
                        name: [part._type_ for part in parts]
                        for [(name, parts)] in parts_of_relations
                    },
                )
            ]
        return [
            WeighedStructure(
                query=alternative._pattern_copy_(
                    replaced_values=dict(parts_of_each_relation)
                ),
                part_classes={
                    name: [part._type_ for part in parts]
                    for name, parts in parts_of_each_relation
                },
            )
            for parts_of_each_relation in itertools.product(*parts_of_relations)
        ]

    def alternative_parts(
        self, *, template: ExchangeableDistributionTemplate, value: Any
    ) -> list[list[Match]]:
        """
        :param template: The fitted template of a relation.
        :param value: What the query assigns the relation.
        :return: The alternative parts of the relation the value allows; a relation
            left open gets every part a pattern of its class with all of its fields left
            to be drawn.
        """
        if value is not ...:
            return [list(value)]
        return [
            [Match(_factory_=part_class)(...) for part_class in part_classes]
            for part_classes in template.part_classes_left_open(
                class_circuit=self.relational_circuit.class_probabilistic_circuit,
                limits=self.open_structure_limits,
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
