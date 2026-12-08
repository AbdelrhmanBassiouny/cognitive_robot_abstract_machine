"""
Relational probabilistic circuits.

.. note::
    This module deliberately bridges ``krrood.probabilistic_models`` and ``krrood``: it
    imports krrood feature extraction here, while ``krrood.parametrization.model_registries``
    imports :class:`RelationalProbabilisticCircuit` back. This bidirectional coupling
    predates the relational refactor and is kept intentionally; it is the seam where
    krrood's symbolic feature extraction meets probabilistic_model's circuits.
"""

from __future__ import annotations

import copy
import itertools
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace

import numpy as np
import numpy.typing as npt
import pandas as pd
from typing_extensions import TYPE_CHECKING, Any, Callable, Hashable

from krrood.class_diagrams.utils import common_base_class
from krrood.ormatic.data_access_objects.schema import (
    DataAccessObjectSchema,
    get_dao_schema,
)
from krrood.ormatic.data_access_objects.helper import get_data_access_object_class
from krrood.parametrization.feature_extraction.aggregations import (
    compute_aggregation_statistics,
)
from krrood.parametrization.feature_extraction.feature_extractor import FeatureExtractor
from krrood.parametrization.feature_extraction.exchangeable_relation import (
    EmptyPosition,
    ExchangeableRelation,
)
from krrood.patterns.field_metadata import JSONMetadata

if TYPE_CHECKING:
    from krrood.entity_query_language.query.match import Match
    from krrood.probabilistic_models.probabilistic_circuit.relational.open_structure_limits import (
        OpenStructureLimits,
    )
    from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
        ProbabilisticCircuit,
    )
    from krrood.random_events.product_algebra import SimpleEvent
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.learning.learning_method import LearningMethod
from krrood.probabilistic_models.learning.structure.jpt.variables import (
    infer_variables_from_dataframe,
)
from krrood.probabilistic_models.probabilistic_model import PartialPointType
from krrood.probabilistic_models.probabilistic_circuit.groundable_circuit import (
    GroundableCircuit,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    CircuitNotFittedError,
    InstanceNotOfClassError,
    MixedCircuitTypesError,
    NoCommonSuperclassError,
    OpenRelationNotCountedError,
    SeveralPartClassesError,
    UnknownExchangeablePartsError,
    UnknownPartClassError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.exchangeable_grounding import (
    CircuitType,
    GroundedPartTemplate,
    GroundingMode,
    RelationalGrounding,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.markov_chain import (
    PartClassChain,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.part_learning_methods import (
    PartLearningMethods,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.template import (
    RelationalDistributionTemplate,
)
from krrood.random_events.variable import Variable


@dataclass
class PartTrainingTable:
    """
    The rows the template of one exchangeable part is fitted on.
    """

    part_instances: list[Any]
    """
    The parts of every training instance, in row order.
    """

    rows: pd.DataFrame
    """
    One row per part: its instance's aggregation statistics, then its own attributes.
    """

    aggregation_names: list[str]
    """
    The names of the aggregation statistic columns.
    """

    example_positions: list[int]
    """
    Per row, the position among the training instances of the instance the part belongs
    to.
    """

    def one_part_per_example(self, *, seed: int) -> PartTrainingTable:
        """
        :param seed: The seed of the draw.
        :return: The table of one part per training instance that has any, drawn at
            random among its parts, in the order of the instances.
        """
        generator = np.random.default_rng(seed)
        positions = pd.Series(self.example_positions)
        drawn = [
            int(generator.choice(rows_of_example.index.to_numpy()))
            for _, rows_of_example in positions.groupby(positions, sort=True)
        ]
        return replace(
            self,
            part_instances=[self.part_instances[row] for row in drawn],
            rows=self.rows.iloc[drawn].reset_index(drop=True),
            example_positions=[self.example_positions[row] for row in drawn],
        )


@dataclass
class RelationalTrainingTables:
    """
    The tables a relational circuit is fitted on.
    """

    example_rows: pd.DataFrame
    """
    One row per training instance: its attributes and aggregation statistics.
    """

    part_tables: dict[str, PartTrainingTable]
    """
    The table of each exchangeable part.
    """


@dataclass(kw_only=True)
class ExchangeableDistributionTemplate(RelationalDistributionTemplate, ABC):
    """
    The fitted templates of one exchangeable (many-to-many) relation, one per concrete
    class of its parts, with the owner's aggregation statistics of the relation as
    latent variables, and the distribution of the structures of the relation.

    The class of a part chooses its template and is never a variable.
    """

    relation: ExchangeableRelation
    """
    The relation, with the concrete classes of its parts.
    """

    part_class_templates: list[RelationalProbabilisticCircuit]
    """
    The fitted template of every concrete class of the parts of the relation.
    """

    latent_variables: list[Variable] = field(default_factory=list)
    """
    Variables shared between the parent and child circuits that are used for
    conditioning but are not part of the final grounded distribution.
    """

    @property
    def template_distribution(self) -> RelationalProbabilisticCircuit:
        """
        The template of the parts of a relation whose parts are of one concrete class.

        :raises SeveralPartClassesError: If the parts are of several concrete classes.
        """
        if len(self.part_class_templates) != 1:
            raise SeveralPartClassesError(
                relation_name=self.relation.wrapped_field.name,
                part_classes=[
                    template.class_ for template in self.part_class_templates
                ],
            )
        return self.part_class_templates[0]

    def template_of_part_class(
        self, *, part_class: type
    ) -> RelationalProbabilisticCircuit:
        """
        :param part_class: A concrete class of parts of the relation.
        :return: The template of the parts of that class.
        :raises UnknownPartClassError: If no part of that class was in the relation when
            it was fitted.
        """
        for template in self.part_class_templates:
            if template.class_ is part_class:
                return template
        raise UnknownPartClassError(
            relation_name=self.relation.wrapped_field.name,
            part_class=part_class,
            fitted_part_classes=[
                template.class_ for template in self.part_class_templates
            ],
        )

    @abstractmethod
    def order_log_probabilities(
        self, *, sequences: Sequence[Sequence[type]]
    ) -> npt.NDArray[np.float64]:
        """
        Score the order of the classes of several structures.

        :param sequences: The concrete class of every part of the relation, in order,
            for several structures of it.
        :return: For every structure, the log of the probability of the order of its
            classes given the number of parts of every class, up to a constant shared
            by all of them.
        """

    @abstractmethod
    def counts_explained_by_order(
        self, *, part_classes: Sequence[type]
    ) -> dict[str, int]:
        """
        Give the counts the order of the classes already determines.

        :param part_classes: The concrete class of every part of the relation, in order.
        :return: The counts of the class circuit, keyed by their names, whose
            probability :meth:`order_log_probabilities` already gives.
        """

    @abstractmethod
    def part_classes_left_open(
        self,
        *,
        class_circuit: GroundableCircuit,
        limits: OpenStructureLimits,
        admitted: Callable[[tuple[type, ...]], bool] | None = None,
    ) -> list[tuple[type, ...]]:
        """
        List the structures a relation left open may have.

        :param class_circuit: The fitted circuit of the owner class, which models the
            counts of the relation.
        :param limits: How many structures to give.
        :param admitted: Whether a structure, given by the classes of its parts in
            order, may be given at all; every structure may if ``None``.
        :return: The classes of the parts of the most probable admitted structures the
            relation may have, most probable first, as many as the limits allow.
        """

    def counts_in_support(
        self, *, class_circuit: GroundableCircuit
    ) -> set[tuple[int, ...]]:
        """
        Collect the counts of the relation the class circuit allows.

        :param class_circuit: The fitted circuit of the owner class, which models the
            counts of the relation.
        :return: The numbers of parts of every counted class, in the order of the
            relation's counted part classes, that the class circuit's support allows.
        :raises OpenRelationNotCountedError: If the class circuit does not model the
            counts of the relation.
        """
        if not self.relation.counted_part_classes:
            raise OpenRelationNotCountedError(
                relation_name=self.relation.wrapped_field.name
            )
        count_variables = self.count_variables(class_circuit=class_circuit)
        return set(
            itertools.chain.from_iterable(
                self.counts_in_simple_event(
                    simple_event=simple_event, count_variables=count_variables
                )
                for simple_event in class_circuit.marginal(
                    count_variables
                ).support.simple_sets
            )
        )

    @staticmethod
    def counts_in_simple_event(
        *, simple_event: SimpleEvent, count_variables: list[Variable]
    ) -> Iterator[tuple[int, ...]]:
        """
        Enumerate the counts one simple event of the support allows.

        :param simple_event: A simple event over the count variables.
        :param count_variables: The variables of the counts, in their order.
        :return: Every combination of integers the event holds, one per variable.
        """
        return itertools.product(
            *(
                simple_event[variable].contained_integers()
                for variable in count_variables
            )
        )

    @staticmethod
    def admits_part_classes(
        *,
        part_classes: tuple[type, ...],
        limits: OpenStructureLimits,
        admitted: Callable[[tuple[type, ...]], bool] | None,
    ) -> bool:
        """
        Decide whether a structure may be given for a relation left open.

        :param part_classes: The classes of the parts of the structure, in order.
        :param limits: The limits on the number of parts.
        :param admitted: Whether a structure may be given at all; every structure may
            if ``None``.
        :return: Whether the structure has an allowed number of parts and is admitted.
        """
        return limits.allows_number_of_parts(number_of_parts=len(part_classes)) and (
            admitted is None or admitted(part_classes)
        )

    def count_variables(self, *, class_circuit: GroundableCircuit) -> list[Variable]:
        """
        Look up the count variables of the relation in the class circuit.

        :param class_circuit: The fitted circuit of the owner class.
        :return: The variables of the counts of the relation's counted part classes, in
            their order.
        """
        return [
            class_circuit.get_variable_by_name(name)
            for name in self.relation.count_names
        ]

    def aggregation_statistic_values(self, *, instance: Any) -> dict[Variable, Any]:
        """
        :param instance: An object holding the relation, such as one constructed from a
            query.
        :return: The values of the aggregation statistics of the relation in the object,
            declared and counted, keyed by their latent variable.
        """
        statistics = compute_aggregation_statistics(
            instance, self.relation.wrapped_field.name, self.latent_variables
        )
        latent_variable_by_name = {
            variable.name: variable for variable in self.latent_variables
        }
        statistics.update(
            {
                latent_variable_by_name[name]: count
                for name, count in self.relation.counts_in(instance=instance).items()
            }
        )
        return statistics

    def query_shape_of_part(self, *, part: Match) -> Hashable:
        """
        :param part: A query part of the relation.
        :return: What the grounding of the part depends on: its class and the shape of
            its query under the template of that class.
        """
        return part._type_, self.template_of_part_class(
            part_class=part._type_
        ).query_shape(query=part)

    def grounded_templates_of_parts(
        self, *, parts: list[Match], ground: Callable[[Match], CircuitType]
    ) -> list[GroundedPartTemplate[CircuitType]]:
        """
        :param parts: The query parts, one per child object of the relation.
        :param ground: Grounds the template of the class of one query part for it.
        :return: The grounded template of every part. Parts whose queries have the same
            shape share one grounding.
        """
        groundings: dict[Hashable, tuple[CircuitType, str]] = {}
        result = []
        for index, part in enumerate(parts):
            prefix = self._prefix_for_part(part, index)
            shape = self.query_shape_of_part(part=part)
            if shape not in groundings:
                groundings[shape] = (ground(part), prefix)
            circuit, grounded_prefix = groundings[shape]
            result.append(
                GroundedPartTemplate(
                    circuit=circuit,
                    grounded_prefix=grounded_prefix,
                    prefix=prefix,
                    template_distribution=self.template_of_part_class(
                        part_class=part._type_
                    ),
                )
            )
        return result

    def variable_of_part(
        self, *, variable: Variable, part: GroundedPartTemplate[Any]
    ) -> Variable:
        """
        :param variable: A variable of the grounded template of a part.
        :param part: The grounded template of the part.
        :return: The variable under the namespace of the part.
        """
        if variable in part.template_distribution.class_probabilistic_circuit.variables:
            return type(variable)(
                name=f"{part.prefix}.{variable.name}", domain=variable.domain
            )
        if part.prefix == part.grounded_prefix:
            return variable
        return type(variable)(
            name=part.prefix + variable.name[len(part.grounded_prefix) :],
            domain=variable.domain,
        )


@dataclass(kw_only=True)
class UnorderedDistributionTemplate(ExchangeableDistributionTemplate):
    """
    The fitted templates of an unordered relation, such as a set, whose structure is the
    number of parts of every class, as the class circuit models it.
    """

    def order_log_probabilities(
        self, *, sequences: Sequence[Sequence[type]]
    ) -> npt.NDArray[np.float64]:
        """
        The parts of a set have no order, so every structure has its one order with
        certainty.
        """
        return np.zeros(len(sequences))

    def counts_explained_by_order(
        self, *, part_classes: Sequence[type]
    ) -> dict[str, int]:
        return {}

    def part_classes_left_open(
        self,
        *,
        class_circuit: GroundableCircuit,
        limits: OpenStructureLimits,
        admitted: Callable[[tuple[type, ...]], bool] | None = None,
    ) -> list[tuple[type, ...]]:
        """
        The structures are the numbers of parts of every class the class circuit gives a
        probability.

        :raises OpenRelationNotCountedError: If the class circuit does not model the
            counts of the relation.
        """
        count_variables = self.count_variables(class_circuit=class_circuit)
        allowed_counts = [
            counts
            for counts in self.counts_in_support(class_circuit=class_circuit)
            if self.admits_counts(counts=counts, limits=limits, admitted=admitted)
        ]
        log_probabilities = {
            counts: self.log_probability_of_counts(
                class_circuit=class_circuit,
                count_variables=count_variables,
                counts=counts,
            )
            for counts in allowed_counts
        }
        most_probable_first = sorted(
            log_probabilities, key=log_probabilities.get, reverse=True
        )
        probabilities = np.exp(
            [log_probabilities[counts] for counts in most_probable_first]
        )
        if not probabilities.sum() > 0.0:
            return []
        kept = limits.most_probable_kept(
            probabilities=probabilities / probabilities.sum()
        )
        return [
            self.part_classes_of_counts(counts=counts)
            for counts in most_probable_first[:kept]
        ]

    @staticmethod
    def log_probability_of_counts(
        *,
        class_circuit: GroundableCircuit,
        count_variables: list[Variable],
        counts: tuple[int, ...],
    ) -> float:
        """
        Evaluate the class circuit at some counts of the relation.

        :param class_circuit: The fitted circuit of the owner class.
        :param count_variables: The variables of the counts, in their order.
        :param counts: The number of parts of every counted part class.
        :return: The log of the probability the class circuit gives the counts.
        """
        return class_circuit.marginal_log_likelihood(
            point=dict(zip(count_variables, counts))
        )

    def admits_counts(
        self,
        *,
        counts: tuple[int, ...],
        limits: OpenStructureLimits,
        admitted: Callable[[tuple[type, ...]], bool] | None,
    ) -> bool:
        """
        Decide whether the structure of some counts may be given.

        :param counts: The number of parts of every counted part class.
        :param limits: The limits on the number of parts.
        :param admitted: Whether a structure may be given at all; every structure may
            if ``None``.
        :return: Whether the counts sum to an allowed number of parts and their
            structure is admitted.
        """
        return limits.allows_number_of_parts(number_of_parts=sum(counts)) and (
            admitted is None or admitted(self.part_classes_of_counts(counts=counts))
        )

    def part_classes_of_counts(self, *, counts: tuple[int, ...]) -> tuple[type, ...]:
        """
        Spell out the structure that some counts of part classes describe.

        :param counts: The number of parts of every counted part class, in the order of
            the relation's counted part classes.
        :return: The class of every part, those of one class next to each other.
        """
        return tuple(
            itertools.chain.from_iterable(
                itertools.repeat(part_class, count)
                for part_class, count in zip(self.relation.counted_part_classes, counts)
            )
        )


@dataclass(kw_only=True)
class OrderedDistributionTemplate(ExchangeableDistributionTemplate):
    """
    The fitted templates of an ordered relation, such as a list, with a chain over the
    concrete classes of its parts that gives the probability of every order of them.

    Given the classes of the parts in order, their attributes stay exchangeable: the
    template of a part depends on its class, never on its position.
    """

    part_class_chain: PartClassChain
    """
    The chain over the classes of the parts, fitted on their order in every training
    instance.
    """

    def order_log_probabilities(
        self, *, sequences: Sequence[Sequence[type]]
    ) -> npt.NDArray[np.float64]:
        """
        The probability of a structure is that of its sequence under the circuit of
        :attr:`part_class_chain`; a sequence of a class the chain does not know is
        impossible.
        """
        if not sequences:
            return np.zeros(0)
        number_of_positions = max(len(sequence) for sequence in sequences) + 1
        positions = self.relation.position_variables(
            number_of_positions=number_of_positions
        )
        circuit = self.part_class_chain.to_circuit(positions=positions)
        known = [
            all(part_class in self.relation.part_classes for part_class in sequence)
            for sequence in sequences
        ]
        log_probabilities = np.full(len(sequences), -np.inf)
        if not any(known):
            return log_probabilities
        log_probabilities[known] = circuit.log_likelihood(
            events=np.array(
                [
                    self.relation.positions_of_part_classes(
                        part_classes=sequence, number_of_positions=number_of_positions
                    )
                    for sequence, is_known in zip(sequences, known)
                    if is_known
                ],
                dtype=object,
            )
        )
        return log_probabilities

    def counts_explained_by_order(
        self, *, part_classes: Sequence[type]
    ) -> dict[str, int]:
        """
        The order gives the number of parts of every class and of every succession of
        classes.
        """
        return {
            **self.relation.counts_of_part_classes(part_classes=part_classes),
            **self.relation.transition_counts_of_part_classes(
                part_classes=part_classes
            ),
        }

    def part_classes_left_open(
        self,
        *,
        class_circuit: GroundableCircuit,
        limits: OpenStructureLimits,
        admitted: Callable[[tuple[type, ...]], bool] | None = None,
    ) -> list[tuple[type, ...]]:
        """
        The structures are the sequences the circuit of :attr:`part_class_chain` gives a
        probability, whose counts of every class the class circuit allows if it models
        them.
        """
        maximum_number_of_parts = (
            self.part_class_chain.maximum_number_of_parts
            if limits.maximum_number_of_parts is None
            else limits.maximum_number_of_parts
        )
        positions = self.relation.position_variables(
            number_of_positions=maximum_number_of_parts + 1
        )
        circuit = self.part_class_chain.to_circuit(positions=positions)
        sequences = [
            sequence
            for sequence in self.sequences_in_support(circuit=circuit)
            if self.admits_part_classes(
                part_classes=sequence, limits=limits, admitted=admitted
            )
        ]
        if not sequences:
            return []
        probabilities = np.exp(self.order_log_probabilities(sequences=sequences))
        order = np.argsort(-probabilities, kind="stable")
        kept = limits.most_probable_kept(
            probabilities=probabilities[order] / probabilities.sum()
        )
        most_probable = [sequences[index] for index in order[:kept]]
        if not self.relation.counted_part_classes:
            return most_probable
        counts_in_support = self.counts_in_support(class_circuit=class_circuit)
        return [
            sequence
            for sequence in most_probable
            if tuple(
                sequence.count(part_class)
                for part_class in self.relation.counted_part_classes
            )
            in counts_in_support
        ]

    @staticmethod
    def sequences_in_support(
        *, circuit: ProbabilisticCircuit
    ) -> list[tuple[type, ...]]:
        """
        List the sequences of classes a chain allows.

        :param circuit: The circuit of a chain over positions.
        :return: Every sequence of classes the circuit gives a probability, each up to
            its first empty position.
        """
        positions_in_support = itertools.chain.from_iterable(
            OrderedDistributionTemplate.positions_in_simple_event(
                simple_event=simple_event, variables=circuit.variables
            )
            for simple_event in circuit.support.simple_sets
        )
        sequences = {
            OrderedDistributionTemplate.part_classes_before_empty_position(
                positions=positions
            )
            for positions in positions_in_support
        }
        return sorted(sequences, key=lambda sequence: (len(sequence), str(sequence)))

    @staticmethod
    def positions_in_simple_event(
        *, simple_event: SimpleEvent, variables: Iterable[Variable]
    ) -> Iterator[tuple[Any, ...]]:
        """
        Enumerate the values of the positions one simple event of the support allows.

        :param simple_event: A simple event over the position variables.
        :param variables: The position variables, in order.
        :return: Every combination of values the event holds, one per position.
        """
        return itertools.product(
            *(
                OrderedDistributionTemplate.values_of_position(
                    simple_event=simple_event, variable=variable
                )
                for variable in variables
            )
        )

    @staticmethod
    def values_of_position(
        *, simple_event: SimpleEvent, variable: Variable
    ) -> list[Any]:
        """
        List the values a simple event allows at one position.

        :param simple_event: A simple event over the position variables.
        :param variable: The variable of the position.
        :return: The classes, or the marker of an empty position, the event holds.
        """
        return [element.element for element in simple_event[variable].simple_sets]

    @staticmethod
    def part_classes_before_empty_position(
        *, positions: tuple[Any, ...]
    ) -> tuple[type, ...]:
        """
        Cut the values of the positions at the first empty one.

        :param positions: The value of every position, in order.
        :return: The classes of the parts before the first empty position.
        """
        return tuple(
            itertools.takewhile(
                lambda value: value is not EmptyPosition.PAST_THE_LAST_PART,
                positions,
            )
        )


@dataclass
class RelationalProbabilisticCircuit:
    """
    A probabilistic circuit that jointly models a class and its relational structure.
    """

    class_: type | None = field(
        init=False, default=None, metadata=JSONMetadata(serialize=True).as_dict()
    )
    """
    The domain class whose instances this distribution models, set by ``fit``.
    """

    class_probabilistic_circuit: GroundableCircuit | None = None
    """
    The fitted joint distribution over the class's scalar attributes and aggregation
    statistics, populated by ``fit``.

    Its type is the one :attr:`learning_method` fits, and the class circuits of all
    exchangeable templates have the same type.
    """

    exchangeable_distribution_templates: dict[str, ExchangeableDistributionTemplate] = (
        field(default_factory=dict)
    )
    """
    Mapping from each exchangeable-part field name to its fitted
    ``ExchangeableDistributionTemplate``.
    """

    monte_carlo_sample_count: int = 10
    """
    Number of Monte-Carlo samples drawn per exchangeable part to integrate out
    aggregation statistics that cannot be determined from the grounding query.

    Must be a positive integer.
    """

    learning_method: LearningMethod = field(default_factory=JointProbabilityTree)
    """
    What the class-level circuit is fitted with.
    """

    part_learning_methods: PartLearningMethods = field(
        default_factory=PartLearningMethods
    )
    """
    What the template distribution of every exchangeable part, nested ones included, is
    fitted with, keyed by attribute accesses on a variable of :attr:`class_`.

    Its default must fit the same circuit type as :attr:`learning_method`.
    """

    schema_information: DataAccessObjectSchema | None = field(init=False, default=None)
    """
    The :class:`~krrood.ormatic.data_access_objects.schema.DataAccessObjectSchema`
    describing the DAO class's columns and relationships.
    """

    feature_extractor: FeatureExtractor | None = field(init=False, default=None)
    """
    Feature extractor built from the training instances.

    ..note::
        Only needed while fitting; grounding derives its aggregation statistics from the
        queried domain object instead, so this stays ``None`` on a deserialized circuit.
    """

    @property
    def exchangeable_relations(self) -> list[ExchangeableRelation]:
        """
        The relations of the class that the circuit models a template of, whose counts
        are variables of the class circuit.
        """
        return [
            template.relation
            for template in self.exchangeable_distribution_templates.values()
        ]

    @staticmethod
    def _build_class_dataframe(
        *,
        feature_extractor: FeatureExtractor,
        instances: list[Any],
        dataframe_from_parent: pd.DataFrame | None,
        relations: list[ExchangeableRelation],
    ) -> pd.DataFrame:
        """
        Build the preprocessed dataframe used to fit the class-level JPT.

        :param feature_extractor: The extractor used to create and preprocess the
            dataframe.
        :param instances: Training instances to extract features from.
        :param dataframe_from_parent: Pre-built dataframe from a parent fit call, or
            ``None``.
        :param relations: The exchangeable relations of the instances, whose counts of
            part classes and of successions of them are each a column of their own.
        :return: A preprocessed, column-sorted dataframe ready for JPT training.
        """
        if dataframe_from_parent is not None:
            return dataframe_from_parent
        dataframe = feature_extractor.create_dataframe(instances=instances)
        dataframe = feature_extractor.preprocess_dataframe(df=dataframe)
        count_columns = [
            RelationalProbabilisticCircuit._count_columns(
                relation=relation, instances=instances, index=dataframe.index
            )
            for relation in relations
        ]
        return pd.concat([dataframe, *count_columns], axis=1).sort_index(axis=1)

    @staticmethod
    def _count_columns(
        *, relation: ExchangeableRelation, instances: list[Any], index: pd.Index
    ) -> pd.DataFrame:
        """
        Tabulate the counts of one relation in every instance.

        :param relation: The relation whose parts and successions are counted.
        :param instances: Training instances, one row each.
        :param index: The index of the rows.
        :return: One column per count of a part class and of a succession of them.
        """
        return pd.DataFrame(
            [
                RelationalProbabilisticCircuit._counts_by_name(
                    relation=relation, instance=instance
                )
                for instance in instances
            ],
            index=index,
            columns=relation.count_names + relation.transition_count_names,
        )

    @staticmethod
    def _counts_by_name(
        *, relation: ExchangeableRelation, instance: Any
    ) -> dict[str, int]:
        """
        Count the part classes of a relation and their successions in an instance.

        :param relation: The relation whose parts are counted.
        :param instance: An object holding the relation.
        :return: Every count keyed by its column name.
        """
        return {
            **relation.counts_in(instance=instance),
            **relation.transition_counts_in(instance=instance),
        }

    def _build_child_joint_dataframe(
        self,
        *,
        instances: list[Any],
        relation: ExchangeableRelation,
        part_class: type,
        aggregation_indices: list[int],
        aggregation_names: list[str],
        child_feature_extractor: FeatureExtractor,
        child_relations: list[ExchangeableRelation],
    ) -> pd.DataFrame:
        """
        One row per child object of ``part_class``: the parent's aggregation values,
        then the child's features and the counts of its own parts and of their
        successions. Attributes are named by their access path, the child's statistics
        by the ``_name_`` the template nested below uses.

        :param instances: Training instances from which rows are generated.
        :param relation: The relation holding the child objects.
        :param part_class: The concrete class of the child objects a row is made for.
        :param aggregation_indices: Positions of the declared aggregation features of
            the relation in the feature vector.
        :param aggregation_names: Column names for the aggregation portion of each row.
        :param child_feature_extractor: Feature extractor built from the child
            instances.
        :param child_relations: The exchangeable relations of the child instances, whose
            counts of part classes and of successions of them are columns of their own.
        :return: A dataframe with one row per child object across all instances.
        """
        children_with_aggregation_row = itertools.chain.from_iterable(
            self._children_with_aggregation_row(
                instance=instance,
                relation=relation,
                part_class=part_class,
                aggregation_indices=aggregation_indices,
            )
            for instance in instances
        )
        rows = [
            aggregation_row
            + self._child_row(
                child=child,
                child_feature_extractor=child_feature_extractor,
                child_relations=child_relations,
            )
            for aggregation_row, child in children_with_aggregation_row
        ]
        child_aggregation_features = child_feature_extractor.aggregation_features
        child_column_names = [
            (
                feature._name_
                if feature in child_aggregation_features
                else feature.get_clean_name_from_mapped_variable()
            )
            for feature in child_feature_extractor.features
        ] + list(
            itertools.chain.from_iterable(
                child_relation.count_names + child_relation.transition_count_names
                for child_relation in child_relations
            )
        )
        return pd.DataFrame(columns=aggregation_names + child_column_names, data=rows)

    def _children_with_aggregation_row(
        self,
        *,
        instance: Any,
        relation: ExchangeableRelation,
        part_class: type,
        aggregation_indices: list[int],
    ) -> Iterator[tuple[list[Any], Any]]:
        """
        Pair every child of an instance with the aggregation values of the instance.

        :param instance: The object holding the relation.
        :param relation: The relation holding the child objects.
        :param part_class: The concrete class of the child objects.
        :param aggregation_indices: Positions of the declared aggregation features of
            the relation in the feature vector.
        :return: For every child, the aggregation values and counts of the instance,
            then the child.
        """
        feature_vector = self.feature_extractor.apply_mapping(instance=instance)
        aggregation_row = [feature_vector[index] for index in aggregation_indices]
        aggregation_row += list(relation.counts_in(instance=instance).values())
        return (
            (aggregation_row, child)
            for child in relation.parts_of_class_in(
                instance=instance, part_class=part_class
            )
        )

    @staticmethod
    def _child_row(
        *,
        child: Any,
        child_feature_extractor: FeatureExtractor,
        child_relations: list[ExchangeableRelation],
    ) -> list[Any]:
        """
        Extract the values one child object contributes to its row.

        :param child: The child object.
        :param child_feature_extractor: Feature extractor built from the child
            instances.
        :param child_relations: The exchangeable relations of the child.
        :return: The features of the child, then the counts of its own parts and of
            their successions.
        """
        child_features = child_feature_extractor.apply_mapping(instance=child)
        child_counts = itertools.chain.from_iterable(
            RelationalProbabilisticCircuit._count_values(
                relation=child_relation, instance=child
            )
            for child_relation in child_relations
        )
        return child_features + list(child_counts)

    @staticmethod
    def _count_values(
        *, relation: ExchangeableRelation, instance: Any
    ) -> tuple[int, ...]:
        """
        Count the part classes of a relation and their successions in an instance.

        :param relation: The relation whose parts are counted.
        :param instance: An object holding the relation.
        :return: The counts of the part classes, then those of their successions.
        """
        return (
            *relation.counts_in(instance=instance).values(),
            *relation.transition_counts_in(instance=instance).values(),
        )

    def _part_training_table(
        self,
        *,
        relation: ExchangeableRelation,
        part_class: type,
        instances: list[Any],
    ) -> PartTrainingTable:
        """
        :param relation: The relation holding the parts.
        :param part_class: The concrete class of the parts the table is made of.
        :param instances: Training instances.
        :return: The parts of that class of every instance, one row each, paired with
            their instance's aggregation statistics of the relation, as the template of
            the class is fitted on them.
        """
        relation_name = relation.wrapped_field.name
        aggregation_functions = self.feature_extractor.exchangeable_features.get(
            relation_name, []
        )
        aggregation_indices = [
            next(
                index
                for index, feature in enumerate(self.feature_extractor.features)
                if feature is aggregation_function
            )
            for aggregation_function in aggregation_functions
        ]
        aggregation_names = [
            function._name_ for function in aggregation_functions
        ] + relation.count_names
        parts_of_instances = [
            relation.parts_of_class_in(instance=instance, part_class=part_class)
            for instance in instances
        ]
        part_instances = list(itertools.chain.from_iterable(parts_of_instances))
        rows = self._build_child_joint_dataframe(
            instances=instances,
            relation=relation,
            part_class=part_class,
            aggregation_indices=aggregation_indices,
            aggregation_names=aggregation_names,
            child_feature_extractor=FeatureExtractor.from_instances(
                instances=part_instances
            ),
            child_relations=ExchangeableRelation.relations_holding_parts(
                owner_class=part_class, instances=part_instances
            ),
        )
        return PartTrainingTable(
            part_instances=part_instances,
            rows=rows,
            aggregation_names=aggregation_names,
            example_positions=[
                position
                for position, parts in enumerate(parts_of_instances)
                for _ in parts
            ],
        )

    def training_tables(self, *, instances: list[Any]) -> RelationalTrainingTables:
        """
        :param instances: The instances the circuit was fitted on.
        :return: The tables the circuit is fitted on: one row per instance for the class
            circuit, and one row per part for each part's template.
        :raises CircuitNotFittedError: If the circuit has not been fitted.
        :raises SeveralPartClassesError: If the parts of a relation are of several
            concrete classes, which have no single table.
        """
        if self.feature_extractor is None:
            raise CircuitNotFittedError()
        return RelationalTrainingTables(
            example_rows=self._build_class_dataframe(
                feature_extractor=self.feature_extractor,
                instances=instances,
                dataframe_from_parent=None,
                relations=self.exchangeable_relations,
            ),
            part_tables={
                exchangeable_part: self._part_training_table(
                    relation=template.relation,
                    part_class=template.template_distribution.class_,
                    instances=instances,
                )
                for exchangeable_part, template in self.exchangeable_distribution_templates.items()
            },
        )

    def _fit_exchangeable_part(
        self,
        *,
        relation: ExchangeableRelation,
        instances: list[Any],
    ) -> ExchangeableDistributionTemplate:
        """
        Fit an :class:`ExchangeableDistributionTemplate` for one exchangeable part: one
        :class:`RelationalProbabilisticCircuit` per concrete class of its parts, on
        their attributes and the parent's aggregation statistics, which are the latent
        variables all of them share. An ordered relation gets an
        :class:`OrderedDistributionTemplate`, which also learns the order of the
        classes.

        :param relation: The relation whose parts are used to fit the template.
        :param instances: Training instances whose children are used to fit the
            template.
        :return: A fitted ``ExchangeableDistributionTemplate`` for the given part.
        """
        relation_name = relation.wrapped_field.name
        part_tables = [
            self._part_training_table(
                relation=relation, part_class=part_class, instances=instances
            )
            for part_class in relation.part_classes
        ]
        aggregation_names = part_tables[0].aggregation_names
        latent_variables = [
            inferred.variable
            for inferred in infer_variables_from_dataframe(
                pd.concat(
                    [table.rows[aggregation_names] for table in part_tables],
                    ignore_index=True,
                )
            )
        ]
        part_class_templates = [
            self._fit_part_class_template(
                relation_name=relation_name, part_table=part_table
            )
            for part_table in part_tables
        ]
        if not relation.is_ordered:
            return UnorderedDistributionTemplate(
                relation=relation,
                part_class_templates=part_class_templates,
                latent_variables=latent_variables,
            )
        return OrderedDistributionTemplate(
            relation=relation,
            part_class_templates=part_class_templates,
            latent_variables=latent_variables,
            part_class_chain=PartClassChain.from_sequences(
                sequences=[
                    relation.part_classes_in(instance=instance)
                    for instance in instances
                ],
                part_classes=relation.part_classes,
            ),
        )

    def _fit_part_class_template(
        self, *, relation_name: str, part_table: PartTrainingTable
    ) -> RelationalProbabilisticCircuit:
        """
        Fit the template of the parts of one concrete class of a relation.

        :param relation_name: The name of the field holding the relation.
        :param part_table: The parts of that class and their training rows.
        :return: The fitted template of those parts.
        :raises MixedCircuitTypesError: If the circuit of the parts is of another
            type than the class circuit.
        """
        part_class_template = RelationalProbabilisticCircuit(
            learning_method=copy.deepcopy(
                self.part_learning_methods.method_of_path(relation_name)
            ),
            part_learning_methods=self.part_learning_methods.of_part(relation_name),
        )
        part_class_template.fit(
            instances=part_table.part_instances,
            dataframe_from_parent=part_table.rows,
        )
        part_circuit_type = type(part_class_template.class_probabilistic_circuit)
        if part_circuit_type is not type(self.class_probabilistic_circuit):
            raise MixedCircuitTypesError(
                self.class_,
                relation_name,
                type(self.class_probabilistic_circuit),
                part_circuit_type,
            )
        return part_class_template

    @staticmethod
    def _class_of(instances: list[Any], class_: type | None) -> type:
        """
        :param instances: Training instances.
        :param class_: The class the circuit models, or ``None`` for the lowest common
            superclass of the instances in their method resolution orders.
        :return: The class the circuit models.
        """
        if class_ is None:
            class_ = common_base_class([type(instance) for instance in instances])
            if class_ is None:
                raise NoCommonSuperclassError(
                    sorted({type(instance) for instance in instances}, key=str)
                )
        for instance in instances:
            if not isinstance(instance, class_):
                raise InstanceNotOfClassError(class_, type(instance))
        return class_

    def fit(
        self,
        *,
        instances: list[Any],
        class_: type | None = None,
        dataframe_from_parent: pd.DataFrame | None = None,
    ):
        """
        Fit the relational probabilistic circuit from a list of domain objects.

        Builds a ``FeatureExtractor``, fits the class-level circuit on the class-level
        features with :attr:`learning_method`, and then recursively fits one
        ``ExchangeableDistributionTemplate`` per exchangeable part discovered in the
        schema.

        :param instances: Training instances.
        :param class_: The class the circuit models, or ``None`` for the lowest common
            superclass of the instances.
        :param dataframe_from_parent: Pre-built dataframe supplied by a parent
            ``_fit_exchangeable_part`` call. When provided, feature extraction and
            preprocessing are skipped.
        :return:``self``, to allow chaining.
        :raises NoCommonSuperclassError: If ``class_`` is not given and the instances
            share no superclass but ``object``.
        :raises InstanceNotOfClassError: If an instance is not of ``class_``.
        """
        self.class_ = self._class_of(instances, class_)
        self.feature_extractor = FeatureExtractor.from_instances(instances=instances)
        relations = ExchangeableRelation.relations_holding_parts(
            owner_class=self.class_, instances=instances
        )
        class_dataframe = self._build_class_dataframe(
            feature_extractor=self.feature_extractor,
            instances=instances,
            dataframe_from_parent=dataframe_from_parent,
            relations=relations,
        )
        variables = infer_variables_from_dataframe(class_dataframe)
        self.class_probabilistic_circuit = self.learning_method.fit(
            class_dataframe, variables
        )
        self.schema_information = get_dao_schema(
            get_data_access_object_class(type(instances[0]))
        )
        unknown_parts = {
            path.split(".")[0] for path in self.part_learning_methods.methods_by_path
        } - {relation.wrapped_field.name for relation in relations}
        if unknown_parts:
            raise UnknownExchangeablePartsError(self.class_, sorted(unknown_parts))
        for relation in relations:
            self.exchangeable_distribution_templates[relation.wrapped_field.name] = (
                self._fit_exchangeable_part(relation=relation, instances=instances)
            )
        return self

    def query_shape(self, *, query: Match) -> Hashable:
        """
        :param query: A query this circuit is grounded for.
        :return: What the structure of the grounding depends on: the aggregation
            statistics and query parts of every exchangeable relation. Queries of the
            same shape are grounded into circuits that differ only in the names of their
            variables and, for sampled statistics, in the samples.
        """
        instance = query.construct_instance()
        return tuple(
            (
                exchangeable_part_name,
                frozenset(
                    template.aggregation_statistic_values(instance=instance).items()
                ),
                tuple(
                    template.query_shape_of_part(part=part)
                    for part in query._kwargs_[exchangeable_part_name]
                ),
            )
            for exchangeable_part_name, template in self.exchangeable_distribution_templates.items()
        )

    def ground(
        self,
        query: Match,
        grounding_mode: GroundingMode = GroundingMode.SAMPLED,
    ) -> GroundableCircuit:
        """
        Ground the relational circuit for a specific query, in the circuit type it was
        fitted in.

        :param query: An underspecified, resolved query instance whose structure
            determines which parts are grounded and how many child objects each
            exchangeable relation contains.
        :param grounding_mode: How to treat aggregation latents the query leaves
            undetermined. See :class:`GroundingMode`.
        :return: A circuit over all variables implied by the query.
        :raises CircuitNotFittedError: If ``ground`` is called before ``fit``.
        """
        return self.grounding(grounding_mode).ground(query)

    def grounding(
        self, grounding_mode: GroundingMode = GroundingMode.SAMPLED
    ) -> RelationalGrounding:
        """
        :param grounding_mode: How to treat aggregation latents a query leaves
            undetermined.
        :return: What grounds this circuit in the circuit type it was fitted in.
        """
        return RelationalGrounding(self, grounding_mode)
