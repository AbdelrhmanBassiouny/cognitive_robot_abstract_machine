"""
A PR2 with a milk carton and a bowl in front of it, which every plan of the experiment
is about, built without ROS and without a simulator.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from typing_extensions import Self

import semantic_digital_twin
from coraplex.plans.context_extensions import RobotAccess, StatementGrounding
from cramph.context import StatechartContext
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.adapters.mjcf import MJCFParser
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.semantic_annotations.semantic_annotations import Bowl, Milk
from semantic_digital_twin.specifications.kinematic_structure_entities import (
    BodySpecification,
)
from semantic_digital_twin.specifications.semantic_annotations import (
    SemanticAnnotationWithRootSpecification,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import (
    FixedConnection,
    OmniDrive,
)
from semantic_digital_twin.world_description.geometry import Box, Scale
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body

# %% the scene


@dataclass(kw_only=True)
class PlanScene:
    """
    What a plan of the experiment is built for: a world with one robot and two objects.
    """

    world: World
    """
    The world the robot and the objects are in.
    """

    robot: PR2
    """
    The robot that carries out the plan.
    """

    milk: Milk
    """
    The milk carton standing in front of the robot.
    """

    bowl: Bowl
    """
    The bowl standing next to the milk carton.
    """

    @property
    def context(self) -> StatechartContext:
        """
        A new context for one plan carried out by the robot in this scene.
        """
        return StatechartContext.with_extensions(
            world=self.world,
            extensions=[RobotAccess(robot=self.robot), StatementGrounding()],
        )

    @classmethod
    def create_with_objects_on_a_counter(cls, *, milk_yaw: float = 0.0) -> Self:
        """
        :param milk_yaw: How far the milk is turned about its upright axis, in radians.
        :return: The scene with both objects standing within reach of the robot.
        """
        world = MJCFParser(
            file_path=str(
                Path(str(files(semantic_digital_twin))).parent.parent
                / "resources"
                / "mjcf"
                / "pr2_kinematic_tree.xml"
            )
        ).create_world()
        cls._complete_robot_description(world=world)
        robot = PR2.from_world(world=world)
        milk_specification = SemanticAnnotationWithRootSpecification(
            name="milk",
            semantic_annotation_type=Milk,
            root_specification=BodySpecification.box(
                name="milk", scale=Scale(x=0.06, y=0.06, z=0.2)
            ),
        )
        milk_specification.spawn(
            world=world,
            parent=None,
            parent_T_self=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=0.7, y=0.2, z=0.9, yaw=milk_yaw
            ),
        )
        bowl_specification = SemanticAnnotationWithRootSpecification(
            name="bowl",
            semantic_annotation_type=Bowl,
            root_specification=BodySpecification.box(
                name="bowl", scale=Scale(x=0.07, y=0.07, z=0.05)
            ),
        )
        bowl_specification.spawn(
            world=world,
            parent=None,
            parent_T_self=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=0.7, y=-0.2, z=0.85
            ),
        )
        [milk] = world.get_semantic_annotations_by_type(semantic_annotation_type=Milk)
        [bowl] = world.get_semantic_annotations_by_type(semantic_annotation_type=Bowl)
        return cls(world=world, robot=robot, milk=milk, bowl=bowl)

    @staticmethod
    def _complete_robot_description(*, world: World) -> None:
        """
        Add what the PR2 annotation needs and its MJCF file leaves out: the links its
        collision configuration names, a drivable base and shapes for the finger tips.

        :param world: The world holding nothing but the PR2.
        """
        with world.modify_world():
            for link_name in (
                "head_mount_kinect2_link",
                "l_torso_lift_side_item_profile_link",
                "m_torso_lift_side_item_profile_link",
                "r_torso_lift_side_item_profile_link",
                "t_torso_lift_side_item_profile_link",
            ):
                world.add_connection(
                    connection=FixedConnection(
                        parent=world.get_body_by_name(name="torso_lift_link"),
                        child=Body(name=PrefixedName(name=link_name)),
                    )
                )
        with world.modify_world():
            base = world.get_body_by_name(name="base_footprint")
            world.remove_connection(connection=base.parent_connection)
            world.add_connection(
                connection=OmniDrive.create_with_dofs(
                    parent=world.root, child=base, world=world
                )
            )
            for finger_name in (
                "l_gripper_l_finger_tip_link",
                "l_gripper_r_finger_tip_link",
                "r_gripper_l_finger_tip_link",
                "r_gripper_r_finger_tip_link",
            ):
                finger = world.get_body_by_name(name=finger_name)
                finger.collision = ShapeCollection(
                    shapes=[
                        Box(
                            scale=Scale(x=0.02, y=0.01, z=0.02),
                            origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                                reference_frame=finger
                            ),
                        )
                    ],
                    reference_frame=finger,
                )
