"""
Markov chains over the parts of ordered relations: a relational, EQL-grounded template
for hidden Markov models expressed as probabilistic circuits, and a chain over the
concrete classes of the parts.
"""

from __future__ import annotations

import heapq
import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from typing_extensions import TYPE_CHECKING

from krrood.probabilistic_models.distributions.distributions import SymbolicDistribution
from krrood.probabilistic_models.distributions.multinomial import (
    MultinomialDistribution,
)
from krrood.probabilistic_models.exceptions import ShapeMismatchError
from krrood.probabilistic_models.probabilistic_circuit.relational.template import (
    RelationalDistributionTemplate,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    ProductUnit,
    SumUnit,
    Unit,
)

if TYPE_CHECKING:
    from krrood.entity_query_language.query.match import Match
    from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
        RelationalProbabilisticCircuit,
    )


@dataclass(kw_only=True)
class MarkovChainDistributionTemplate(RelationalDistributionTemplate):
    """
    A fitted distribution template for one sequential relation: one grounded circuit per
    position, chained into a hidden Markov model. The children of the root
    :class:`~krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit.SumUnit` of each copy are the hidden states at that
    position, and ``root.subcircuits[s]`` is ``P(observation | state = s)``.
    """

    template_distribution: RelationalProbabilisticCircuit
    """
    The fitted :class:`RelationalProbabilisticCircuit` shared by every grounded part.
    """

    starting_distribution: SymbolicDistribution
    """
    Distribution over the chain's hidden state for the first grounded part. Its
    ``variable``'s domain enumerates the hidden states as ``0, 1, ..., K - 1``
    (``K`` = number of hidden states), the same indices ``root.subcircuits`` uses.
    """

    transition_model: MultinomialDistribution
    """
    Joint table over ``(state, next_state)`` pairs, row-stochastic given ``state``;
    applied between every consecutive pair of grounded parts.

    Both of its variables' domains must match :attr:`starting_distribution`'s.
    """

    def __post_init__(self):
        state_domain = self.starting_distribution.variable.domain
        transition_domains = tuple(
            variable.domain for variable in self.transition_model.variables
        )
        expected_domains = (state_domain, state_domain)
        if transition_domains != expected_domains:
            raise ShapeMismatchError(transition_domains, expected_domains)

    @property
    def _state_count(self) -> int:
        return len(self.starting_distribution.variable.domain.simple_sets)

    def _starting_probability(self, state: int) -> float:
        return self.starting_distribution.probabilities[hash(state)]

    def _transition_probability(self, state: int, next_state: int) -> float:
        return self.transition_model.probabilities[state, next_state]

    def ground(self, parts_to_ground: list[Match]) -> ProbabilisticCircuit:
        """
        Ground one copy of the template per part and chain them into a hidden Markov
        model.

        :param parts_to_ground: The query parts, one per position in the sequence, in
            sequence order.
        :return: A circuit over all variables implied by the query, with the per-
            position hidden states marginalized out. Empty if ``parts_to_ground`` is.
        """
        if len(parts_to_ground) == 0:
            return ProbabilisticCircuit()

        result = ProbabilisticCircuit()
        roots = [
            self._ground_and_mount_part(result, index, part)
            for index, part in enumerate(parts_to_ground)
        ]

        if len(roots[0].subcircuits) != self._state_count:
            raise ShapeMismatchError((len(roots[0].subcircuits),), (self._state_count,))

        # Read every position's emission branches once, up front, since the chain
        # built below mutates the circuit -- if it re-read a position's branches
        # after mutating an earlier one, "state s" could stop meaning the same thing
        # at every position.
        emission_given_state = [list(root.subcircuits) for root in roots]

        self._point_root_at_hidden_markov_chain(result, roots[0], emission_given_state)

        result.remove_unreachable_nodes(roots[0])
        result.simplify()
        return result

    @staticmethod
    def _ground_and_rename_part(
        template_distribution: RelationalProbabilisticCircuit,
        part: Match,
        index: int,
        excluded_variables: list,
    ) -> ProbabilisticCircuit:
        """
        Ground one part and rename its variables under its namespace prefix.

        :param template_distribution: The fitted circuit grounded once per part.
        :param part: The query part being grounded.
        :param index: Position of the part in its parent list; used as fallback prefix
            when ``part`` does not carry a symbolic variable.
        :param excluded_variables: Variables left unrenamed, e.g. latent variables
            shared with a parent circuit.
        :return: A self-contained circuit ready to be mounted into a parent circuit.
        """
        part_circuit = template_distribution.ground(part)
        prefix = MarkovChainDistributionTemplate._prefix_for_part(part, index)
        part_circuit.rename_variables_with_prefix(prefix, excluded_variables)
        return part_circuit

    @staticmethod
    def _mount_part(
        result: ProbabilisticCircuit, part_circuit: ProbabilisticCircuit
    ) -> Unit:
        """
        Mount an already-grounded, already-renamed part circuit into ``result``.

        :param result: The circuit ``part_circuit`` is mounted into.
        :param part_circuit: A self-contained circuit for one grounded part.
        :return: The root of the mounted part, owned by ``result``.
        """
        part_root_index = part_circuit.root.index
        node_index_map = result.mount(part_circuit.root)
        return node_index_map[part_root_index]

    def _ground_and_mount_part(
        self, result: ProbabilisticCircuit, index: int, part: Match
    ):
        """
        Ground one part of the sequence and mount it into ``result``.

        :param result: The circuit the grounded part is mounted into.
        :param index: Position of the part in the sequence; used as fallback prefix when
            ``part`` does not carry a symbolic variable.
        :param part: The query part being grounded.
        :return: The root of the mounted part, owned by ``result``.
        """
        part_circuit = self._ground_and_rename_part(
            self.template_distribution, part, index, []
        )
        return self._mount_part(result, part_circuit)

    def _point_root_at_hidden_markov_chain(
        self,
        result: ProbabilisticCircuit,
        first_root: SumUnit,
        emission_given_state: list,
    ) -> None:
        """
        Rebuild ``first_root``'s edges so it becomes the root of the whole chain, from the last
        position back to the first: each position pairs its emission with the sum of the next
        position's continuations, weighted by :attr:`transition_model`, and ``first_root``
        weights the whole continuations by :attr:`starting_distribution`.

        :param result: The circuit every new node is added to.
        :param first_root: The mounted root of the first grounded part; ends up as
            the root of the whole chain.
        :param emission_given_state: ``emission_given_state[t][s]`` is
            ``P(observation_t | state_t = s)``, read once before any mutation.
        """
        continuation_given_state = emission_given_state[-1]
        for position in reversed(range(len(emission_given_state) - 1)):
            continuation_given_state = self._continuation_given_state_at(
                result, position, continuation_given_state, emission_given_state
            )

        for state, own_subcircuit in enumerate(emission_given_state[0]):
            result.remove_edge(first_root, own_subcircuit)
            first_root.add_subcircuit(
                continuation_given_state[state],
                np.log(self._starting_probability(state)),
            )

    def _continuation_given_state_at(
        self,
        result: ProbabilisticCircuit,
        position: int,
        next_continuation_given_state: list,
        emission_given_state: list,
    ) -> list:
        """
        Build ``P(observation_position, ..., observation_{T-1} | state_position = s)``
        for every state ``s``, from the next position's already-built continuations.

        :param result: The circuit every new node is added to.
        :param position: The position this continuation is built for.
        :param next_continuation_given_state: Position ``position + 1``'s already-built
            continuations, indexed by state.
        :param emission_given_state: ``emission_given_state[t][s]`` is
            ``P(observation_t | state_t = s)``.
        :return: The new continuations for ``position``, indexed by state.
        """
        return [
            self._joint_of_emission_and_transition(
                result,
                position,
                state,
                next_continuation_given_state,
                emission_given_state,
            )
            for state in range(self._state_count)
        ]

    def _joint_of_emission_and_transition(
        self,
        result: ProbabilisticCircuit,
        position: int,
        state: int,
        next_continuation_given_state: list,
        emission_given_state: list,
    ) -> ProductUnit:
        """
        Build ``P(observation_position, ..., observation_{T-1} | state_position = state)``:
        the current position's own emission, paired with a sum over the next state of
        its continuation weighted by the transition probability.

        :param result: The circuit every new node is added to.
        :param position: The position this joint is built for.
        :param state: The state of ``position`` this joint is conditioned on.
        :param next_continuation_given_state: Position ``position + 1``'s already-built
            continuations, indexed by state.
        :param emission_given_state: ``emission_given_state[t][s]`` is
            ``P(observation_t | state_t = s)``.
        :return: The joint's root.
        """
        transition = SumUnit(probabilistic_circuit=result)
        for next_state in range(self._state_count):
            transition.add_subcircuit(
                next_continuation_given_state[next_state],
                np.log(self._transition_probability(state, next_state)),
            )
        joint = ProductUnit(probabilistic_circuit=result)
        joint.add_subcircuit(emission_given_state[position][state])
        joint.add_subcircuit(transition)
        return joint


# %% a chain over the classes of the parts of an ordered relation


@dataclass(kw_only=True)
class PartClassProbability:
    """
    The probability of one concrete class of parts at a point of a sequence of parts.
    """

    part_class: type
    """
    The concrete class of the part.
    """

    probability: float
    """
    The probability of the class at that point.
    """


@dataclass(kw_only=True)
class PartClassTransition:
    """
    The probability that a part of one concrete class directly follows a part of
    another.
    """

    predecessor_class: type
    """
    The class of the earlier part.
    """

    successor_class: type
    """
    The class of the part that follows it.
    """

    probability: float
    """
    The probability of the successor class given the predecessor class.
    """


@dataclass(kw_only=True)
class PartClassChain:
    """
    A Markov chain over the concrete classes of the parts of an ordered relation, with
    an end state, so it gives the probability of every sequence of classes, its length
    included.
    """

    empty_probability: float
    """
    The probability that the relation holds no part.
    """

    first_part_probabilities: list[PartClassProbability]
    """
    The probability of the class of the first part, for every class of the chain.
    """

    transitions: list[PartClassTransition]
    """
    The probability of the class of the next part given the class of a part, for every
    pair of classes of the chain.
    """

    last_part_probabilities: list[PartClassProbability]
    """
    The probability that a part of each class of the chain is the last one.
    """

    @classmethod
    def from_sequences(
        cls, *, sequences: list[list[type]], part_classes: Sequence[type]
    ) -> PartClassChain:
        """
        :param sequences: The class of every part of each training instance, in order.
        :param part_classes: The classes of the chain; every class in the sequences is
            one of them.
        :return: The chain of the highest likelihood of the sequences.
        """
        first_classes = Counter(sequence[0] for sequence in sequences if sequence)
        last_classes = Counter(sequence[-1] for sequence in sequences if sequence)
        pairs = Counter(
            (predecessor, successor)
            for sequence in sequences
            for predecessor, successor in zip(sequence, sequence[1:])
        )
        occurrences = Counter(
            part_class for sequence in sequences for part_class in sequence
        )
        non_empty = sum(first_classes.values())
        return cls(
            empty_probability=(len(sequences) - non_empty) / len(sequences),
            first_part_probabilities=[
                PartClassProbability(
                    part_class=part_class,
                    probability=first_classes[part_class] / len(sequences),
                )
                for part_class in part_classes
            ],
            transitions=[
                PartClassTransition(
                    predecessor_class=predecessor,
                    successor_class=successor,
                    probability=pairs[predecessor, successor]
                    / occurrences[predecessor],
                )
                for predecessor in part_classes
                for successor in part_classes
            ],
            last_part_probabilities=[
                PartClassProbability(
                    part_class=part_class,
                    probability=last_classes[part_class] / occurrences[part_class],
                )
                for part_class in part_classes
            ],
        )

    @property
    def part_classes(self) -> list[type]:
        """
        The classes of the chain, in the order it was fitted with.
        """
        return [first_part.part_class for first_part in self.first_part_probabilities]

    def first_part_probability(self, *, part_class: type) -> float:
        """
        :param part_class: A concrete class of parts.
        :return: The probability that the first part is of that class; ``0`` for a class
            the chain does not know.
        """
        return next(
            (
                first_part.probability
                for first_part in self.first_part_probabilities
                if first_part.part_class is part_class
            ),
            0.0,
        )

    def last_part_probability(self, *, part_class: type) -> float:
        """
        :param part_class: A concrete class of parts.
        :return: The probability that a part of that class is the last one; ``0`` for a
            class the chain does not know.
        """
        return next(
            (
                last_part.probability
                for last_part in self.last_part_probabilities
                if last_part.part_class is part_class
            ),
            0.0,
        )

    def transition_probability(
        self, *, predecessor_class: type, successor_class: type
    ) -> float:
        """
        :param predecessor_class: The class of a part.
        :param successor_class: The class of the part that follows it.
        :return: The probability of the successor class given the predecessor class;
            ``0`` for a class the chain does not know.
        """
        return next(
            (
                transition.probability
                for transition in self.transitions
                if transition.predecessor_class is predecessor_class
                and transition.successor_class is successor_class
            ),
            0.0,
        )

    def log_probability(self, *, sequence: Sequence[type]) -> float:
        """
        :param sequence: The classes of the parts of a relation, in order.
        :return: The log of the probability that the relation holds parts of exactly
            these classes in this order, and no more.
        """
        if not sequence:
            probabilities = [self.empty_probability]
        else:
            probabilities = [
                self.first_part_probability(part_class=sequence[0]),
                *(
                    self.transition_probability(
                        predecessor_class=predecessor, successor_class=successor
                    )
                    for predecessor, successor in zip(sequence, sequence[1:])
                ),
                self.last_part_probability(part_class=sequence[-1]),
            ]
        with np.errstate(divide="ignore"):
            return float(np.sum(np.log(probabilities)))

    def number_of_parts_probabilities(
        self, *, maximum_number_of_parts: int
    ) -> np.ndarray:
        """
        :param maximum_number_of_parts: The most parts to give a probability.
        :return: The probability of exactly ``n`` parts, at index ``n``, for every
            number up to the maximum.
        """
        part_classes = self.part_classes
        last_part = np.array(
            [
                self.last_part_probability(part_class=part_class)
                for part_class in part_classes
            ]
        )
        transitions = np.array(
            [
                [
                    self.transition_probability(
                        predecessor_class=predecessor, successor_class=successor
                    )
                    for successor in part_classes
                ]
                for predecessor in part_classes
            ]
        )
        # the probability of every class of the last part of the sequences so far
        last_class = np.array(
            [
                self.first_part_probability(part_class=part_class)
                for part_class in part_classes
            ]
        )
        probabilities = [self.empty_probability]
        for _ in range(maximum_number_of_parts):
            probabilities.append(float(last_class @ last_part))
            last_class = last_class @ transitions
        return np.array(probabilities)

    def most_probable_sequences(
        self,
        *,
        minimum_remaining_probability: float,
        maximum_number_of_sequences: int,
        minimum_number_of_parts: int = 0,
        maximum_number_of_parts: int | None = None,
    ) -> list[tuple[type, ...]]:
        """
        :param minimum_remaining_probability: The share of the probability of the
            sequences of an allowed length left out below which no more are added.
        :param maximum_number_of_sequences: The most sequences to return.
        :param minimum_number_of_parts: The fewest parts of a sequence.
        :param maximum_number_of_parts: The most parts of a sequence; any number when
            ``None``.
        :return: The most probable sequences of classes of an allowed length, most
            probable first, until those left out hold less than the minimum share or the
            maximum number is reached.
        """
        number_of_parts_probabilities = self.number_of_parts_probabilities(
            maximum_number_of_parts=max(
                minimum_number_of_parts, maximum_number_of_parts or 0
            )
        )
        shorter = number_of_parts_probabilities[:minimum_number_of_parts].sum()
        longer = (
            0.0
            if maximum_number_of_parts is None
            else 1.0
            - number_of_parts_probabilities[: maximum_number_of_parts + 1].sum()
        )
        allowed_probability = 1.0 - shorter - longer
        tie_breaker = itertools.count()
        # entries: negative probability, tie breaker, sequence, whether it is complete
        queue = (
            []
            if minimum_number_of_parts > 0
            else [(-self.empty_probability, next(tie_breaker), (), True)]
        )
        if maximum_number_of_parts != 0:
            for first_part in self.first_part_probabilities:
                queue.append(
                    (
                        -first_part.probability,
                        next(tie_breaker),
                        (first_part.part_class,),
                        False,
                    )
                )
        heapq.heapify(queue)
        sequences = []
        remaining_probability = allowed_probability
        while (
            queue
            and remaining_probability
            >= minimum_remaining_probability * allowed_probability
            and len(sequences) < maximum_number_of_sequences
        ):
            negative_probability, _, sequence, complete = heapq.heappop(queue)
            if negative_probability == 0.0:
                break
            if complete:
                sequences.append(sequence)
                remaining_probability += negative_probability
                continue
            last_class = sequence[-1]
            if len(sequence) >= minimum_number_of_parts:
                heapq.heappush(
                    queue,
                    (
                        negative_probability
                        * self.last_part_probability(part_class=last_class),
                        next(tie_breaker),
                        sequence,
                        True,
                    ),
                )
            if maximum_number_of_parts is not None and (
                len(sequence) >= maximum_number_of_parts
            ):
                continue
            for successor in self.part_classes:
                heapq.heappush(
                    queue,
                    (
                        negative_probability
                        * self.transition_probability(
                            predecessor_class=last_class, successor_class=successor
                        ),
                        next(tie_breaker),
                        (*sequence, successor),
                        False,
                    ),
                )
        return sequences
