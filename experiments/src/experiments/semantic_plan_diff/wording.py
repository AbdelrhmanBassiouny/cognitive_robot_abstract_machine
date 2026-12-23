"""
Puts steps, values and their differences into words.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, is_dataclass
from functools import singledispatchmethod
from itertools import islice

import numpy as np
from typing_extensions import Any

from experiments.semantic_plan_diff.plan_step import PlanStep
from experiments.semantic_plan_diff.scene import PlanScene
from krrood.entity_query_language.core.variable import (
    InstantiatedVariable,
    Literal,
    Variable,
)
from krrood.class_diagrams.attribute_introspector import DataclassOnlyIntrospector
from krrood.entity_query_language.cache_data import InstanceFilteredDomain
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.utils import camel_case_to_words
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression
from krrood.entity_query_language.verbalization.value_lexicon import value_phrase
from krrood_spatial_math.spatial_types import Pose3Dimensional
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.joint_state import JointState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.robots.robot_parts import AbstractRobotPart
from semantic_digital_twin.semantic_annotations.mixins import (
    HasRootKinematicStructureEntity,
)
from semantic_digital_twin.world_description.world_entity import (
    KinematicStructureEntity,
)

# %% the wording


@dataclass(kw_only=True)
class PlanWording:
    """
    Says steps and values of plans in as few words as tell them apart.
    """

    scene: PlanScene
    """
    What the plans are built for, which names of things can be shortened by.
    """

    most_listed_values: int = 4
    """
    How many values of a collection are listed before the others are only counted.
    """

    # %% steps

    def step_name(self, *, step: PlanStep) -> str:
        """
        :param step: A step.
        :return: What it does and to which object.
        """
        words = [self.step_type_name(step_type=step.step_type)]
        words += dict.fromkeys(
            annotation.root.name.name for annotation in self._objects_of(step=step)
        )
        return " ".join(words)

    def step_description(self, *, step: PlanStep) -> str:
        """
        :param step: A step.
        :return: What it does, with the values stated for it.
        """
        values = dict.fromkeys(self._value_descriptions(step=step))
        name = self.step_type_name(step_type=step.step_type)
        return f"{name} ({'; '.join(values)})" if values else name

    @staticmethod
    def step_type_name(*, step_type: type) -> str:
        """
        :param step_type: A kind of step.
        :return: What a step of that kind does.
        """
        return camel_case_to_words(step_type.__name__.removesuffix("Action"))

    def _value_descriptions(self, *, step: PlanStep) -> list[str]:
        """
        :param step: A step.
        :return: The values stated for it and for the steps stated for it, leaving out
            those that were not stated.
        """
        defaults = {
            attribute.public_name: attribute.field.default
            for attribute in DataclassOnlyIntrospector().discover(
                owner_cls=step.step_type
            )
        }
        own_descriptions = [
            self.describe(value)
            for name, value in step.parameters.items()
            if name not in defaults or value is not defaults[name]
        ]
        return own_descriptions + [
            description
            for inner_step in step.stated_steps
            for description in self._value_descriptions(step=inner_step)
        ]

    def _objects_of(self, *, step: PlanStep) -> list[HasRootKinematicStructureEntity]:
        """
        :param step: A step.
        :return: The things in the world, other than parts of the robot, it handles.
        """
        values = [
            value.graspable if isinstance(value, GraspCandidate) else value
            for value in step.parameters.values()
        ]
        own_objects = [
            value
            for value in values
            if isinstance(value, HasRootKinematicStructureEntity)
            and not isinstance(value, AbstractRobotPart)
        ]
        return own_objects + [
            handled_object
            for inner_step in step.stated_steps
            for handled_object in self._objects_of(step=inner_step)
        ]

    # %% values

    @singledispatchmethod
    def describe(self, value: Any) -> str:
        """
        :param value: A value stated for a step.
        :return: The value in words.
        """
        if not is_dataclass(value):
            return value_phrase(value)
        parts = [
            self.describe(vars(value)[attribute.field.name])
            for attribute in DataclassOnlyIntrospector().discover(owner_cls=type(value))
        ]
        return f"{camel_case_to_words(type(value).__name__)} {' '.join(parts)}"

    @describe.register(enum.Enum)
    @describe.register(type(None))
    def _(self, value: Any) -> str:
        return value_phrase(value)

    @describe.register
    def _(self, value: float) -> str:
        return f"{value:.3g}"

    @describe.register
    def _(self, value: AbstractRobotPart) -> str:
        robot_name = type(self.scene.robot).__name__
        return camel_case_to_words(type(value).__name__.removeprefix(robot_name))

    @describe.register
    def _(self, value: HasRootKinematicStructureEntity) -> str:
        return value.root.name.name

    @describe.register
    def _(self, value: KinematicStructureEntity) -> str:
        return value.name.name

    @describe.register
    def _(self, value: list | tuple) -> str:
        listed = [
            self.describe(element) for element in islice(value, self.most_listed_values)
        ]
        not_listed = len(value) - len(listed)
        return ", ".join(listed + ([f"{not_listed} more"] if not_listed else []))

    @describe.register
    def _(self, value: JointState) -> str:
        return self.describe(
            [
                f"{connection.name.name} {target:.3g}"
                for connection, target in value.items()
            ]
        )

    @describe.register
    def _(self, value: str) -> str:
        return value

    @describe.register
    def _(self, value: Pose3Dimensional) -> str:
        return self._describe_place(
            coordinates=self._coordinates(value), frame=value.reference_frame
        )

    @describe.register
    def _(self, value: Pose2Dimensional) -> str:
        return self.describe(value.pose)

    @describe.register
    def _(self, value: GraspCandidate) -> str:
        approach = value.grasp_pose.to_np()[:3, 0]
        if approach[2] < -0.9:
            return f"{value.graspable.root.name.name} from above"
        if approach[2] > 0.9:
            return f"{value.graspable.root.name.name} from below"
        heading = np.degrees(np.arctan2(approach[1], approach[0]))
        return f"{value.graspable.root.name.name} from the side at {heading:.0f}°"

    @describe.register
    def _(self, value: SymbolicExpression) -> str:
        return verbalize_expression(value)

    @describe.register
    def _(self, value: Literal) -> str:
        return self.describe(value._value_)

    @describe.register
    def _(self, value: Variable) -> str:
        domain = value._domain_
        if isinstance(domain, InstanceFilteredDomain):
            domain = domain.domain
        return f"any of {self.describe(domain)}"

    @describe.register
    def _(self, value: InstantiatedVariable) -> str:
        arguments = [
            f"{name.replace('_', ' ')} {self.describe(argument)}"
            for name, argument in value._child_variables_.items()
        ]
        return f"{camel_case_to_words(value._type_.__name__)} ({'; '.join(arguments)})"

    # %% differences

    def describe_difference(self, *, before: Any, after: Any) -> str:
        """
        :param before: A value.
        :param after: The value that takes its place.
        :return: What is new, instead of what.
        """
        if isinstance(before, GraspCandidate) and isinstance(after, GraspCandidate):
            return self._describe_grasp_difference(before=before, after=after)
        if isinstance(before, Pose2Dimensional) and isinstance(after, Pose2Dimensional):
            before, after = before.pose, after.pose
        if (
            isinstance(before, Pose3Dimensional)
            and isinstance(after, Pose3Dimensional)
            and before.reference_frame is after.reference_frame
        ):
            return self._describe_pose_difference(before=before, after=after)
        return f"{self.describe(after)} instead of {self.describe(before)}"

    def _describe_grasp_difference(
        self, *, before: GraspCandidate, after: GraspCandidate
    ) -> str:
        """
        :param before: A grasp.
        :param after: The grasp that takes its place.
        :return: The new side the object is taken from, or the new place if it is taken
            from the same side.
        """
        if self.describe(before) != self.describe(after):
            return f"{self.describe(after)} instead of {self.describe(before)}"
        return self._describe_pose_difference(
            before=before.grasp_pose, after=after.grasp_pose
        )

    def _describe_pose_difference(
        self, *, before: Pose3Dimensional, after: Pose3Dimensional
    ) -> str:
        """
        :param before: A pose.
        :param after: The pose in the same frame that takes its place.
        :return: The coordinates that differ.
        """
        coordinates_before = self._coordinates(before)
        return ", ".join(
            f"{name} {value:.3g} instead of {coordinates_before[name]:.3g}"
            for name, value in self._coordinates(after).items()
            if not np.isclose(value, coordinates_before[name], atol=1e-4)
        )

    def _describe_place(
        self,
        *,
        coordinates: dict[str, float],
        frame: KinematicStructureEntity | None,
    ) -> str:
        """
        :param coordinates: The coordinates of a pose by name.
        :param frame: The frame they are relative to.
        :return: The coordinates that are not zero, and the frame unless it is the world.
        """
        words = [
            f"{name} {value:.3g}"
            for name, value in coordinates.items()
            if not np.isclose(value, 0.0, atol=1e-4)
        ]
        if frame is not None and frame is not self.scene.world.root:
            words.append(f"at {frame.name.name}")
        return " ".join(words) or "origin"

    @staticmethod
    def _coordinates(pose: Pose3Dimensional) -> dict[str, float]:
        """
        :param pose: A pose.
        :return: Its position in meters and its orientation in radians, by name.
        """
        return {
            "x": float(pose.x),
            "y": float(pose.y),
            "z": float(pose.z),
            "roll": float(pose.roll),
            "pitch": float(pose.pitch),
            "yaw": float(pose.yaw),
        }
