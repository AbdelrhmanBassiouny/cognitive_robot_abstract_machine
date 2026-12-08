"""
Markov chains over the parts of ordered relations: a relational, EQL-grounded template
for hidden Markov models expressed as probabilistic circuits, and a chain over the
concrete classes of the parts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import chain, product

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
from krrood.parametrization.feature_extraction.exchangeable_relation import (
    EmptyPosition,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    ProductUnit,
    SumUnit,
    Unit,
    leaf,
)
from krrood.random_events.variable import Symbolic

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
    an end state, fitted on the orders of the training instances.

    It is queried as the circuit :meth:`to_circuit` translates it into.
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

    maximum_number_of_parts: int
    """
    The most parts any training instance held in the relation.
    """

    @classmethod
    def from_sequences(
        cls, *, sequences: list[list[type]], part_classes: Sequence[type]
    ) -> PartClassChain:
        """
        Fit a chain on the orders of the training instances.

        :param sequences: The class of every part of each training instance, in order.
        :param part_classes: The classes of the chain; every class in the sequences is
            one of them.
        :return: The chain of the highest likelihood of the sequences.
        """
        first_classes = Counter(sequence[0] for sequence in sequences if sequence)
        last_classes = Counter(sequence[-1] for sequence in sequences if sequence)
        pairs = Counter(
            chain.from_iterable(zip(sequence, sequence[1:]) for sequence in sequences)
        )
        occurrences = Counter(chain.from_iterable(sequences))
        non_empty = sum(first_classes.values())
        number_of_sequences = len(sequences)
        return cls(
            empty_probability=(len(sequences) - non_empty) / len(sequences),
            first_part_probabilities=[
                PartClassProbability(
                    part_class=part_class,
                    probability=first_classes[part_class] / number_of_sequences,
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
                for predecessor, successor in product(part_classes, repeat=2)
            ],
            last_part_probabilities=[
                PartClassProbability(
                    part_class=part_class,
                    probability=last_classes[part_class] / occurrences[part_class],
                )
                for part_class in part_classes
            ],
            maximum_number_of_parts=max(len(sequence) for sequence in sequences),
        )

    def to_circuit(self, *, positions: Sequence[Symbolic]) -> ProbabilisticCircuit:
        """
        Translate the chain into a circuit over the classes at the given positions.

        :param positions: The variable of the class of the part at every position, at
            least one, in order, each with the classes of the chain and
            :attr:`~krrood.parametrization.feature_extraction.exchangeable_relation.EmptyPosition.PAST_THE_LAST_PART`
            as its values.
        :return: The distribution of the chain over the sequences of at most as many
            parts as there are positions, every position past the last part empty.
        """
        return _PartClassChainCircuitBuilder(chain=self, positions=positions).build()


@dataclass(kw_only=True)
class _PartClassChainCircuitBuilder:
    """
    Builds the circuit of a :class:`PartClassChain`, sharing the circuit of the rest of
    a sequence among every way of reaching its first position with the same class.
    """

    chain: PartClassChain
    """
    The chain to translate.
    """

    positions: Sequence[Symbolic]
    """
    The variable of the class of the part at every position, in order.
    """

    circuit: ProbabilisticCircuit = field(default_factory=ProbabilisticCircuit)
    """
    The circuit being built.
    """

    remaining_distributions: dict[tuple[int, type | None], Unit] = field(
        default_factory=dict
    )
    """
    The distribution of the positions from a position on, keyed by that position and the
    class of the part before it, ``None`` before the first part.
    """

    ending_probabilities: dict[tuple[int, type | None], float] = field(
        default_factory=dict
    )
    """
    The probability that the sequence ends within the positions from a position on,
    keyed like :attr:`remaining_distributions`.
    """

    def build(self) -> ProbabilisticCircuit:
        """
        Build the circuit of the whole sequence.

        :return: The circuit of the chain over :attr:`positions`.
        """
        self.remaining_distribution(position=0, previous_class=None)
        return self.circuit

    def immediate_ending_probability(self, *, previous_class: type | None) -> float:
        """
        Give the probability that no part follows a part of a class.

        :param previous_class: The class of the last part, ``None`` for no part.
        :return: The probability that the sequence ends after it.
        """
        if previous_class is None:
            return self.chain.empty_probability
        return next(
            last_part.probability
            for last_part in self.chain.last_part_probabilities
            if last_part.part_class is previous_class
        )

    def next_class_probabilities(
        self, *, previous_class: type | None
    ) -> list[PartClassProbability]:
        """
        Give the distribution of the class of the part after a part of a class.

        :param previous_class: The class of a part, ``None`` before the first part.
        :return: The probability of every class of the next part.
        """
        if previous_class is None:
            return self.chain.first_part_probabilities
        return [
            PartClassProbability(
                part_class=transition.successor_class,
                probability=transition.probability,
            )
            for transition in self.chain.transitions
            if transition.predecessor_class is previous_class
        ]

    def probability_of_ending(
        self, *, position: int, previous_class: type | None
    ) -> float:
        """
        Give the probability that the sequence ends within the positions left.

        :param position: The first position still to fill.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :return: The probability that the sequence ends within the positions from
            ``position`` on.
        """
        key = (position, previous_class)
        if key in self.ending_probabilities:
            return self.ending_probabilities[key]
        continuing = self.probability_of_ending_after_another_part(
            position=position, previous_class=previous_class
        )
        self.ending_probabilities[key] = (
            self.immediate_ending_probability(previous_class=previous_class)
            + continuing
        )
        return self.ending_probabilities[key]

    def probability_of_ending_after_another_part(
        self, *, position: int, previous_class: type | None
    ) -> float:
        """
        Give the probability that a part fills a position and the sequence still ends.

        :param position: The first position still to fill.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :return: The probability that the sequence holds a part at ``position`` and
            ends within the positions after it; 0 past the last position.
        """
        if position == len(self.positions):
            return 0.0
        return sum(
            next_class.probability
            * self.probability_of_ending(
                position=position + 1, previous_class=next_class.part_class
            )
            for next_class in self.next_class_probabilities(
                previous_class=previous_class
            )
        )

    def remaining_distribution(
        self, *, position: int, previous_class: type | None
    ) -> Unit:
        """
        Give the shared distribution of the positions left, building it once.

        :param position: The first position still to fill; there is one.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :return: The distribution of the positions from ``position`` on, given that the
            sequence ends within them.
        """
        key = (position, previous_class)
        if key in self.remaining_distributions:
            return self.remaining_distributions[key]
        self.remaining_distributions[key] = self.mixture_of_endings(
            position=position, previous_class=previous_class
        )
        return self.remaining_distributions[key]

    def mixture_of_endings(self, *, position: int, previous_class: type | None) -> Unit:
        """
        Build the distribution of the positions left as a mixture of the ways to end.

        :param position: The first position still to fill; there is one.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :return: The mixture of ending at once and of continuing with a part of every
            class, given that the sequence ends within the positions from ``position``.
        """
        normalizer = self.probability_of_ending(
            position=position, previous_class=previous_class
        )
        mixture = SumUnit(probabilistic_circuit=self.circuit)
        self.add_immediate_ending(
            mixture=mixture,
            position=position,
            previous_class=previous_class,
            normalizer=normalizer,
        )
        self.add_continuations(
            mixture=mixture,
            position=position,
            previous_class=previous_class,
            normalizer=normalizer,
        )
        return mixture

    def add_continuations(
        self,
        *,
        mixture: SumUnit,
        position: int,
        previous_class: type | None,
        normalizer: float,
    ) -> None:
        """
        Add the continuation with a part of every possible class to a mixture.

        :param mixture: The mixture of the ways to end from ``position`` on.
        :param position: The first position still to fill.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :param normalizer: The probability that the sequence ends within the positions
            from ``position`` on.
        """
        for next_class in self.next_class_probabilities(previous_class=previous_class):
            self.add_continuation(
                mixture=mixture,
                position=position,
                next_class=next_class,
                normalizer=normalizer,
            )

    def add_immediate_ending(
        self,
        *,
        mixture: SumUnit,
        position: int,
        previous_class: type | None,
        normalizer: float,
    ) -> None:
        """
        Add the empty rest of the sequence to a mixture, unless it is impossible.

        :param mixture: The mixture of the ways to end from ``position`` on.
        :param position: The first position still to fill.
        :param previous_class: The class of the part before it, ``None`` for no part.
        :param normalizer: The probability that the sequence ends within the positions
            from ``position`` on.
        """
        ending = self.immediate_ending_probability(previous_class=previous_class)
        if not ending > 0.0:
            return
        mixture.add_subcircuit(
            self.empty_tail(position=position), np.log(ending / normalizer)
        )

    def add_continuation(
        self,
        *,
        mixture: SumUnit,
        position: int,
        next_class: PartClassProbability,
        normalizer: float,
    ) -> None:
        """
        Add the continuation with a part of one class to a mixture, if it is possible.

        :param mixture: The mixture of the ways to end from ``position`` on.
        :param position: The first position still to fill.
        :param next_class: The class of the part at ``position`` and its probability.
        :param normalizer: The probability that the sequence ends within the positions
            from ``position`` on.
        """
        weight = next_class.probability * (
            self.probability_of_ending(
                position=position + 1, previous_class=next_class.part_class
            )
        )
        if not weight > 0.0:
            return
        mixture.add_subcircuit(
            self.continuation_given_part(
                position=position, part_class=next_class.part_class
            ),
            np.log(weight / normalizer),
        )

    def continuation_given_part(self, *, position: int, part_class: type) -> Unit:
        """
        Give the distribution of the sequence from a part of a class on.

        :param position: A position.
        :param part_class: The class of the part at it.
        :return: The distribution of the positions from ``position`` on, given the class
            at it.
        """
        part = self.position_leaf(position=position, value=part_class)
        if position + 1 == len(self.positions):
            return part
        continuation = ProductUnit(probabilistic_circuit=self.circuit)
        continuation.add_subcircuit(part)
        continuation.add_subcircuit(
            self.remaining_distribution(
                position=position + 1, previous_class=part_class
            )
        )
        return continuation

    def empty_tail(self, *, position: int) -> Unit:
        """
        Give the distribution of a sequence that has ended.

        :param position: A position.
        :return: The distribution that leaves every position from ``position`` on
            empty.
        """
        if position + 1 == len(self.positions):
            return self.position_leaf(
                position=position, value=EmptyPosition.PAST_THE_LAST_PART
            )
        return self.product_of_empty_positions(position=position)

    def product_of_empty_positions(self, *, position: int) -> ProductUnit:
        """
        Build the product that leaves several positions empty.

        :param position: A position.
        :return: The product of the empty leaves of every position from ``position``
            on.
        """
        empty_positions = ProductUnit(probabilistic_circuit=self.circuit)
        for empty_position in range(position, len(self.positions)):
            empty_positions.add_subcircuit(
                self.position_leaf(
                    position=empty_position, value=EmptyPosition.PAST_THE_LAST_PART
                )
            )
        return empty_positions

    def position_leaf(self, *, position: int, value: type | EmptyPosition) -> Unit:
        """
        Build the leaf that fixes the value at a position.

        :param position: A position.
        :param value: The value of its variable.
        :return: The leaf that gives the variable of the position that value.
        """
        return leaf(
            SymbolicDistribution(
                variable=self.positions[position], probabilities={hash(value): 1.0}
            ),
            probabilistic_circuit=self.circuit,
        )
