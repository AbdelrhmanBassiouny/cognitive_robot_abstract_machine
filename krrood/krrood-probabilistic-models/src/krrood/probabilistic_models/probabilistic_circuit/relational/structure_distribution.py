"""
The distribution over the structures a query of a relational circuit allows: which parts
of which concrete classes each relation holds, and in which order.
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterable, Sequence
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
    LeafUnit,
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
        Give the structure the query most probably has.

        :return: The query of the structure of the highest probability.
        """
        return self.structures[int(np.argmax(self.probabilities))]

    def sample_structures(self, *, number_of_samples: int) -> list[DrawnStructure]:
        """
        Draw structures and count how often each was drawn.

        :param number_of_samples: How many structures to draw.
        :return: Every structure drawn at least once, with how often.
        """
        drawn = Counter(self.drawn_positions(number_of_samples=number_of_samples))
        return [
            DrawnStructure(
                query=self.structure_queries[positions], number_of_draws=number
            )
            for positions, number in drawn.items()
        ]

    def drawn_positions(
        self, *, number_of_samples: int
    ) -> list[tuple[type | EmptyPosition, ...]]:
        """
        Draw from the circuit and read each sample back as a structure.

        :param number_of_samples: How many samples to draw from :attr:`circuit`, which
            gives the hash of the value of every position.
        :return: What every position holds, for every sample.
        """
        positions_of_sample = {
            self.sample_of_positions(positions=positions): positions
            for positions in self.structure_queries
        }
        samples = self.circuit.sample(number_of_samples)
        return [
            positions_of_sample[self.values_of_sample(sample=sample)]
            for sample in samples
        ]

    @staticmethod
    def sample_of_positions(
        *, positions: tuple[type | EmptyPosition, ...]
    ) -> tuple[float, ...]:
        """
        Give the sample the circuit draws for a structure.

        :param positions: What every position holds.
        :return: The hash of what every position holds, as the circuit gives it.
        """
        return StructureDistribution.values_of_sample(sample=map(hash, positions))

    @staticmethod
    def values_of_sample(*, sample: Iterable[float]) -> tuple[float, ...]:
        """
        Give the values of a sample in the form structures are looked up by.

        :param sample: The value of every position, as the circuit gives it.
        :return: The values as plain numbers.
        """
        return tuple(float(value) for value in sample)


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
        Read the parts a query states for a relation.

        :param value: What a query assigns a relation: its parts, or ``...``.
        :param is_ordered: Whether the order of the parts of the relation carries
            meaning.
        :return: The parts the value states.
        """
        parts = cls.listed_parts(value=value)
        if is_ordered:
            return StatedSequence(parts=parts)
        return StatedCollection(parts=parts)

    @staticmethod
    def listed_parts(*, value: Any) -> list[Any]:
        """
        List the parts a query assigns a relation.

        :param value: What a query assigns a relation: its parts, or ``...``.
        :return: The assigned parts in order; ``[...]`` for a bare ``...``.
        """
        if value is ...:
            return [...]
        return list(value)

    @property
    def is_open(self) -> bool:
        """
        Whether the relation may have parts besides the stated ones.
        """
        return any(part is ... for part in self.parts)

    @abstractmethod
    def parts_of(self, *, part_classes: Sequence[type]) -> list[Any] | None:
        """
        Give the parts of a structure of the relation.

        :param part_classes: The classes of the parts of a structure of the relation,
            in order.
        :return: The parts of that structure: every stated part, and a pattern of its
            class with all of its fields left to be drawn for every other part;
            ``None`` if the stated parts do not allow the structure.
        """

    @staticmethod
    def class_of(*, part: Any) -> type:
        """
        Give the class of a part.

        :param part: A part, or a pattern of one.
        :return: The class of the part.
        """
        return part._type_ if isinstance(part, Match) else type(part)

    @staticmethod
    def drawn_part(*, part_class: type) -> Match:
        """
        Give the pattern of a part that is left to be drawn.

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
        Align stated parts with the classes of the parts of a structure.

        :param parts: Stated parts, among them ``...``.
        :param part_classes: The classes of the parts the stated parts are aligned with.
        :return: The parts, as :meth:`parts_of` gives them.
        """
        if not parts:
            return self.parts_without_stated_ones(part_classes=part_classes)
        first, *rest = parts
        if first is not ...:
            return self.parts_after_stated_part(
                first=first, rest=rest, part_classes=part_classes
            )
        return self.parts_after_drawn_parts(rest=rest, part_classes=part_classes)

    @staticmethod
    def parts_without_stated_ones(*, part_classes: list[type]) -> list[Any] | None:
        """
        Align no stated parts with the classes of the parts of a structure.

        :param part_classes: The classes of the parts nothing is stated for.
        :return: No parts if there are no classes; ``None`` otherwise.
        """
        if part_classes:
            return None
        return []

    def parts_after_stated_part(
        self, *, first: Any, rest: list[Any], part_classes: list[type]
    ) -> list[Any] | None:
        """
        Align stated parts that begin with a part with the classes of a structure.

        :param first: The first stated part, which is not ``...``.
        :param rest: The stated parts after it, among them ``...``.
        :param part_classes: The classes of the parts the stated parts are aligned with.
        :return: The parts, as :meth:`parts_of` gives them.
        """
        if not part_classes:
            return None
        if self.class_of(part=first) is not part_classes[0]:
            return None
        tail = self.aligned_parts(parts=rest, part_classes=part_classes[1:])
        if tail is None:
            return None
        return [first, *tail]

    def parts_after_drawn_parts(
        self, *, rest: list[Any], part_classes: list[type]
    ) -> list[Any] | None:
        """
        Align stated parts that follow a ``...`` with the classes of a structure.

        :param rest: The stated parts after the ``...``, among them ``...``.
        :param part_classes: The classes of the parts the ``...`` and the stated parts
            are aligned with.
        :return: The parts, as :meth:`parts_of` gives them, with the ``...`` taking as
            few parts as it can.
        """
        alignments = (
            self.parts_after_number_drawn(
                rest=rest, part_classes=part_classes, number_drawn=number_drawn
            )
            for number_drawn in range(len(part_classes) + 1)
        )
        return next(
            (alignment for alignment in alignments if alignment is not None), None
        )

    def parts_after_number_drawn(
        self, *, rest: list[Any], part_classes: list[type], number_drawn: int
    ) -> list[Any] | None:
        """
        Align stated parts that follow a fixed number of drawn parts.

        :param rest: The stated parts after the drawn ones, among them ``...``.
        :param part_classes: The classes of the drawn parts, then of the parts the
            stated parts are aligned with.
        :param number_drawn: How many of the first parts are drawn.
        :return: The parts, as :meth:`parts_of` gives them.
        """
        tail = self.aligned_parts(parts=rest, part_classes=part_classes[number_drawn:])
        if tail is None:
            return None
        return [
            *(
                self.drawn_part(part_class=part_class)
                for part_class in part_classes[:number_drawn]
            ),
            *tail,
        ]


@dataclass(kw_only=True)
class StatedCollection(StatedParts):
    """
    The parts a query states for an unordered relation, where a ``...`` allows further
    parts besides them.
    """

    def parts_of(self, *, part_classes: Sequence[type]) -> list[Any] | None:
        stated = [part for part in self.parts if part is not ...]
        remaining = self.classes_left_to_draw(stated=stated, part_classes=part_classes)
        if remaining is None:
            return None
        if self.forbids_further_parts(further_part_classes=remaining):
            return None
        return [
            *stated,
            *(self.drawn_part(part_class=part_class) for part_class in remaining),
        ]

    def classes_left_to_draw(
        self, *, stated: list[Any], part_classes: Sequence[type]
    ) -> list[type] | None:
        """
        Give the classes of the parts of a structure that no stated part takes.

        :param stated: The stated parts, without ``...``.
        :param part_classes: The classes of the parts of a structure of the relation.
        :return: The classes without one for every stated part, in order; ``None`` if
            a stated part finds no class of its own.
        """
        stated_classes = [self.class_of(part=part) for part in stated]
        if Counter(stated_classes) - Counter(part_classes):
            return None
        return self.classes_without_taken_ones(
            part_classes=part_classes, taken_classes=stated_classes
        )

    @staticmethod
    def classes_without_taken_ones(
        *, part_classes: Sequence[type], taken_classes: list[type]
    ) -> list[type]:
        """
        Give the classes of parts that are left once some of them are taken.

        :param part_classes: The classes of the parts of a structure of the relation.
        :param taken_classes: Classes among them, each as often as it is taken.
        :return: The classes without the first one of every taken class, in order.
        """
        remaining = list(part_classes)
        for taken_class in taken_classes:
            remaining.remove(taken_class)
        return remaining

    def forbids_further_parts(self, *, further_part_classes: list[type]) -> bool:
        """
        Tell whether the stated parts rule out the further parts of a structure.

        :param further_part_classes: The classes of the parts no stated part takes.
        :return: Whether there are such parts although the relation is not open.
        """
        return bool(further_part_classes) and not self.is_open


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

    @property
    def is_possible(self) -> bool:
        """
        Whether the structure has a probability.
        """
        return self.log_weight > -np.inf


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
        Whether a query allows more than the one structure it states.

        :param query: A query of the class of the circuit, or alternatives of them.
        :return: Whether the query allows more than the one structure it states; a
            query of another class states no structure of the circuit.
        """
        if isinstance(query, OR):
            return True
        if query._type_ is not self.relational_circuit.class_:
            return False
        return any(
            self.leaves_relation_open(query=query, name=name) for name in self.templates
        )

    def leaves_relation_open(self, *, query: Match, name: str) -> bool:
        """
        Whether a query allows a relation parts besides the ones it states.

        :param query: A query of the class of the circuit.
        :param name: The name of a relation of the circuit.
        :return: Whether the query states the relation and leaves it open.
        """
        if name not in query._kwargs_:
            return False
        return self.stated_parts(name=name, value=query._kwargs_[name]).is_open

    def stated_parts(self, *, name: str, value: Any) -> StatedParts:
        """
        Read the parts a query states for a relation.

        :param name: The name of a relation of the circuit.
        :param value: What the query assigns the relation.
        :return: The parts the value states.
        """
        return StatedParts.from_value(
            value=value, is_ordered=self.templates[name].relation.is_ordered
        )

    def ground(self, *, query: Match | OR) -> StructureDistribution:
        """
        Give the distribution over the structures a query allows.

        :param query: A query of the class of the circuit, or alternatives of them.
        :return: The distribution over the structures the query allows, the impossible
            ones left out.
        :raises NoPossibleStructureError: If every structure is impossible.
        :raises SameStructureTwiceError: If two alternatives have the same structure.
        """
        possible = self.possible_structures(query=query)
        number_of_positions = self.number_of_positions(structures=possible)
        structure_queries = self.queries_by_positions(
            structures=possible, number_of_positions=number_of_positions
        )
        positions = self.position_variables(number_of_positions=number_of_positions)
        log_weights = self.normalized_log_weights(structures=possible)
        circuit = self.circuit_of_structures(
            positions=positions, keys=list(structure_queries), log_weights=log_weights
        )
        return StructureDistribution(
            circuit=circuit, structure_queries=structure_queries
        )

    def possible_structures(self, *, query: Match | OR) -> list[WeighedStructure]:
        """
        Weigh the structures a query allows and keep the possible ones.

        :param query: A query of the class of the circuit, or alternatives of them.
        :return: Every structure the query allows that has a probability.
        :raises NoPossibleStructureError: If every structure is impossible.
        """
        structures = self.weighed_structures(query=query)
        possible = [structure for structure in structures if structure.is_possible]
        if not possible:
            raise NoPossibleStructureError(query=query)
        return possible

    def number_of_positions(
        self, *, structures: list[WeighedStructure]
    ) -> dict[str, int]:
        """
        Count the positions every relation needs to hold any of the structures.

        :param structures: Structures of the relations of the circuit.
        :return: The number of positions of every relation, keyed by its name.
        """
        return {
            name: self.positions_needed(name=name, structures=structures)
            for name in self.templates
        }

    @staticmethod
    def positions_needed(*, name: str, structures: list[WeighedStructure]) -> int:
        """
        Count the positions one relation needs to hold any of the structures.

        :param name: The name of a relation of the circuit.
        :param structures: Structures of the relations of the circuit.
        :return: One more than the most parts a structure gives the relation, so a
            position past the last part is left.
        """
        return max(len(structure.part_classes[name]) for structure in structures) + 1

    def position_variables(
        self, *, number_of_positions: dict[str, int]
    ) -> list[Variable]:
        """
        Give the variable of every position of every relation.

        :param number_of_positions: The number of positions of every relation, keyed
            by its name.
        :return: The variables, relation after relation.
        """
        variables_of_relations = (
            template.relation.position_variables(
                number_of_positions=number_of_positions[name]
            )
            for name, template in self.templates.items()
        )
        return list(itertools.chain.from_iterable(variables_of_relations))

    def queries_by_positions(
        self,
        *,
        structures: list[WeighedStructure],
        number_of_positions: dict[str, int],
    ) -> dict[tuple[type | EmptyPosition, ...], Match]:
        """
        Key the query of every structure by what its positions hold.

        :param structures: Structures of the relations of the circuit.
        :param number_of_positions: The number of positions of every relation, keyed
            by its name.
        :return: The query of every structure, keyed by the value of every position.
        :raises SameStructureTwiceError: If two structures fill the positions alike.
        """
        structure_queries: dict[tuple[type | EmptyPosition, ...], Match] = {}
        for structure in structures:
            self.add_structure_query(
                structure_queries=structure_queries,
                structure=structure,
                number_of_positions=number_of_positions,
            )
        return structure_queries

    def add_structure_query(
        self,
        *,
        structure_queries: dict[tuple[type | EmptyPosition, ...], Match],
        structure: WeighedStructure,
        number_of_positions: dict[str, int],
    ) -> None:
        """
        Add the query of a structure under what its positions hold.

        :param structure_queries: The queries added so far, which gain one.
        :param structure: The structure whose query is added.
        :param number_of_positions: The number of positions of every relation, keyed
            by its name.
        :raises SameStructureTwiceError: If a structure added before fills the
            positions alike.
        """
        positions = self.positions_of_structure(
            structure=structure, number_of_positions=number_of_positions
        )
        if positions in structure_queries:
            raise SameStructureTwiceError(
                first=structure_queries[positions], second=structure.query
            )
        structure_queries[positions] = structure.query

    def positions_of_structure(
        self, *, structure: WeighedStructure, number_of_positions: dict[str, int]
    ) -> tuple[type | EmptyPosition, ...]:
        """
        Give what every position of every relation holds in a structure.

        :param structure: A structure of the relations of the circuit.
        :param number_of_positions: The number of positions of every relation, keyed
            by its name.
        :return: The class at every position, relation after relation.
        """
        positions_of_relations = (
            template.relation.positions_of_part_classes(
                part_classes=structure.part_classes[name],
                number_of_positions=number_of_positions[name],
            )
            for name, template in self.templates.items()
        )
        return tuple(itertools.chain.from_iterable(positions_of_relations))

    @staticmethod
    def normalized_log_weights(
        *, structures: list[WeighedStructure]
    ) -> npt.NDArray[np.float64]:
        """
        Turn the weights of the structures into probabilities.

        :param structures: Structures with their unnormalized log probabilities.
        :return: The log of the probability of every structure, in their order.
        """
        log_weights = np.array([structure.log_weight for structure in structures])
        return log_weights - logsumexp(log_weights)

    @staticmethod
    def circuit_of_structures(
        *,
        positions: list[Variable],
        keys: list[tuple[type | EmptyPosition, ...]],
        log_weights: npt.NDArray[np.float64],
    ) -> ProbabilisticCircuit:
        """
        Build the mixture that gives every structure its probability.

        :param positions: The variables of the positions of every relation.
        :param keys: The value of every variable for every structure.
        :param log_weights: The log of the probability of every structure.
        :return: The mixture that gives every structure its probability.
        """
        circuit = ProbabilisticCircuit()
        mixture = SumUnit(probabilistic_circuit=circuit)
        for key, log_weight in zip(keys, log_weights):
            mixture.add_subcircuit(
                StructureGrounding.structure_unit(
                    circuit=circuit, positions=positions, key=key
                ),
                log_weight,
            )
        return circuit

    @staticmethod
    def structure_unit(
        *,
        circuit: ProbabilisticCircuit,
        positions: list[Variable],
        key: tuple[type | EmptyPosition, ...],
    ) -> ProductUnit:
        """
        Build the unit that is certain of one structure.

        :param circuit: The circuit the unit is added to.
        :param positions: The variables of the positions of every relation.
        :param key: The value of every variable for the structure.
        :return: The product of one certain leaf per position.
        """
        structure = ProductUnit(probabilistic_circuit=circuit)
        for variable, value in zip(positions, key):
            structure.add_subcircuit(
                StructureGrounding.position_leaf(
                    circuit=circuit, variable=variable, value=value
                )
            )
        return structure

    @staticmethod
    def position_leaf(
        *, circuit: ProbabilisticCircuit, variable: Variable, value: Any
    ) -> LeafUnit:
        """
        Build the leaf that is certain of what one position holds.

        :param circuit: The circuit the leaf is added to.
        :param variable: The variable of the position.
        :param value: What the position holds.
        :return: The leaf that gives the hash of the value probability one.
        """
        certain = SymbolicDistribution(
            variable=variable, probabilities={hash(value): 1.0}
        )
        return leaf(certain, probabilistic_circuit=circuit)

    def weighed_structures(self, *, query: Match | OR) -> list[WeighedStructure]:
        """
        List every structure a query allows and weigh each.

        :param query: A query of the class of the circuit, or alternatives of them.
        :return: Every structure the query allows, with its unnormalized log
            probability.
        """
        structures = self.allowed_structures(query=query)
        order_log_probabilities = self.order_log_probabilities(structures=structures)
        for structure, order_log_probability in zip(
            structures, order_log_probabilities
        ):
            structure.log_weight = self.structure_log_weight(
                structure=structure, order_log_probability=order_log_probability
            )
        return structures

    def allowed_structures(self, *, query: Match | OR) -> list[WeighedStructure]:
        """
        List every structure a query allows, not yet weighed.

        :param query: A query of the class of the circuit, or alternatives of them.
        :return: The structures of every alternative, alternative after alternative.
        """
        structures_of_alternatives = (
            self.structures_of_alternative(alternative=alternative)
            for alternative in self.alternatives(query=query)
        )
        return list(itertools.chain.from_iterable(structures_of_alternatives))

    def order_log_probabilities(
        self, *, structures: list[WeighedStructure]
    ) -> npt.NDArray[np.float64]:
        """
        Give the probability of the order of the parts of every structure.

        :param structures: Structures of the relations of the circuit.
        :return: The log of the probability of the order of the parts of every
            relation, summed over the relations, for every structure in their order.
        """
        return sum(
            self.relation_order_log_probabilities(name=name, structures=structures)
            for name in self.templates
        )

    def relation_order_log_probabilities(
        self, *, name: str, structures: list[WeighedStructure]
    ) -> npt.NDArray[np.float64]:
        """
        Give the probability of the order of the parts of one relation.

        :param name: The name of a relation of the circuit.
        :param structures: Structures of the relations of the circuit.
        :return: The log of the probability of the order of the parts of the
            relation, for every structure in their order.
        """
        sequences = [structure.part_classes[name] for structure in structures]
        return self.templates[name].order_log_probabilities(sequences=sequences)

    @staticmethod
    def alternatives(*, query: Match | OR) -> list[Match]:
        """
        Give the pattern of every alternative of a query.

        :param query: A query, or alternatives of them.
        :return: The patterns of the alternatives.
        :raises AlternativeIsNotAPatternError: If an alternative is not a pattern.
        """
        if isinstance(query, Match):
            return [query]
        return [
            StructureGrounding.pattern_of_alternative(alternative=alternative)
            for alternative in flatten_operands(query, OR)
        ]

    @staticmethod
    def pattern_of_alternative(*, alternative: Any) -> Match:
        """
        Give the pattern of one alternative of a query.

        :param alternative: An alternative of a query.
        :return: Its pattern.
        :raises AlternativeIsNotAPatternError: If the alternative is not a pattern.
        """
        if not StructureGrounding.is_pattern(alternative=alternative):
            raise AlternativeIsNotAPatternError(alternative=alternative)
        return alternative._match_

    @staticmethod
    def is_pattern(*, alternative: Any) -> bool:
        """
        Whether an alternative of a query is a pattern.

        :param alternative: An alternative of a query.
        """
        return (
            isinstance(alternative, MatchedEntity) and alternative._match_ is not None
        )

    def structures_of_alternative(
        self, *, alternative: Match
    ) -> list[WeighedStructure]:
        """
        List the structures one alternative allows.

        :param alternative: A query of the class of the circuit.
        :return: The query of every structure it allows that satisfies its conditions;
            the alternative itself, if it gives every relation its parts.
        """
        if not self.leaves_structure_open(query=alternative):
            return [self.stated_structure(alternative=alternative)]
        condition = self.part_class_condition(alternative=alternative)
        candidates = self.candidate_parts(alternative=alternative, condition=condition)
        return [
            self.structure_of_parts(alternative=alternative, parts=parts)
            for parts in candidates
            if condition.admits(part_classes=self.classes_of_parts(parts=parts))
        ]

    def stated_structure(self, *, alternative: Match) -> WeighedStructure:
        """
        Give the one structure of an alternative that states every relation.

        :param alternative: A query that gives every relation its parts.
        :return: The alternative as a structure.
        """
        parts = {name: alternative._kwargs_[name] for name in self.templates}
        return WeighedStructure(
            query=alternative, part_classes=self.classes_of_parts(parts=parts)
        )

    def candidate_parts(
        self, *, alternative: Match, condition: PartClassConditionTranslator
    ) -> list[dict[str, list[Any]]]:
        """
        Combine the alternative parts of every relation.

        :param alternative: A query of the class of the circuit.
        :param condition: The query's conditions on the classes of its parts.
        :return: Every combination of one alternative per relation, as the parts of
            every relation keyed by its name.
        """
        parts_of_relations = [
            self.named_alternative_parts(
                name=name, alternative=alternative, condition=condition
            )
            for name in self.templates
        ]
        return [
            dict(named_parts) for named_parts in itertools.product(*parts_of_relations)
        ]

    def named_alternative_parts(
        self, *, name: str, alternative: Match, condition: PartClassConditionTranslator
    ) -> list[tuple[str, list[Any]]]:
        """
        Pair the alternative parts of one relation with its name.

        :param name: The name of a relation of the circuit.
        :param alternative: A query of the class of the circuit.
        :param condition: The query's conditions on the classes of its parts.
        :return: The name with each of the alternative parts of the relation.
        """
        alternative_parts = self.alternative_parts(
            name=name, value=alternative._kwargs_[name], condition=condition
        )
        return [(name, parts) for parts in alternative_parts]

    def structure_of_parts(
        self, *, alternative: Match, parts: dict[str, list[Any]]
    ) -> WeighedStructure:
        """
        Give the structure an alternative has with the given parts.

        :param alternative: A query of the class of the circuit.
        :param parts: The parts of every relation, keyed by its name.
        :return: The structure, whose query is the alternative with the parts stated.
        """
        query = alternative._pattern_copy_(
            replaced_values=parts,
            satisfied_conditions=tuple(alternative._where_conditions_),
        )
        return WeighedStructure(
            query=query, part_classes=self.classes_of_parts(parts=parts)
        )

    @staticmethod
    def classes_of_parts(*, parts: dict[str, Sequence[Any]]) -> dict[str, list[type]]:
        """
        Give the class of every part of every relation.

        :param parts: The parts of every relation, in order, keyed by its name.
        :return: The class of every part of every relation, in the same order.
        """
        return {
            name: StructureGrounding.classes_of_relation_parts(parts=relation_parts)
            for name, relation_parts in parts.items()
        }

    @staticmethod
    def classes_of_relation_parts(*, parts: Sequence[Any]) -> list[type]:
        """
        Give the class of every part of one relation.

        :param parts: The parts of a relation, in order.
        :return: The class of every part, in the same order.
        """
        return [StatedParts.class_of(part=part) for part in parts]

    def part_class_condition(
        self, *, alternative: Match
    ) -> PartClassConditionTranslator:
        """
        Read the conditions of an alternative on the classes of its parts.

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
        List the alternative parts a query allows one relation.

        :param name: The name of a relation of the circuit.
        :param value: What the query assigns the relation.
        :param condition: The query's conditions on the classes of its parts.
        :return: The alternative parts of the relation the value and the conditions
            allow, as :meth:`StatedParts.parts_of` gives them.
        """
        stated = self.stated_parts(name=name, value=value)
        if not stated.is_open:
            return [list(value)]
        admitted_part_classes = self.templates[name].part_classes_left_open(
            class_circuit=self.relational_circuit.class_probabilistic_circuit,
            limits=self.open_structure_limits,
            admitted=lambda part_classes: self.admits_part_classes(
                name=name, stated=stated, condition=condition, part_classes=part_classes
            ),
        )
        return [
            stated.parts_of(part_classes=part_classes)
            for part_classes in admitted_part_classes
        ]

    @staticmethod
    def admits_part_classes(
        *,
        name: str,
        stated: StatedParts,
        condition: PartClassConditionTranslator,
        part_classes: tuple[type, ...],
    ) -> bool:
        """
        Whether a query allows a relation parts of the given classes.

        :param name: The name of a relation of the circuit.
        :param stated: The parts the query states for the relation.
        :param condition: The query's conditions on the classes of its parts.
        :param part_classes: The classes of the parts of a structure of the relation.
        """
        return stated.parts_of(
            part_classes=part_classes
        ) is not None and condition.admits(part_classes={name: part_classes})

    def structure_log_weight(
        self, *, structure: WeighedStructure, order_log_probability: float
    ) -> float:
        """
        Weigh one structure.

        :param structure: A structure of the relations of the circuit.
        :param order_log_probability: The log of the probability of the order of the
            parts of every relation, as :meth:`ExchangeableDistributionTemplate.order_log_probabilities`
            gives it.
        :return: The log of the unnormalized probability of the structure: the
            probability the class circuit gives its counts, with the counts every
            relation's order explains replaced by the probability of that order.
        """
        all_counts = self.all_counts(structure=structure)
        counts_explained_by_order = self.counts_explained_by_order(structure=structure)
        counts_log_probability = self.counts_log_probability(counts=all_counts)
        if counts_log_probability == -np.inf:
            return -np.inf
        if order_log_probability == -np.inf:
            return -np.inf
        if counts_explained_by_order == all_counts:
            return order_log_probability
        return (
            counts_log_probability
            - self.counts_log_probability(counts=counts_explained_by_order)
            + order_log_probability
        )

    def all_counts(self, *, structure: WeighedStructure) -> dict[str, int]:
        """
        Count the parts and the successions of part classes of a structure.

        :param structure: A structure of the relations of the circuit.
        :return: Every count of every relation, keyed by the name of the count.
        """
        counts: dict[str, int] = {}
        for name, template in self.templates.items():
            counts.update(
                self.relation_counts(
                    template=template, part_classes=structure.part_classes[name]
                )
            )
        return counts

    @staticmethod
    def relation_counts(
        *, template: ExchangeableDistributionTemplate, part_classes: list[type]
    ) -> dict[str, int]:
        """
        Count the parts and the successions of part classes of one relation.

        :param template: The fitted template of the relation.
        :param part_classes: The classes of the parts of the relation, in order.
        :return: Every count of the relation, keyed by the name of the count.
        """
        return {
            **template.relation.counts_of_part_classes(part_classes=part_classes),
            **template.relation.transition_counts_of_part_classes(
                part_classes=part_classes
            ),
        }

    def counts_explained_by_order(
        self, *, structure: WeighedStructure
    ) -> dict[str, int]:
        """
        Give the counts of a structure that the order of its parts explains.

        :param structure: A structure of the relations of the circuit.
        :return: The counts every relation's order explains, keyed by their name.
        """
        counts: dict[str, int] = {}
        for name, template in self.templates.items():
            counts.update(
                template.counts_explained_by_order(
                    part_classes=structure.part_classes[name]
                )
            )
        return counts

    def counts_log_probability(self, *, counts: dict[str, int]) -> float:
        """
        Give the probability of exactly these counts.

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
