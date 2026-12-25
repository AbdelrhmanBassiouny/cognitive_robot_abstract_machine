"""
Conclusion selection operators for the Entity Query Language.

This module provides operators that control which conclusions from operands propagate,
such as ExceptIf, Alternative, and Next.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import chain

from ordered_set import OrderedSet
from typing_extensions import Any, Generic, TYPE_CHECKING, Self, TypeVar

from krrood.entity_query_language.exceptions import SelfReferentialInsertionError
from krrood.entity_query_language.core.variable import Literal, Variable
from krrood.entity_query_language.evaluation_context import get_evaluation_context
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.patterns.classproperty import classproperty
from krrood.entity_query_language.program_version import ProgramVersion
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rules.conclusion import Conclusion
from krrood.entity_query_language.operators.set_operations import Union as EQLUnion
from krrood.entity_query_language.operators.core_logical_operators import (
    LogicalBinaryOperator,
    OR,
    AND,
    chained_logic,
    LogicalOperator,
)
from krrood.entity_query_language.core.base_expressions import (
    Bindings,
    OperationResult,
    Selectable,
    SymbolicExpression,
    TruthValueOperator,
)

if TYPE_CHECKING:
    from krrood.entity_query_language.factories import ConditionType


@dataclass(kw_only=True, eq=False)
class ConclusionSelector(TruthValueOperator, ABC):
    """
    Base class for operators that selects the conclusions to pass through from it's
    operands' conclusions.
    """

    @property
    def _can_hold_rules_of_child_(self) -> bool:
        """
        Unlike :attr:`SymbolicExpression._can_hold_rules_of_child_`, true, since each
        branch is a rule.
        """
        return True

    @classproperty
    def grows_rule_tree_inward(cls) -> bool:
        """
        Whether adding a branch of this type re-anchors it at a fixed base node, growing
        the rule tree inward, rather than wrapping the current root.
        """
        return False

    @property
    def _condition_of_first_rule_(self) -> SymbolicExpression:
        """
        Unlike :attr:`SymbolicExpression._condition_of_first_rule_`, this is found in
        the first branch, which the others were attached to.
        """
        return self._chained_selectors_[0]._children_[0]

    @property
    def _chained_selectors_(self) -> list[ConclusionSelector]:
        """
        The selectors that are the first branch of one another, from the one whose first
        branch is the condition of the first rule to this one.
        """
        selectors = [self]
        while isinstance(selectors[-1]._children_[0], ConclusionSelector):
            selectors.append(selectors[-1]._children_[0])
        return selectors[::-1]

    def _copy_of_rule_tree_(self) -> Self:
        """
        Like :meth:`SymbolicExpression._copy_of_rule_tree_`, with a copy of each branch.
        """
        copy_of_first_branch = self._condition_of_first_rule_._copy_of_rule_tree_()
        for selector in self._chained_selectors_:
            copy_of_first_branch = selector._copy_with_first_branch_(
                copy_of_first_branch=copy_of_first_branch
            )
        return copy_of_first_branch

    def _copy_with_first_branch_(
        self, *, copy_of_first_branch: SymbolicExpression
    ) -> Self:
        """
        :param copy_of_first_branch: The copy that the first branch is replaced by.
        :return: A copy of this selector with a copy of each other branch.
        """
        duplicate = super()._copy_of_rule_tree_()
        duplicate._children_ = []
        first_branch, *other_branches = self._children_
        copies = [copy_of_first_branch]
        copies.extend(branch._copy_of_rule_tree_() for branch in other_branches)
        for branch, branch_copy in zip((first_branch, *other_branches), copies):
            branch_copy._parent_ = duplicate
            duplicate._replace_child_field_(old_child=branch, new_child=branch_copy)
        return duplicate

    def _replace_first_condition_(self, *, condition: SymbolicExpression) -> Self:
        """
        Like :meth:`SymbolicExpression._replace_first_condition_`, but the first rule is
        in the first branch, which the others were attached to.
        """
        first_condition = self._condition_of_first_rule_
        self._chained_selectors_[0]._replace_child_(
            old_child=first_condition,
            new_child=first_condition._replace_first_condition_(condition=condition),
        )
        return self

    def _evaluate__(self, *, sources: OperationResult) -> Iterator[OperationResult]:
        return SelectorChain(
            selectors=self._chained_selectors_, sources=sources
        ).evaluate()

    @abstractmethod
    def _start_selection_(
        self, *, chain: SelectorChain, shared_variables: tuple[Variable, ...]
    ) -> BranchSelection:
        """
        :param chain: The evaluation that the selection is part of.
        :param shared_variables: The variables in the concluded value of every
            conclusion of any branch.
        :return: What selects among the branches in one evaluation.
        """
        ...

    def _conclusions_drawn_from_(
        self, *, result: OperationResult
    ) -> OrderedSet[Conclusion]:
        """
        Unlike :meth:`SymbolicExpression._conclusions_drawn_from_`, these are the
        conclusions of the branch the result comes from, and none if it does not hold.
        """
        if result.is_false:
            return OrderedSet()
        branch_result = result.previous_operation_result
        return branch_result.operand._conclusions_drawn_from_(result=branch_result)

    @classmethod
    def create_and_update_rule_tree(
        cls,
        *conditions: ConditionType,
    ) -> SymbolicExpression:
        """
        Create a new RDR rule (e.g., Refinement, Alternative, Next) and add it to the
        current rule tree.

        Each provided condition is chained with AND, and the resulting branch is
        connected via ElseIf/Next to the current node, representing an alternative/next
        path.

        The anchor (the node the new branch attaches to) is taken from the enclosing
        ``with`` context. For dynamic growth without a ``with`` context, use
        :meth:`insert_at` with an explicit anchor.

        :param conditions: Conditions to chain with AND to create the new condition
            expression.
        :returns: The conditions root after attaching the new condition to the rule
            tree.
        """
        return cls.insert_at(*conditions, anchor=cls._get_current_context_condition())

    @classmethod
    def insert_at(
        cls,
        *conditions: ConditionType,
        anchor: SymbolicExpression,
    ) -> SymbolicExpression:
        """
        Attach a new branch to an explicitly given ``anchor``.

        This is the explicit-anchor counterpart of :meth:`create_and_update_rule_tree`,
        used to grow a live rule-tree DAG (e.g. when an RDR inserts a refinement or
        alternative after observing a misclassification). Conditions are chained with
        AND; the new branch is spliced in between ``anchor`` and the parent the asking
        branch reaches it by, which the enclosing ``with`` context supplies when one
        anchors on ``anchor`` and the structural parent supplies otherwise.

        Any condition already in a tree (has a ``_parent_``) is replaced with the node from
        :meth:`~krrood.entity_query_language.core.base_expressions.SymbolicExpression._node_for_new_position_`
        so splicing it in cannot corrupt the original's ``_parent_``. The anchor is
        cleaned the same way, by
        :meth:`~krrood.entity_query_language.core.base_expressions.SymbolicExpression._parent_outside_`:
        a node can be one rule's whole condition and part of what another rule's
        condition is written over, and the parent it has inside the incoming branch is
        not an edge this splice may re-point.

        :param anchor: The existing condition node the new branch connects to.
        :param conditions: Conditions to chain with AND into the new branch.
        :returns: The newly created condition node (attach conclusions to it via ``with``).
        """
        cleaned_conditions = []
        for condition in conditions:
            if (
                isinstance(condition, SymbolicExpression)
                and condition._parent_ is not None
            ):
                condition = condition._node_for_new_position_()
            cleaned_conditions.append(condition)
        new_condition = chained_logic(AND, *cleaned_conditions)
        # A single condition returned directly by chained_logic may still carry a parent from the
        # pre-cleaning step; detach again if needed — idempotent for a parentless node.
        if (
            isinstance(new_condition, SymbolicExpression)
            and new_condition._parent_ is not None
        ):
            new_condition = new_condition._node_for_new_position_()

        # Splice above the parent the asking branch reaches the anchor by. A shared anchor
        # keeps whichever parent was attached first as its structural one, which may belong to
        # an unrelated branch entirely, so the enclosing ``with`` context decides instead and
        # the structural parent only stands in when no enclosing context anchors on it -- and
        # then only one from outside the branch being added, since a parent inside it is part
        # of what is being spliced in rather than an edge the surrounding graph holds.
        anchor_context = SymbolicExpression._rule_tree_context_anchored_on_(
            condition=anchor
        )
        previous_parent = (
            anchor._parent_outside_(branch=new_condition)
            if anchor_context is None
            else anchor_context.owning_parent
        )

        # Only raise when the anchor is already established in a rule tree (has parents).
        # A freshly-created anchor with no parents indicates _conditions_root_ returned a node
        # from a different, unrelated part of the DAG, which is a different underlying issue —
        # not the self-referential insertion bug we guard against here.
        if new_condition is anchor and anchor._parents_:
            raise SelfReferentialInsertionError(anchor=anchor)

        if new_condition._parents_that_can_hold_rules_:
            new_condition = AND.from_single_condition(condition=new_condition)

        with ProgramVersion.start_next_version(
            changed_filters=anchor._filters_of_rule_
        ):
            new_context = cls._create_between_two_expressions(
                current_condition=anchor, new_condition=new_condition
            )
            if new_context is not anchor and previous_parent is not None:
                previous_parent._replace_child_(old_child=anchor, new_child=new_context)

        # The splice moved the anchor under the node just created, so the asking branch now
        # reaches it by that edge; a later edit in the same context must splice above it.
        if new_context is not anchor and anchor_context is not None:
            anchor_context.owning_parent = new_context

        return new_condition

    @classmethod
    @abstractmethod
    def _get_current_context_condition(
        cls,
    ) -> SymbolicExpression:
        """
        :return: The condition that will be connected to the new condition via this ConclusionSelector.
        """
        ...

    @classmethod
    @abstractmethod
    def _create_between_two_expressions(
        cls,
        *,
        current_condition: SymbolicExpression,
        new_condition: SymbolicExpression,
    ) -> Self:
        """
        Connects the new condition by a ConclusionSelector to the current condition.

        :param current_condition: The current condition in the expression tree.
        :param new_condition: The new condition to be added to the rule tree.
        """
        ...


@dataclass(kw_only=True, eq=False)
class Refinement(LogicalBinaryOperator, ConclusionSelector):
    """
    Conditional branch that yields left unless the right side produces values.

    This encodes an "except if" behavior: when the right condition matches, the left
    branch's conclusions/outputs are excluded; otherwise, left flows through.
    """

    @classproperty
    def grows_rule_tree_inward(cls) -> bool:
        """
        Like :attr:`ConclusionSelector.grows_rule_tree_inward`, but true: a refinement
        is anchored at the rule it refines.
        """
        return True

    def _start_selection_(
        self, *, chain: SelectorChain, shared_variables: tuple[Variable, ...]
    ) -> RefinementSelection:
        return RefinementSelection(selector=self, chain=chain)

    def _unbound_variables_deciding_refinement_(
        self, *, refined_result: OperationResult
    ) -> list[Selectable]:
        """
        :param refined_result: A result of the refined branch that holds.
        :return: The variables that result leaves unbound, that decide whether the
            refinement holds, and that the refined conclusions or the rows of the query
            depend on, so that each of their values is refined on its own.
        """
        unbound_variables = [
            variable
            for variable in self.right._free_variables_
            if variable._id_ not in refined_result.bindings
        ]
        if not unbound_variables:
            return []
        query = self._conditions_scope_
        dependent_expressions = (
            *refined_result.operand._conclusions_drawn_from_(result=refined_result),
            *(query._row_determining_expressions_ if isinstance(query, Query) else ()),
        )
        ids_of_refined_variables = {
            variable._id_
            for expression in dependent_expressions
            for variable in expression._free_variables_
        }
        return [
            variable
            for variable in unbound_variables
            if variable._id_ in ids_of_refined_variables
        ]

    @classmethod
    def _get_current_context_condition(
        cls,
    ) -> ConditionType:
        return SymbolicExpression._current_parent_in_context_stack_()

    @classmethod
    def _create_between_two_expressions(
        cls,
        *,
        current_condition: SymbolicExpression,
        new_condition: LogicalOperator,
    ) -> Self:
        """
        Constructs a new rule from the provided rule type and the current conditions
        root.

        :param current_condition: The current conditions root in the expression tree.
        :param new_condition: The new condition to be added to the rule tree.
        """
        return cls(left=current_condition, right=new_condition)


@dataclass(kw_only=True, eq=False)
class ValueCombination:
    """
    One value for each of several variables, equal to another combination only when it
    holds the very same objects in the same order, since a variable ranges over the
    objects of its domain and two equal objects are still two values.
    """

    values: tuple[Any, ...]
    """
    The value of each variable, in the order of the variables.
    """

    @property
    def identities(self) -> tuple[int, ...]:
        """
        The identities of :attr:`values`, which holding the values keeps from being
        reused.
        """
        return tuple(id(value) for value in self.values)

    def __hash__(self) -> int:
        """
        :return: A hash of :attr:`identities`.
        """
        return hash(self.identities)

    def __eq__(self, other: object) -> bool:
        """
        :return: Whether *other* holds the very same objects in the same order.
        """
        return (
            isinstance(other, ValueCombination) and self.identities == other.identities
        )


@dataclass(kw_only=True)
class ConcludedValueCombinations:
    """
    The combinations of values of the variables shared by the conclusions of all branches
    that the first branch of an :class:`Alternative` already concluded for.
    """

    variables: tuple[Variable, ...]
    """
    The variables whose values make up a combination.
    """

    combinations: set[ValueCombination] = field(default_factory=set)
    """
    The combinations concluded for so far.
    """

    def _combination_in_(self, *, bindings: Bindings) -> ValueCombination:
        """
        :param bindings: Bindings holding a value for every one of :attr:`variables`.
        :return: The combination of those values.
        """
        return ValueCombination(
            values=tuple(bindings[variable._id_] for variable in self.variables)
        )

    def add(self, *, bindings: Bindings) -> None:
        """
        :param bindings: Bindings holding a value for every one of :attr:`variables`,
            whose combination is now concluded for.
        """
        self.combinations.add(self._combination_in_(bindings=bindings))

    def contains(self, *, bindings: Bindings) -> bool:
        """
        :param bindings: Bindings holding a value for every one of :attr:`variables`.
        :return: Whether their combination was already concluded for.
        """
        return self._combination_in_(bindings=bindings) in self.combinations


@dataclass(kw_only=True, eq=False)
class Alternative(ConclusionSelector, OR):
    """
    A conditional branch that behaves like an "else if" clause where the left branch is
    selected if it is true, otherwise the right branch is selected if it is true else
    none of the branches are selected.
    """

    def _start_selection_(
        self, *, chain: SelectorChain, shared_variables: tuple[Variable, ...]
    ) -> AlternativeForEachResult | AlternativeForEachCombination:
        """
        Unlike :meth:`ConclusionSelector._start_selection_`, how it selects depends on
        whether the conclusions share a variable.
        """
        if not shared_variables:
            return AlternativeForEachResult(selector=self, chain=chain)
        return AlternativeForEachCombination(
            selector=self,
            chain=chain,
            concluded=ConcludedValueCombinations(variables=shared_variables),
        )

    @classmethod
    def _get_current_context_condition(
        cls,
    ) -> ConditionType:
        """
        :return: The refinement branch or the chain of a next rule that the current
            context belongs to, together with the alternatives and refinements already
            attached to it, or the conditions root outside of both.
        """
        current_context = SymbolicExpression._current_parent_in_context_stack_()
        branch = current_context
        while (
            isinstance(branch._parent_, (Alternative, Refinement))
            and branch is branch._parent_.left
        ):
            branch = branch._parent_
        if isinstance(branch._parent_, Refinement) and branch is branch._parent_.right:
            return branch
        conditions_root = current_context._conditions_root_
        if isinstance(conditions_root, Next):
            return conditions_root._chain_continued_in_block_(condition=current_context)
        return conditions_root

    @classmethod
    def _create_between_two_expressions(
        cls,
        *,
        current_condition: SymbolicExpression,
        new_condition: LogicalOperator,
    ) -> Self:
        return cls(left=current_condition, right=new_condition)


@dataclass(kw_only=True, eq=False)
class Next(ConclusionSelector, EQLUnion):
    """
    A Union conclusion selector that always evaluates all its operands and combines
    their results.
    """

    def _start_selection_(
        self, *, chain: SelectorChain, shared_variables: tuple[Variable, ...]
    ) -> NextSelection:
        return NextSelection(selector=self, chain=chain)

    def _chain_continued_in_block_(
        self, *, condition: SymbolicExpression
    ) -> SymbolicExpression:
        """
        :param condition: The condition of the rule whose block is open.
        :return: The operand holding that rule with its alternatives, or the last one if
            the block is that of the query, which is the block of its first rule.
        """
        condition_of_first_rule = self
        while isinstance(condition_of_first_rule, ConclusionSelector):
            condition_of_first_rule = condition_of_first_rule._children_[0]
        if condition is self or condition is condition_of_first_rule:
            return self._children_[-1]
        return next(
            chain
            for chain in self._children_
            if condition is chain
            or any(condition is descendant for descendant in chain._descendants_)
        )

    @classmethod
    def _get_current_context_condition(
        cls,
    ) -> ConditionType:
        current_context = SymbolicExpression._current_parent_in_context_stack_()
        return current_context._conditions_root_

    @classmethod
    def _create_between_two_expressions(
        cls,
        *,
        current_condition: SymbolicExpression,
        new_condition: SymbolicExpression,
    ) -> Self:
        match current_condition:
            case cls():
                current_condition.add_child(child=new_condition)
                new_conditions_root = current_condition
            case _:
                new_conditions_root = cls(
                    _operation_children_=(current_condition, new_condition)
                )
        return new_conditions_root


# %% one evaluation


SelectorType = TypeVar("SelectorType", bound=ConclusionSelector)


@dataclass(kw_only=True)
class BranchSelection(Generic[SelectorType], ABC):
    """
    How one selector selects among its branches in one evaluation.
    """

    selector: SelectorType
    """
    The selector whose branches are selected.
    """

    chain: SelectorChain
    """
    The evaluation that this is part of.
    """

    @abstractmethod
    def select_for_result(
        self, *, result: OperationResult
    ) -> Iterator[OperationResult]:
        """
        :param result: The next result of the first branch.
        :return: The results of the branches that are selected for it.
        """
        ...

    def select_after_last_result(self) -> Iterator[OperationResult]:
        """
        :return: The results of the branches that are selected once the first branch has
            no further result.
        """
        yield from ()


@dataclass(kw_only=True)
class RefinementSelection(BranchSelection[Refinement]):
    """
    Selects the refinement wherever it holds, and what it refines elsewhere.
    """

    def select_for_result(
        self, *, result: OperationResult
    ) -> Iterator[OperationResult]:
        if result.is_false:
            yield result
            return
        for refined_result in result.bind_variables(
            variables=self.selector._unbound_variables_deciding_refinement_(
                refined_result=result
            )
        ):
            is_refined = False
            for refinement_result in self.selector._evaluate_child_as_condition_(
                child=self.selector.right, sources=refined_result
            ):
                if refinement_result.is_true:
                    is_refined = True
                    yield refinement_result
            if not is_refined:
                yield refined_result


@dataclass(kw_only=True)
class AlternativeForEachResult(BranchSelection[Alternative]):
    """
    Tries the second branch for every result of the first one that does not hold, as an
    :class:`OR` does.
    """

    has_first_branch_result: bool = field(init=False, default=False)
    """
    Whether the first branch gave any result.
    """

    def select_for_result(
        self, *, result: OperationResult
    ) -> Iterator[OperationResult]:
        self.has_first_branch_result = True
        if result.is_true:
            yield result
            return
        ids_left_out = self.chain.ids_of_conditions_of_one_branch
        bindings = {
            expression_id: value
            for expression_id, value in result.bindings.items()
            if expression_id not in ids_left_out
        }
        yield from self.selector._evaluate_child_as_condition_(
            child=self.selector.right, sources=replace(result, bindings=bindings)
        )

    def select_after_last_result(self) -> Iterator[OperationResult]:
        """
        Unlike :meth:`BranchSelection.select_after_last_result`, the result that nothing
        holds, if the first branch gave no result at all.
        """
        if not self.has_first_branch_result:
            yield from self.selector._results_without_left_results_(
                sources=self.chain.sources
            )


@dataclass(kw_only=True)
class AlternativeForEachCombination(BranchSelection[Alternative]):
    """
    Selects the second branch for the values of the variables shared by all conclusions
    that the first branch holds for none of, whatever else either branch binds.
    """

    concluded: ConcludedValueCombinations
    """
    The values that the first branch held for.
    """

    def select_for_result(
        self, *, result: OperationResult
    ) -> Iterator[OperationResult]:
        if result.is_false:
            return
        for combination in result.bind_variables(variables=self.concluded.variables):
            self.concluded.add(bindings=combination.bindings)
            yield combination

    def select_after_last_result(self) -> Iterator[OperationResult]:
        """
        Unlike :meth:`BranchSelection.select_after_last_result`, the results of the
        second branch for the values that the first one did not conclude for.
        """
        for result in self.selector._evaluate_child_as_condition_(
            child=self.selector.right, sources=self.chain.sources
        ):
            if result.is_false:
                yield result
                continue
            for combination in result.bind_variables(
                variables=self.concluded.variables
            ):
                if not self.concluded.contains(bindings=combination.bindings):
                    yield combination


@dataclass(kw_only=True)
class NextSelection(BranchSelection[Next]):
    """
    Selects every branch.
    """

    def select_for_result(
        self, *, result: OperationResult
    ) -> Iterator[OperationResult]:
        yield result

    def select_after_last_result(self) -> Iterator[OperationResult]:
        """
        Unlike :meth:`BranchSelection.select_after_last_result`, the results of every
        branch but the first.
        """
        for branch in self.selector._operation_children_[1:]:
            yield from self.selector._evaluate_child_as_condition_(
                child=branch, sources=self.chain.sources
            )


@dataclass(kw_only=True)
class SelectedResults:
    """
    The results that one selection of a chain still has to give.
    """

    results: Iterator[OperationResult]
    """
    The results that are left.
    """

    number_of_selections: int
    """
    How many selections of the chain the results have passed.
    """

    selected_for: OperationResult | None = None
    """
    The result of the first branch they are selected for, if they are for a single one.
    """


@dataclass(kw_only=True)
class SelectorChain:
    """
    One evaluation of selectors that are the first branch of one another, which goes
    through them in turn, so that any number of rules can follow each other.
    """

    selectors: list[ConclusionSelector]
    """
    The selectors, each the first branch of the one after it.
    """

    sources: OperationResult
    """
    The result that the evaluation starts from.
    """

    @cached_property
    def branches(self) -> list[SymbolicExpression]:
        """
        The condition of the first rule and the other branches of each selector, in the
        order they were attached.
        """
        return [
            self.selectors[0]._children_[0],
            *(
                branch
                for selector in self.selectors
                for branch in selector._children_[1:]
            ),
        ]

    @cached_property
    def expressions_of_branches(self) -> list[list[SymbolicExpression]]:
        """
        Each of :attr:`branches` followed by everything it is written over.
        """
        return [[branch, *branch._descendants_] for branch in self.branches]

    @cached_property
    def ids_of_conditions_of_one_branch(self) -> set[uuid.UUID]:
        """
        The identifiers of the conditions and literals that a single branch reads, which
        no other branch has to be told of.
        """
        number_of_branches = Counter(
            expression_id
            for expressions in self.expressions_of_branches
            for expression_id in {
                expression._id_
                for expression in expressions
                if isinstance(expression, (TruthValueOperator, Comparator, Literal))
            }
        )
        return {
            expression_id
            for expression_id, number in number_of_branches.items()
            if number == 1 and expression_id not in self.sources.bindings
        }

    @cached_property
    def shared_variables(self) -> list[tuple[Variable, ...]]:
        """
        For each of :attr:`branches`, the variables in the concluded value of every
        conclusion of that branch and those before it. A query is not one of them, since
        each branch concludes from all of its rows.
        """
        shared_variables = []
        shared_so_far = None
        for expressions in self.expressions_of_branches:
            for conclusion in chain.from_iterable(
                expression._conclusions_ for expression in expressions
            ):
                variables = conclusion.variables_in_concluded_value
                variable_ids = {variable._id_ for variable in variables}
                shared_so_far = tuple(
                    variable
                    for variable in (
                        variables if shared_so_far is None else shared_so_far
                    )
                    if isinstance(variable, Variable) and variable._id_ in variable_ids
                )
            shared_variables.append(shared_so_far or ())
        return shared_variables

    def evaluate(self) -> Iterator[OperationResult]:
        """
        :return: The results of the last selector.
        """
        evaluation_context = get_evaluation_context()
        inner_selectors = self.selectors[:-1]
        for selector in inner_selectors:
            evaluation_context.on_evaluate_enter(
                expression=selector, sources=self.sources
            )
        try:
            selections = self._start_selections()
            # What is waiting last is read first.
            waiting = [
                SelectedResults(
                    results=selection.select_after_last_result(),
                    number_of_selections=number_of_selections,
                )
                for number_of_selections, selection in enumerate(selections, start=1)
            ][::-1]
            first_results = self.selectors[0]._evaluate_child_as_condition_(
                child=self.branches[0], sources=self.sources
            )
            waiting.append(
                SelectedResults(results=first_results, number_of_selections=0)
            )
            while waiting:
                selected = waiting[-1]
                result = next(selected.results, None)
                if result is None:
                    waiting.pop()
                    continue
                if selected.number_of_selections == len(selections):
                    yield self._result_of_last_selector(
                        branch_result=result,
                        earlier_results=[
                            earlier.selected_for
                            for earlier in waiting
                            if earlier.selected_for is not None
                        ],
                    )
                    continue
                selection = selections[selected.number_of_selections]
                waiting.append(
                    SelectedResults(
                        results=selection.select_for_result(result=result),
                        number_of_selections=selected.number_of_selections + 1,
                        selected_for=result,
                    )
                )
        finally:
            for selector in inner_selectors:
                evaluation_context.on_evaluate_exit(expression=selector)

    def _start_selections(self) -> list[BranchSelection]:
        """
        :return: How each selector selects in this evaluation.
        """
        selections = []
        last_branch = 0
        for selector in self.selectors:
            last_branch += len(selector._children_) - 1
            selections.append(
                selector._start_selection_(
                    chain=self, shared_variables=self.shared_variables[last_branch]
                )
            )
        return selections

    def _result_of_last_selector(
        self,
        *,
        branch_result: OperationResult,
        earlier_results: list[OperationResult],
    ) -> OperationResult:
        """
        :param branch_result: A result of the branch that all selectors selected.
        :param earlier_results: The results it was selected for, one after another.
        :return: The result of the last selector, with the truth of every condition and
            selector on the way.
        """
        bindings = {}
        for result in (*earlier_results, branch_result):
            bindings.update(result.bindings)
        for selector, result in zip(self.selectors[-2::-1], earlier_results[::-1]):
            bindings[selector._id_] = result.is_true
        return self.selectors[-1]._build_operation_result_with_truth_(
            truth=branch_result.is_true, bindings=bindings, child_result=branch_result
        )
