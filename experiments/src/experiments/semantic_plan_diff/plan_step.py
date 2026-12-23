"""
One reading of the steps of a plan, whether they are nodes or descriptions of nodes that
leave values open.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from functools import singledispatchmethod

from typing_extensions import Any, Self

from coraplex.robot_plans.actions.base import Action
from cramph.composites import (
    ControlStructureNode,
    Parallel,
    Sequence,
    StatementNode,
)
from cramph.node import CompositeNode, StatechartNode
from krrood.class_diagrams.attribute_introspector import DataclassOnlyIntrospector
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.query.match import Match

# %% a step


@dataclass(kw_only=True, eq=False)
class PlanStep:
    """
    A step of a plan with what its author stated about it.
    """

    step_type: type[StatechartNode]
    """
    What kind of step this is.
    """

    parameters: dict[str, Any]
    """
    The values stated for the step, by the name of the parameter, without the steps
    among them.
    """

    stated_steps: list[PlanStep]
    """
    The steps stated for this one, such as those of a sequence or the one that is tried
    again.
    """

    conditions: list[SymbolicExpression]
    """
    What restricts the values the step leaves open.
    """

    node: StatechartNode | None
    """
    The node of the step, or ``None`` if it is only created once the plan runs.
    """

    @classmethod
    def from_step(cls, *, step: StatechartNode | Match) -> Self:
        """
        :param step: A node of a plan, or the description of one.
        :return: The reading of it.
        """
        if isinstance(step, StatementNode):
            return cls.from_step(step=step.statement)
        if isinstance(step, Match):
            return cls._from_stated_values(
                step_type=step._type_,
                values=step._kwargs_,
                conditions=step._where_conditions_,
                node=None,
            )
        return cls._from_stated_values(
            step_type=type(step),
            values=cls._values_given_to(step),
            conditions=[],
            node=step,
        )

    @classmethod
    def _from_stated_values(
        cls,
        *,
        step_type: type[StatechartNode],
        values: dict[str, Any],
        conditions: list[SymbolicExpression],
        node: StatechartNode | None,
    ) -> Self:
        """
        :param step_type: See :attr:`step_type`.
        :param values: Everything stated for the step, steps included.
        :param conditions: See :attr:`conditions`.
        :param node: See :attr:`node`.
        :return: The reading of the step.
        """
        steps_by_parameter = {
            name: cls._steps_in(value=value) for name, value in values.items()
        }
        return cls(
            step_type=step_type,
            parameters={
                name: value
                for name, value in values.items()
                if not steps_by_parameter[name]
            },
            stated_steps=[
                cls.from_step(step=step)
                for steps in steps_by_parameter.values()
                for step in steps
            ],
            conditions=conditions,
            node=node,
        )

    @singledispatchmethod
    @staticmethod
    def _values_given_to(node: StatechartNode) -> dict[str, Any]:
        """
        :param node: A node of a plan.
        :return: The values its author can state for it, by name, leaving out those every
            node has, such as its name.
        """
        generic_names = {node_field.name for node_field in fields(StatechartNode)}
        return {
            attribute.public_name: vars(node)[attribute.field.name]
            for attribute in DataclassOnlyIntrospector().discover(owner_cls=type(node))
            if attribute.field.init and attribute.field.name not in generic_names
        }

    @_values_given_to.register
    @staticmethod
    def _(node: Action) -> dict[str, Any]:
        return node.designator_parameter

    @staticmethod
    def _steps_in(*, value: Any) -> list[StatechartNode | Match]:
        """
        :param value: The value of a parameter.
        :return: The steps it is or consists of.
        """
        candidates = value if isinstance(value, list) else [value]
        return [
            candidate
            for candidate in candidates
            if isinstance(candidate, StatechartNode)
            or (
                isinstance(candidate, Match)
                and issubclass(candidate._type_, StatechartNode)
            )
        ]

    # %% what the step is made of

    @property
    def is_only_a_grouping(self) -> bool:
        """
        Whether running the steps stated for this one, one after another, does the same:

        a plain sequence, or steps side by side of which there is only one.
        """
        return self.step_type is Sequence or (
            self.step_type is Parallel and len(self.stated_steps) == 1
        )

    @property
    def runs_its_steps_in_turn(self) -> bool:
        """
        Whether the step does nothing but its own steps, one after another.
        """
        return issubclass(self.step_type, Sequence)

    @property
    def steps_inside(self) -> list[PlanStep]:
        """
        The steps this one consists of: those it is expanded into if it runs them one
        after another and is expanded, otherwise those stated for it.
        """
        if self.runs_its_steps_in_turn and isinstance(self.node, ControlStructureNode):
            return [PlanStep.from_step(step=node) for node in self.node.nodes]
        return self.stated_steps

    @property
    def expanded_nodes(self) -> list[StatechartNode]:
        """
        The nodes the node of this step is expanded into, none if there is no node yet.
        """
        return self.node.children if isinstance(self.node, CompositeNode) else []

    @property
    def is_fully_decided(self) -> bool:
        """
        Whether everything the step does is already there before the plan runs.
        """
        return self.node is not None and not any(
            isinstance(node, StatementNode)
            for node in (self.node, *self.node.descendants)
        )

    def ungrouped(self) -> list[PlanStep]:
        """
        :return: This step, or the steps it only groups.
        """
        if not self.is_only_a_grouping:
            return [self]
        return [
            inner_step for step in self.steps_inside for inner_step in step.ungrouped()
        ]
