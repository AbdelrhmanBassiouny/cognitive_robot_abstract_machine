"""
A PR2 made of boxes, a milk carton and the things standing around them, built without
ROS and without a simulator.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum
from importlib.resources import files
from pathlib import Path

from typing_extensions import Self

import semantic_digital_twin
from coraplex.plans.context_extensions import RobotAccess, StatementGrounding
from cramph.context import StatechartContext
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.adapters.mjcf import MJCFParser
from semantic_digital_twin.datastructures.definitions import StaticJointState
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.semantic_annotations.semantic_annotations import Milk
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

# %% what the scene is made of


@dataclass(frozen=True, kw_only=True)
class PlacedBox:
    """
    A box and where its middle is.
    """

    scale: Scale
    """
    The extents of the box, in meters.
    """

    x: float = 0.0
    """
    Where its middle is along the x-axis, in meters.
    """

    y: float = 0.0
    """
    Where its middle is along the y-axis, in meters.
    """

    z: float = 0.0
    """
    Where its middle is along the z-axis, in meters.
    """

    @property
    def transform(self) -> HomogeneousTransformationMatrix3Dimensional:
        """
        The placement as a transform.
        """
        return HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=self.x, y=self.y, z=self.z
        )


@dataclass(frozen=True, kw_only=True)
class Surrounding:
    """
    A thing that stands in the world and does not move, made of boxes.
    """

    name: str
    """
    What the thing is called.
    """

    boxes: tuple[PlacedBox, ...]
    """
    The boxes it is made of, placed in the world.
    """


class RobotPartBox(Enum):
    """
    The boxes standing in for the shapes the PR2's MJCF file leaves out, each in the
    frame of the links that carry it.
    """

    BASE = ("base_link",), PlacedBox(scale=Scale(x=0.66, y=0.66, z=0.25), z=0.12)
    TORSO = (
        ("torso_lift_link",),
        PlacedBox(scale=Scale(x=0.25, y=0.45, z=0.5), x=-0.12, z=-0.15),
    )
    UPPER_ARM = (
        ("l_upper_arm_link", "r_upper_arm_link"),
        PlacedBox(scale=Scale(x=0.4, y=0.12, z=0.12), x=0.2),
    )
    FOREARM = (
        ("l_forearm_link", "r_forearm_link"),
        PlacedBox(scale=Scale(x=0.32, y=0.1, z=0.1), x=0.16),
    )
    PALM = (
        ("l_gripper_palm_link", "r_gripper_palm_link"),
        PlacedBox(scale=Scale(x=0.07, y=0.1, z=0.05), x=0.035),
    )
    FINGER_TIP = (
        (
            "l_gripper_l_finger_tip_link",
            "l_gripper_r_finger_tip_link",
            "r_gripper_l_finger_tip_link",
            "r_gripper_r_finger_tip_link",
        ),
        PlacedBox(scale=Scale(x=0.02, y=0.01, z=0.02)),
    )

    def __init__(self, link_names: tuple[str, ...], box: PlacedBox) -> None:
        """
        :param link_names: The links that carry the box.
        :param box: The box, placed in the frame of each link.
        """
        self.link_names = link_names
        self.box = box


class MissingLink(StrEnum):
    """
    The links the collision configuration of the PR2 names and its MJCF file lacks.
    """

    HEAD_MOUNT = "head_mount_kinect2_link"
    LEFT_TORSO_PROFILE = "l_torso_lift_side_item_profile_link"
    MIDDLE_TORSO_PROFILE = "m_torso_lift_side_item_profile_link"
    RIGHT_TORSO_PROFILE = "r_torso_lift_side_item_profile_link"
    TOP_TORSO_PROFILE = "t_torso_lift_side_item_profile_link"


# %% the scene


@dataclass(kw_only=True)
class IntentScene:
    """
    What a plan of the experiment is built for: a world with one robot, one milk carton
    and the things around them.
    """

    world: World
    """
    The world everything is in.
    """

    robot: PR2
    """
    The robot that carries out the plan.
    """

    milk: Milk
    """
    The milk carton the plan is about.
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

    @property
    def milk_pose(self) -> Pose3Dimensional:
        """
        Where the milk stands now, in the world.
        """
        return self.milk.root.global_pose

    @classmethod
    def create(
        cls,
        *,
        milk: PlacedBox,
        surroundings: list[Surrounding],
        start_x: float = 0.0,
        start_y: float = 0.0,
        start_yaw: float = 0.0,
        arms_parked: bool = True,
    ) -> Self:
        """
        :param milk: The size of the milk and where it stands.
        :param surroundings: What else stands in the world.
        :param start_x: Where the robot starts along the x-axis, in meters.
        :param start_y: Where the robot starts along the y-axis, in meters.
        :param start_yaw: The way the robot faces at the start, in radians.
        :param arms_parked: Whether the arms start folded instead of stretched out.
        :return: The scene.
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
        SemanticAnnotationWithRootSpecification(
            name="milk",
            semantic_annotation_type=Milk,
            root_specification=BodySpecification.box(name="milk", scale=milk.scale),
        ).spawn(world=world, parent=None, parent_T_self=milk.transform)
        with world.modify_world():
            for surrounding in surroundings:
                world.add_connection(
                    connection=FixedConnection(
                        parent=world.root,
                        child=cls._create_body(
                            name=surrounding.name, boxes=surrounding.boxes
                        ),
                    )
                )
        robot.root.parent_connection.origin = Pose2Dimensional.from_xy_yaw(
            x=start_x, y=start_y, yaw=start_yaw, reference_frame=world.root
        ).pose.to_coordinate_change()
        if arms_parked:
            for arm in robot.all_arms:
                arm.get_joint_state_by_type(state_type=StaticJointState.PARK).apply_to(
                    world=world
                )
        [milk_annotation] = world.get_semantic_annotations_by_type(
            semantic_annotation_type=Milk
        )
        return cls(world=world, robot=robot, milk=milk_annotation)

    @staticmethod
    def _create_body(*, name: str, boxes: tuple[PlacedBox, ...]) -> Body:
        """
        :param name: The name of the body.
        :param boxes: The boxes it consists of, placed in its frame.
        :return: A body of no world.
        """
        body = Body(name=PrefixedName(name=name))
        body.collision = ShapeCollection(
            shapes=[
                Box(
                    scale=box.scale,
                    origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        x=box.x, y=box.y, z=box.z, reference_frame=body
                    ),
                )
                for box in boxes
            ],
            reference_frame=body,
        )
        return body

    @staticmethod
    def _complete_robot_description(*, world: World) -> None:
        """
        Add what the PR2 annotation needs and its MJCF file leaves out: the links its
        collision configuration names, a drivable base and shapes for its links.

        :param world: The world holding nothing but the PR2.
        """
        with world.modify_world():
            for link_name in MissingLink:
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
            for part in RobotPartBox:
                for link_name in part.link_names:
                    link = world.get_body_by_name(name=link_name)
                    link.collision = ShapeCollection(
                        shapes=[
                            Box(
                                scale=part.box.scale,
                                origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                                    x=part.box.x,
                                    y=part.box.y,
                                    z=part.box.z,
                                    reference_frame=link,
                                ),
                            )
                        ],
                        reference_frame=link,
                    )
