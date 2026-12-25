"""
Observer that reads RDR conclusions out of an EQL evaluation.

Classification in the EQL-native RDR is plain evaluation of the rule-tree query.
:class:`ConclusionObserver` listens to it and extracts the inferred conclusion of the
underspecified attribute.
"""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field

from typing_extensions import Any, Iterator, List, Self
from uuid import UUID

from ordered_set import OrderedSet

from krrood.entity_query_language.core.base_expressions import (
    OperationResult,
    SymbolicExpression,
)
from krrood.entity_query_language.core.mapped_variable import CanBehaveLikeAVariable
from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.rules.conclusion import Add
from krrood.entity_query_language.rules.conclusion_selector import ConclusionSelector
from krrood.entity_query_language.evaluation import (
    EvaluationContext,
    EvaluationObserver,
    EvaluationTracker,
    SatisfiedConditionTracker,
    get_evaluation_context,
)


@dataclass(kw_only=True)
class FiredConclusion:
    """
    A single conclusion observed during evaluation of the rule tree.
    """

    value: Any
    """The inferred value bound to the conclusion variable (e.g. ``Species.mammal``)."""
    conditions_root: SymbolicExpression
    """
    The conditions-root expression at which the conclusion was processed.
    """

    result: OperationResult
    """The full result, carrying ``bindings`` and ``satisfied_condition_ids``."""
    anchor: SymbolicExpression | None = None
    """
    The condition node of the rule that produced this conclusion (the firing ``Add``'s
    parent).

    This is the insertion point for a refinement that overrides this conclusion.
    """

    add_node: Add | None = None
    """
    The ``Add`` conclusion node that fired.
    """


@dataclass(kw_only=True)
class ConclusionObserver(EvaluationObserver):
    """
    Collects the conclusion bound to a target variable during EQL evaluation.

    Hooks :meth:`on_conclusions_processed`, which fires at the conditions root once
    conclusions (``Add`` nodes) have updated the bindings and the result is true. The
    inferred value is whatever the target variable is bound to at that point.
    """

    conclusion_variable: CanBehaveLikeAVariable
    """
    The (underspecified) attribute variable whose bound value is the conclusion to
    collect.
    """

    fired: List[FiredConclusion] = field(init=False, default_factory=list)
    """
    The conclusions observed so far, in firing order.
    """

    @property
    def conclusion_id(self) -> UUID:
        """:return: The id of :attr:`conclusion_variable`, the binding key looked up in
        each evaluated result."""
        return self.conclusion_variable._id_

    def reset(self) -> None:
        """
        Clear any captured conclusions, ready for a fresh evaluation.
        """
        self.fired = []

    def on_conclusions_processed(
        self, *, expression: SymbolicExpression, result: OperationResult
    ) -> None:
        """
        Record a :class:`FiredConclusion` when the conclusion attribute is bound in
        ``result``.

        See :meth:`EvaluationObserver.on_conclusions_processed`.
        """
        if self.conclusion_id not in result.bindings:
            return
        value = result.bindings[self.conclusion_id]
        add_node = self._find_firing_add(conditions_root=expression, value=value)
        anchor = add_node._parent_ if add_node is not None else expression
        self.fired.append(
            FiredConclusion(
                value=value,
                conditions_root=expression,
                result=result,
                anchor=anchor,
                add_node=add_node,
            )
        )

    def _find_firing_add(
        self, *, conditions_root: SymbolicExpression, value: Any
    ) -> Add | None:
        """
        :return: The ``Add`` (among the conclusions that propagated to ``conditions_root``)
            whose value matches the inferred ``value`` — i.e. the conclusion that won.
        """
        for conclusion in conditions_root._conclusions_:
            if not isinstance(conclusion, Add):
                continue
            if conclusion.unwrapped_value == value:
                return conclusion
        return None

    @property
    def conclusion(self) -> Any:
        """
        The single inferred value, or ``...`` if no rule fired.

        Single-class RDR conclusions are mutually exclusive, so all captured conclusions
        for one case carry the same value; we return the last one.
        """
        return self.fired[-1].value if self.fired else ...

    @property
    def distinct_conclusions(self) -> List[Any]:
        """
        The distinct inferred values observed (order-preserving).
        """
        seen: List[Any] = []
        for fired_conclusion in self.fired:
            if fired_conclusion.value not in seen:
                seen.append(fired_conclusion.value)
        return seen


@contextmanager
def _keep_state_of_running_evaluation(
    rule_tree_query: SymbolicExpression, case_variable: Variable
) -> Iterator[None]:
    """
    Keep what a running evaluation holds in a rule tree while the rule tree is evaluated
    for another case, since the running one may be of this very rule tree.

    :param rule_tree_query: The root EQL query of the rule tree.
    :param case_variable: The shared variable the rule tree ranges over.
    """
    with ExitStack() as kept_states:
        if get_evaluation_context() is not None:
            kept_states.enter_context(case_variable._keep_domain_())
            for expression in rule_tree_query._all_expressions_:
                if isinstance(expression, ConclusionSelector):
                    kept_states.enter_context(expression._keep_conclusions_())
        yield


def _classify_case_with_context(
    rule_tree_query: SymbolicExpression,
    case_variable: CanBehaveLikeAVariable,
    conclusion_variable: CanBehaveLikeAVariable,
    case: Any,
) -> tuple[ConclusionObserver, EvaluationContext]:
    """
    Evaluate ``rule_tree_query`` against the single ``case``, observing the conclusions
    it fires.

    The case is bound by narrowing ``case_variable``'s domain to ``[case]``. An evaluation
    this is called during goes on with its own context and its own case.

    :param rule_tree_query: The root EQL query of the rule tree.
    :param case_variable: The shared variable the rule tree ranges over.
    :param conclusion_variable: The (underspecified) attribute the rules conclude.
    :param case: The single instance to classify.
    :return: The :class:`ConclusionObserver` and the :class:`EvaluationContext` used.
    """
    observer = ConclusionObserver(conclusion_variable=conclusion_variable)
    context = EvaluationContext(
        observers=[observer, EvaluationTracker(), SatisfiedConditionTracker()]
    )
    with _keep_state_of_running_evaluation(rule_tree_query, case_variable):
        case_variable._update_domain_(domain=[case])
        with context.as_current():
            rule_tree_query.tolist()
    return observer, context


def classify_case(
    rule_tree_query: SymbolicExpression,
    case_variable: CanBehaveLikeAVariable,
    conclusion_variable: CanBehaveLikeAVariable,
    case: Any,
) -> ConclusionObserver:
    """
    Evaluate ``rule_tree_query`` for a single ``case`` and return the observer that
    captured the conclusion(s).

    :param rule_tree_query: The root EQL query of the rule tree.
    :param case_variable: The shared variable the rule tree ranges over.
    :param conclusion_variable: The (underspecified) attribute the rules conclude.
    :param case: The single instance to classify.
    :return: The :class:`ConclusionObserver` holding the captured conclusion(s).
    """
    observer, _ = _classify_case_with_context(
        rule_tree_query, case_variable, conclusion_variable, case
    )
    return observer


@dataclass(kw_only=True)
class ClassificationTrace:
    """
    A read-model of one classification, for explaining/visualizing the rule tree.

    Bundles the rule-tree root with the evaluation observers' id-sets so a renderer can
    colour each rule (fired / evaluated / skipped) and anchor an elided view on the rule
    that actually fired — without re-running evaluation or touching the core pipeline.
    """

    rule_tree_root: SymbolicExpression | None
    """
    The root of the rule tree's condition DAG (``None`` for an empty tree).
    """

    satisfied_condition_ids: OrderedSet[UUID] | None
    """
    Ids of condition nodes whose truth value was True (the fired rules).
    """

    evaluated_expression_ids: OrderedSet[UUID] | None
    """
    Ids of every expression that was evaluated (fired ∪ evaluated-not-fired).
    """

    firing_anchor: SymbolicExpression | None = None
    """
    The condition node of the rule that produced the winning conclusion.
    """

    conclusion: Any = ...
    """
    The inferred conclusion (``...`` if no rule fired).
    """

    @property
    def firing_anchor_id(self) -> UUID | None:
        """:return: The id of :attr:`firing_anchor`, or ``None`` if no rule fired."""
        return self.firing_anchor._id_ if self.firing_anchor is not None else None

    @classmethod
    def from_observer(
        cls,
        *,
        observer: ConclusionObserver,
        rule_tree_root: SymbolicExpression | None,
        evaluated_ids: OrderedSet[UUID] | None,
    ) -> Self:
        """
        Build a trace from a finished :class:`ConclusionObserver` and the evaluated set.
        """
        fired = observer.fired[-1] if observer.fired else None
        return cls(
            rule_tree_root=rule_tree_root,
            satisfied_condition_ids=(
                fired.result.satisfied_condition_ids if fired is not None else None
            ),
            evaluated_expression_ids=evaluated_ids,
            firing_anchor=fired.anchor if fired is not None else None,
            conclusion=observer.conclusion,
        )


def trace_case(
    rule_tree_query: SymbolicExpression,
    case_variable: CanBehaveLikeAVariable,
    conclusion_variable: CanBehaveLikeAVariable,
    case: Any,
    rule_tree_root: SymbolicExpression | None = None,
) -> ClassificationTrace:
    """
    Evaluate ``rule_tree_query`` for one ``case`` and capture a
    :class:`ClassificationTrace`.

    Like :func:`classify_case` but also retains the cumulative *evaluated* id-set from
    the evaluation context (so even branches the evaluation short-circuited can be
    coloured grey), and packages it together with the satisfied set and firing anchor.

    :param rule_tree_query: The root EQL query of the rule tree.
    :param case_variable: The shared variable the rule tree ranges over.
    :param conclusion_variable: The (underspecified) attribute the rules conclude.
    :param case: The single instance to classify.
    :param rule_tree_root: The conditions-root to render (usually the query's); ``None``
        when the trace is not being rendered.
    :return: The :class:`ClassificationTrace` for this case.
    """
    observer, context = _classify_case_with_context(
        rule_tree_query, case_variable, conclusion_variable, case
    )
    evaluated = context.evaluated_expression_ids.snapshot()
    return ClassificationTrace.from_observer(
        observer=observer, rule_tree_root=rule_tree_root, evaluated_ids=evaluated
    )
