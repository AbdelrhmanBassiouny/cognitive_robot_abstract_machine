"""
A query backend that answers a goal with plans, found by breadth-first search over
states.
"""

from __future__ import annotations

import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field

from typing_extensions import Any, Hashable, Iterator

from krrood.class_diagrams.factory_parameter import FactoryParameter
from krrood.entity_query_language.backends import GenerativeBackend
from krrood.entity_query_language.evaluation_context import EvaluationContext
from krrood.entity_query_language.factories import an, entity, literal
from krrood.entity_query_language.query.match import Match
from krrood.entity_query_language.query.query import Entity
from krrood.patterns.classproperty import classproperty
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.state import State, StateChange
from krrood.utils import ensure_hashable

# %% plans


@dataclass(kw_only=True, eq=False)
class Plan:
    """
    Ground actions to carry out one after the other.
    """

    steps: tuple[AssertiveKnowledgeAction, ...]
    """
    The actions, first to last.
    """


@dataclass(kw_only=True)
class ReachedState:
    """
    A state the search reached, with the action that made it from the state before.
    """

    state: State
    """
    The state itself.
    """

    previous: ReachedState | None = None
    """
    What the state was made from, or ``None`` for the state the search starts in.
    """

    action: AssertiveKnowledgeAction | None = None
    """
    The action that made the state from the previous one.
    """

    def plan(self) -> Plan:
        """
        :return: The actions that lead here from the state the search started in.
        """
        steps = []
        reached = self
        while reached.previous is not None:
            steps.append(reached.action)
            reached = reached.previous
        return Plan(steps=tuple(reversed(steps)))


# %% where the time goes


@dataclass(kw_only=True)
class SearchStatistics:
    """
    What one search did and how long each part of it took, in seconds.
    """

    states: int = 0
    """
    The distinct states reached.
    """

    successors: int = 0
    """
    The states made by applying an action, repeated ones included.
    """

    seconds: dict[str, float] = field(default_factory=dict)
    """
    The time spent in each named part of the search.
    """

    @contextmanager
    def timed(self, *, part: str) -> Iterator[None]:
        """
        Adds the time the body takes to a part of the search.

        :param part: The name of the part.
        """
        start = time.perf_counter()
        yield
        self.seconds[part] = self.seconds.get(part, 0.0) + time.perf_counter() - start


# %% the backend


@dataclass(kw_only=True)
class PlanningBackend(GenerativeBackend):
    """
    Generates the plans that lead to a state in which the ``where`` conditions of a
    pattern of :class:`Plan` hold, shortest first, one for each such state.

    It starts in the state the pattern is evaluated in.
    """

    action_types: tuple[type[AssertiveKnowledgeAction], ...]
    """
    The actions a plan may consist of.
    """

    maximum_plan_length: int | None = None
    """
    The most actions a plan may have, or ``None`` for no limit.

    Without a limit the search does not end where actions keep making new states.
    """

    reuses_queries: bool = False
    """
    Whether the query of each action is built once instead of in every state.
    """

    statistics: SearchStatistics = field(default_factory=SearchStatistics, init=False)
    """
    What the last search did.
    """

    _application_queries: dict[Hashable, Entity[State]] = field(
        default_factory=dict, init=False, repr=False
    )
    """
    The query that applies each ground action met so far.
    """

    @classproperty
    def reads_state(cls) -> bool:
        return True

    def can_generate(self, *, unstated_field: FactoryParameter) -> bool:
        return unstated_field.owner_type is Plan

    def _evaluate(self, *, expression: Match[Plan]) -> Iterator[Plan]:
        # An empty change turns whatever the evaluation reads into a State.
        start = EvaluationContext.current_term_reader().apply_change(
            change=StateChange()
        )
        # evaluate_condition answers wrongly for a goal that is only a quantifier.
        goal = (
            an(entity(literal(True)))
            .where(literal(True), *expression._where_conditions_)
            .limit(n=1)
        )
        self.statistics = SearchStatistics()
        plans = 0
        for reached in self._reached_states(start=start):
            with self.statistics.timed(part="check the goal"):
                results = goal.tolist(state=reached.state)
            if not results:
                continue
            yield reached.plan()
            plans += 1
            if plans == expression._limit_:
                return

    def _reached_states(self, *, start: State) -> Iterator[ReachedState]:
        """
        :param start: The state to start in.
        :return: Every distinct state the actions reach, by the number of actions that
            it takes to reach it.
        """
        applicable_actions = [
            action_type.applicable_actions() for action_type in self.action_types
        ]
        first = ReachedState(state=start)
        known = {self.identity_of_state(state=start)}
        self.statistics.states = 1
        yield first
        frontier = deque([(first, 0)])
        while frontier:
            reached, plan_length = frontier.popleft()
            if plan_length == self.maximum_plan_length:
                return
            for successor in self._successors(
                reached=reached, applicable_actions=applicable_actions
            ):
                with self.statistics.timed(part="compare states"):
                    identity = self.identity_of_state(state=successor.state)
                    is_known = identity in known
                    known.add(identity)
                if is_known:
                    continue
                self.statistics.states += 1
                frontier.append((successor, plan_length + 1))
                yield successor

    def _successors(
        self,
        *,
        reached: ReachedState,
        applicable_actions: list[Entity[AssertiveKnowledgeAction]],
    ) -> Iterator[ReachedState]:
        """
        :param reached: The state to act in.
        :param applicable_actions: The query of each action type's applicable actions.
        :return: What each applicable action makes of the state.
        """
        for action_type, query in zip(self.action_types, applicable_actions):
            if not self.reuses_queries:
                with self.statistics.timed(part="build the action queries"):
                    query = action_type.applicable_actions()
            with self.statistics.timed(part="find applicable actions"):
                actions = query.tolist(state=reached.state)
            for action in actions:
                with self.statistics.timed(part="build the action queries"):
                    application = self._application_query(action=action)
                with self.statistics.timed(part="apply actions"):
                    state = application.first(state=reached.state)
                self.statistics.successors += 1
                yield ReachedState(state=state, previous=reached, action=action)

    def _application_query(self, *, action: AssertiveKnowledgeAction) -> Entity[State]:
        """
        :param action: A ground action.
        :return: The query of the state after *action*.
        """
        if not self.reuses_queries:
            return State.apply_action(action=action)
        key = type(action), *map(id, action.parameter_values.values())
        if key not in self._application_queries:
            self._application_queries[key] = State.apply_action(action=action)
        return self._application_queries[key]

    @classmethod
    def identity_of_state(cls, *, state: State) -> Hashable:
        """
        :param state: A state.
        :return: The ground terms whose value differs from the live one, with that
            value, and the objects the state adds and removes. Two states have it in
            common when every ground term reads the same in both.
        """
        changed_values = set()
        for term in {*state.assignments, *state.insertions}:
            value = cls._identity_of_value(value=state.value_of_term(term=term).value)
            if value != cls._identity_of_value(value=term.live_value()):
                changed_values.add((term, value))
        return (
            frozenset(changed_values),
            frozenset(state.added_objects),
            frozenset(state.removed_objects),
        )

    @classmethod
    def _identity_of_value(cls, *, value: Any) -> Hashable:
        """
        :param value: The value of a ground term.
        :return: What tells the value apart from the other values of the ground term.
        """
        if isinstance(value, (list, tuple)):
            return tuple(cls._identity_of_value(value=element) for element in value)
        return ensure_hashable(value)
