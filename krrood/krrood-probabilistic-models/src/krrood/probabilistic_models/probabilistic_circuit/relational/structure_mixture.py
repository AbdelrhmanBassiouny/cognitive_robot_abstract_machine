"""
Grounding a relational circuit into a mixture over the structures a query allows: which
parts of which concrete classes each relation holds, and in which order.
"""

from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass, replace

import numpy as np
from scipy.special import logsumexp
from typing_extensions import TYPE_CHECKING, Any

from krrood.entity_query_language.factories import a
from krrood.entity_query_language.query.alternative_values import AlternativeValues
from krrood.entity_query_language.query.match import Match
from krrood.probabilistic_models.probabilistic_circuit.groundable_circuit import (
    GroundableCircuit,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    ImpossibleEvidenceError,
    NoPossibleStructureError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.exchangeable_grounding import (
    GroundingMode,
)

if TYPE_CHECKING:
    from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
        ExchangeableDistributionTemplate,
        RelationalProbabilisticCircuit,
    )

# %% a mixture over structures


@dataclass(kw_only=True)
class GroundedStructure:
    """
    One structure a query allows, with its weight and the circuit grounded for it.
    """

    query: Match
    """
    The query with the parts of every relation stated.
    """

    log_weight: float
    """
    The log of the probability of the structure among the structures of its mixture.
    """

    circuit: GroundableCircuit
    """
    The relational circuit grounded for :attr:`query`.
    """

    def part_classes(self, *, relation_name: str) -> list[type]:
        """
        :param relation_name: The name of a relation of the queried class.
        :return: The concrete class of every part the structure gives the relation, in
            order.
        """
        return [part._type_ for part in self.query._kwargs_[relation_name]]


@dataclass(kw_only=True)
class StructureMixture:
    """
    A mixture over the structures a query allows, each with its weight and its grounded
    circuit.

    The structures have different variables, so the mixture answers queries structure by
    structure rather than as one circuit.
    """

    structures: list[GroundedStructure]
    """
    The structures, each with a positive weight; the weights sum to one.
    """

    @classmethod
    def from_unnormalized(
        cls, *, structures: list[GroundedStructure]
    ) -> StructureMixture:
        """
        :param structures: Structures whose weights are proportional to their
            probabilities.
        :return: The mixture of the structures, their weights scaled to sum to one.
        """
        normalizer = logsumexp([structure.log_weight for structure in structures])
        return cls(
            structures=[
                replace(structure, log_weight=structure.log_weight - normalizer)
                for structure in structures
            ]
        )

    @property
    def probabilities(self) -> np.ndarray:
        """
        The probability of every structure, in the order of :attr:`structures`.
        """
        return np.exp([structure.log_weight for structure in self.structures])

    def most_probable_structure(self) -> GroundedStructure:
        """
        :return: The structure of the highest weight.
        """
        return max(self.structures, key=lambda structure: structure.log_weight)

    def sample_structures(
        self, *, number_of_samples: int, generator: np.random.Generator
    ) -> list[GroundedStructure]:
        """
        :param number_of_samples: How many structures to draw.
        :param generator: Where the random draws come from.
        :return: Structures drawn by their weights, with repetitions.
        """
        drawn = generator.choice(
            len(self.structures), size=number_of_samples, p=self.probabilities
        )
        return [self.structures[index] for index in drawn]

    def conditioned(self, *, evidence: dict[str, Any]) -> StructureMixture:
        """
        :param evidence: Values of variables every structure has, keyed by their names.
        :return: The mixture given the evidence: each structure weighed by the
            likelihood it gives the evidence and its circuit conditioned on it; the
            structures that rule the evidence out are dropped.
        :raises ImpossibleEvidenceError: If every structure rules out the evidence.
        """
        conditioned = []
        for structure in self.structures:
            variable_of_name = {
                variable.name: variable for variable in structure.circuit.variables
            }
            conditioning = structure.circuit.log_conditional(
                {variable_of_name[name]: value for name, value in evidence.items()}
            )
            if conditioning.log_likelihood == -np.inf:
                continue
            conditioned.append(
                replace(
                    structure,
                    log_weight=structure.log_weight + conditioning.log_likelihood,
                    circuit=conditioning.distribution,
                )
            )
        if not conditioned:
            raise ImpossibleEvidenceError(evidence=evidence)
        return self.from_unnormalized(structures=conditioned)


# %% grounding the structures of a query


@dataclass(kw_only=True)
class StructureGrounding:
    """
    Grounds a relational circuit into a mixture over the structures a query allows.

    A relation of the query is given its parts, or several alternatives of them with
    :func:`~krrood.entity_query_language.factories.one_of`.
    """

    relational_circuit: RelationalProbabilisticCircuit
    """
    The fitted relational circuit to ground.
    """

    grounding_mode: GroundingMode = GroundingMode.SAMPLED
    """
    How each structure's grounding represents the aggregation statistics its query
    leaves undetermined.
    """

    def ground(self, *, query: Match) -> StructureMixture:
        """
        :param query: A query of the class of the circuit, giving every relation of it
            parts or alternatives of them.
        :return: The mixture over the structures the query allows, the impossible ones
            left out.
        :raises NoPossibleStructureError: If every structure is impossible.
        """
        structures = []
        for structure_query in self.structure_queries(query=query):
            log_weight = self.structure_log_weight(structure_query=structure_query)
            if log_weight == -np.inf:
                continue
            structure_query.resolve()
            structures.append(
                GroundedStructure(
                    query=structure_query,
                    log_weight=log_weight,
                    circuit=self.relational_circuit.ground(
                        structure_query, self.grounding_mode
                    ),
                )
            )
        if not structures:
            raise NoPossibleStructureError(query=query)
        return StructureMixture.from_unnormalized(structures=structures)

    def structure_queries(self, *, query: Match) -> list[Match]:
        """
        :param query: A query of the class of the circuit.
        :return: One query per structure the query allows, giving every relation its
            parts.
        """
        parts_of_relations = [
            [
                (relation_name, parts)
                for parts in self.alternative_parts(
                    template=template, value=query._kwargs_[relation_name]
                )
            ]
            for relation_name, template in self.relational_circuit.exchangeable_distribution_templates.items()
        ]
        return [
            a(query._type_)(
                **copy.deepcopy({**query._kwargs_, **dict(parts_of_each_relation)})
            )
            for parts_of_each_relation in itertools.product(*parts_of_relations)
        ]

    @staticmethod
    def alternative_parts(
        *, template: ExchangeableDistributionTemplate, value: Any
    ) -> list[list[Match]]:
        """
        :param template: The fitted template of a relation.
        :param value: What the query assigns the relation.
        :return: The alternative parts of the relation the value allows.
        """
        if isinstance(value, AlternativeValues):
            return [list(parts) for parts in value.values]
        return [list(value)]

    def structure_log_weight(self, *, structure_query: Match) -> float:
        """
        :param structure_query: A query giving every relation its parts.
        :return: The log of the unnormalized probability of the structure: the
            probability the class circuit gives its counts, with the counts and
            successions of every ordered relation replaced by the probability of its
            order.
        """
        all_counts: dict[str, int] = {}
        ordered_counts: dict[str, int] = {}
        order_log_probabilities = []
        for (
            relation_name,
            template,
        ) in self.relational_circuit.exchangeable_distribution_templates.items():
            part_classes = [
                part._type_ for part in structure_query._kwargs_[relation_name]
            ]
            counts = {
                **template.relation.counts_of_part_classes(part_classes=part_classes),
                **template.relation.transition_counts_of_part_classes(
                    part_classes=part_classes
                ),
            }
            all_counts.update(counts)
            order_log_probability = template.order_log_probability(
                part_classes=part_classes
            )
            if order_log_probability is None:
                continue
            ordered_counts.update(counts)
            order_log_probabilities.append(order_log_probability)
        counts_log_probability = self.counts_log_probability(counts=all_counts)
        if counts_log_probability == -np.inf or -np.inf in order_log_probabilities:
            return -np.inf
        return (
            counts_log_probability
            - self.counts_log_probability(counts=ordered_counts)
            + sum(order_log_probabilities)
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
        variable_of_name = {
            variable.name: variable for variable in class_circuit.variables
        }
        return class_circuit.log_conditional(
            {variable_of_name[name]: count for name, count in counts.items()}
        ).log_likelihood
