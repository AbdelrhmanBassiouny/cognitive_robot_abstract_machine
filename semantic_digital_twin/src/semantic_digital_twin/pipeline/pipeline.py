"""
Pipelines of steps that transform a world, one after another.
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from typing_extensions import Callable, TYPE_CHECKING

from krrood_spatial_math.spatial_types import Point3Dimensional
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.world_description.world_entity import Body

if TYPE_CHECKING:
    from semantic_digital_twin.semantic_annotations.mixins import (
        HasRootKinematicStructureEntity,
    )
    from semantic_digital_twin.world import World


@dataclass(kw_only=True)
class Step(ABC):
    """
    A Step is a transformation that takes a World as input and produces a modified World
    as output.

    Steps are intended to be used in a Pipeline, where the output World of one Step is
    passed as the input World to the next Step.
    """

    @abstractmethod
    def _apply(self, *, world: World) -> World:
        """
        Apply this step to ``world``, which is being modified.

        :return: The world after this step.
        """

    def apply(self, *, world: World) -> World:
        """
        Apply this step to ``world`` as one modification.

        :return: The world after this step.
        """
        with world.modify_world():
            return self._apply(world=world)


@dataclass(kw_only=True)
class Pipeline:
    """
    A Pipeline is a sequence of Steps that are applied to a World in order.

    Each Step takes the World as input and produces a modified World as output. The
    output World of one Step is passed as the input World to the next Step.
    """

    steps: list[Step]
    """
    The list of Steps to be applied in the Pipeline.
    """

    def apply(self, *, world: World) -> World:
        """
        Apply every step in order, each to the world the previous one returned.

        :return: The world the last step returned.
        """
        for step in self.steps:
            world = step.apply(world=world)
        return world


@dataclass(kw_only=True)
class BodyFilter(Step):
    """
    Filters bodies in the world based on a given condition.
    """

    condition: Callable[[Body], bool]

    def _apply(self, *, world: World) -> World:
        for body in world.bodies:
            if not self.condition(body):
                world.remove_kinematic_structure_entity(kinematic_structure_entity=body)
        return world


@dataclass(kw_only=True)
class CenterLocalGeometryAndPreserveWorldPose(Step):
    """
    Moves the origin of each body to the center of the bounding box of its collision
    shapes, while its shapes, collision spheres and center of mass stay where they are
    in the world.

    An example is a world parsed from an FBX file, where every body has its origin at
    (0, 0, 0).

    .. note:: The root of the world is moved too, so if it has collision shapes, all
        poses relative to it change.

    .. warning:: A body on a turning joint keeps its place only while the joint is at
        zero. The cameras and lights attached to a body are moved with its origin.
    """

    def _apply(self, *, world: World) -> World:
        for body in world.bodies_topologically_sorted:
            if not body.collision or body.collision.combined_mesh.is_empty:
                logging.warning(
                    f"Body {body.name.name} has no vertices in its collision shapes, skipping."
                )
                continue

            center = body.collision.combined_mesh.bounds.mean(axis=0)
            old_origin_T_new_origin = (
                HomogeneousTransformationMatrix3Dimensional.from_point_rotation_matrix(
                    point=Point3Dimensional(*center)
                )
            )
            new_origin_T_old_origin = old_origin_T_new_origin.inverse()
            body.update_shapes(
                visual=body.visual.copy_with_moved_shapes(
                    transformation=new_origin_T_old_origin
                ),
                collision=body.collision.copy_with_moved_shapes(
                    transformation=new_origin_T_old_origin
                ),
            )
            body.update_collision_spheres(
                collision_spheres=body.collision_spheres.copy_with_moved_shapes(
                    transformation=new_origin_T_old_origin
                )
            )
            if body.inertial is not None:
                body.update_inertial(
                    inertial=replace(
                        body.inertial,
                        center_of_mass=new_origin_T_old_origin
                        @ body.inertial.center_of_mass,
                    )
                )

            if body.parent_connection:
                connection_T_old_origin = (
                    body.parent_connection.connection_T_child_expression
                )
                body.parent_connection.update_parent_T_connection(
                    parent_T_connection=body.parent_connection.parent_T_connection_expression
                    @ connection_T_old_origin
                    @ old_origin_T_new_origin
                    @ connection_T_old_origin.inverse()
                )

            for child in world.compute_child_kinematic_structure_entities(
                kinematic_structure_entity=body
            ):
                old_origin_T_child_origin = (
                    child.parent_connection.parent_T_connection_expression
                )
                child.parent_connection.update_parent_T_connection(
                    parent_T_connection=new_origin_T_old_origin
                    @ old_origin_T_child_origin
                )
        return world


@dataclass(kw_only=True)
class BodyFactoryReplace(Step):
    """
    Replace bodies in the world that match a given condition with new structures created
    by a factory.
    """

    annotation_creator: Callable[[Body, World], HasRootKinematicStructureEntity]
    """
    A callable that takes a Body, and creates a new semantic annotation (including a new
    body) for it, and adds them to the world.
    """

    body_condition: Callable[[Body], bool] = lambda x: bool(
        re.compile(r"^dresser_\d+.*$").fullmatch(x.name.name)
    )
    """
    Condition to filter bodies that should be replaced.

    Defaults to matching bodies containing "dresser_" followed by digits in their name.
    """

    def _apply(self, *, world: World) -> World:
        filtered_bodies = [body for body in world.bodies if self.body_condition(body)]

        for body in filtered_bodies:
            semantic_annotation = self.annotation_creator(body, world)
            new_world = world.move_branch_to_new_world(
                new_root=semantic_annotation.root
            )
            parent_connection = body.parent_connection
            if parent_connection is None:
                return new_world

            for entity in world.get_kinematic_structure_entities_of_branch(root=body):
                world.remove_kinematic_structure_entity(
                    kinematic_structure_entity=entity
                )

            world.remove_kinematic_structure_entity(kinematic_structure_entity=body)

            world.merge_world(
                other=new_world,
                root_connection=parent_connection.copy_with_new_child(
                    new_child=new_world.root
                ),
            )

        return world
