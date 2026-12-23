"""
Whether two values given to steps of a plan mean the same, and where they differ if not.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass, is_dataclass
from functools import singledispatchmethod

import numpy as np
from typing_extensions import Any

from cramph.context import StatechartContext
from krrood.class_diagrams.attribute_introspector import DataclassOnlyIntrospector
from krrood.entity_query_language.cache_data import InstanceFilteredDomain
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.mapped_variable import Attribute
from krrood.entity_query_language.core.variable import (
    InstantiatedVariable,
    Literal,
    Variable,
)
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.entity_query_language.query.match import Match
from krrood_spatial_math.spatial_types import Pose3Dimensional
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.joint_state import JointState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.world_description.world_entity import WorldEntity

# %% where two values differ


@dataclass(kw_only=True)
class ValueDifference:
    """
    The innermost place at which two values differ.
    """

    path: list[str]
    """
    The names leading from the compared values to the place, outermost first.
    """

    before: Any
    """
    What the first value has there.
    """

    after: Any
    """
    What the second value has there.
    """


# %% the comparison


@dataclass(kw_only=True)
class ValueComparison:
    """
    Compares two values by what they mean to the robot: poses by where they are, things
    in the world by which thing they are, open choices by what can be chosen.
    """

    distance_tolerance: float = 0.0005
    """
    How far apart two positions may be to count as the same, in meters: a tenth of the
    distance at which a pick-up counts as having reached its goal.
    """

    angle_tolerance: float = 0.002
    """
    How far apart two orientations may be to count as the same, in radians: a tenth of
    the angle at which a pick-up counts as having reached its goal.
    """

    def are_equal(self, *, before: Any, after: Any) -> bool:
        """
        :param before: A value.
        :param after: Another value.
        :return: Whether both mean the same.
        """
        return not self.differences(before=before, after=after)

    def differences(self, *, before: Any, after: Any) -> list[ValueDifference]:
        """
        :param before: A value.
        :param after: Another value.
        :return: The innermost places at which they differ, none if they mean the same.
        """
        if before is after:
            return []
        parts_before, parts_after = self._parts_of(before), self._parts_of(after)
        have_the_same_parts = (
            type(before) is type(after)
            and parts_before is not None
            and parts_before.keys() == parts_after.keys()
        )
        if not have_the_same_parts:
            if self._is_the_same_leaf(before, after):
                return []
            return [ValueDifference(path=[], before=before, after=after)]
        return [
            ValueDifference(
                path=[name, *difference.path],
                before=difference.before,
                after=difference.after,
            )
            for name in parts_before
            for difference in self.differences(
                before=parts_before[name], after=parts_after[name]
            )
        ]

    @singledispatchmethod
    def _is_the_same_leaf(self, before: Any, after: Any) -> bool:
        """
        :param before: A value without parts, or with other parts than the second one.
        :param after: The second value.
        :return: Whether both mean the same.
        """
        return type(before) is type(after) and bool(before == after)

    @_is_the_same_leaf.register
    def _(self, before: float | int, after: Any) -> bool:
        return isinstance(after, float | int) and bool(np.isclose(before, after))

    @_is_the_same_leaf.register
    def _(self, before: WorldEntity, after: Any) -> bool:
        # An open choice answers every comparison with a condition, which counts as true.
        return isinstance(after, WorldEntity) and before == after

    @_is_the_same_leaf.register
    def _(self, before: StatechartContext, after: Any) -> bool:
        return isinstance(after, StatechartContext) and before.world is after.world

    @_is_the_same_leaf.register
    def _(self, before: Pose3Dimensional, after: Any) -> bool:
        return isinstance(after, Pose3Dimensional) and self._is_the_same_place(
            before=before, after=after
        )

    @_is_the_same_leaf.register
    def _(self, before: Pose2Dimensional, after: Any) -> bool:
        return isinstance(after, Pose2Dimensional) and self._is_the_same_place(
            before=before.pose, after=after.pose
        )

    @_is_the_same_leaf.register
    def _(self, before: GraspCandidate, after: Any) -> bool:
        return (
            isinstance(after, GraspCandidate)
            and before.graspable == after.graspable
            and self.are_equal(before=before.grasp_pose, after=after.grasp_pose)
        )

    def _is_the_same_place(
        self, *, before: Pose3Dimensional, after: Pose3Dimensional
    ) -> bool:
        """
        :param before: A pose.
        :param after: Another pose.
        :return: Whether both are relative to the same frame and closer than the
            tolerances. A pose that is only known once the plan runs is the same as no
            other.
        """
        if (
            before.reference_frame is not after.reference_frame
            or before.free_variables()
            or after.free_variables()
        ):
            return False
        offset = np.linalg.inv(before.to_np()) @ after.to_np()
        turn = np.arccos(np.clip((np.trace(offset[:3, :3]) - 1) / 2, -1.0, 1.0))
        return bool(
            np.linalg.norm(offset[:3, 3]) <= self.distance_tolerance
            and turn <= self.angle_tolerance
        )

    @singledispatchmethod
    def _parts_of(self, value: Any) -> dict[str, Any] | None:
        """
        :param value: A value.
        :return: What the value consists of, by name, or ``None`` if it is compared as a
            whole.
        """
        if not is_dataclass(value):
            return None
        return {
            attribute.public_name: vars(value)[attribute.field.name]
            for attribute in DataclassOnlyIntrospector().discover(owner_cls=type(value))
        }

    @_parts_of.register(WorldEntity | StatechartContext)
    @_parts_of.register(Pose3Dimensional | Pose2Dimensional | GraspCandidate)
    def _(self, value: Any) -> None:
        return None

    @_parts_of.register
    def _(self, value: list | tuple) -> dict[str, Any]:
        return {str(position): element for position, element in enumerate(value)}

    @_parts_of.register
    def _(self, value: dict) -> dict[Any, Any]:
        return dict(value)

    @_parts_of.register
    def _(self, value: JointState) -> dict[str, Any]:
        return {str(connection.name): target for connection, target in value.items()}

    @_parts_of.register
    def _(self, value: Match) -> dict[str, Any]:
        return {**value._kwargs_, "conditions": value._where_conditions_}

    @_parts_of.register
    def _(self, value: Variable) -> dict[str, Any]:
        domain = value._domain_
        return {
            "choice": domain.domain
            if isinstance(domain, InstanceFilteredDomain)
            else domain
        }

    @_parts_of.register
    def _(self, value: Literal) -> dict[str, Any]:
        return {"value": value._value_}

    @_parts_of.register
    def _(self, value: InstantiatedVariable) -> dict[str, Any]:
        arguments = {
            name: argument._value_ if isinstance(argument, Literal) else argument
            for name, argument in value._child_variables_.items()
        }
        return {"type": value._type_, **arguments}

    @_parts_of.register
    def _(self, value: Attribute) -> dict[str, Any]:
        return {"attribute": value._attribute_name_, "owner": value._child_}

    @_parts_of.register
    def _(self, value: SymbolicExpression) -> dict[str, Any]:
        return dict(enumerate(value._children_))

    @_parts_of.register
    def _(self, value: Comparator) -> dict[str, Any]:
        mirrored_operation = {
            operator.gt: operator.lt,
            operator.ge: operator.le,
        }.get(value.operation)
        if mirrored_operation is None:
            return {
                "operation": value.operation,
                "left": value.left,
                "right": value.right,
            }
        return {
            "operation": mirrored_operation,
            "left": value.right,
            "right": value.left,
        }
