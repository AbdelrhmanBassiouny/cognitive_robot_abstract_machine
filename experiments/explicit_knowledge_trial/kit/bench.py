"""
Runs a robot plan in the simulated apartment and prints a trace of the run.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from coraplex.plans.context_extensions import RobotAccess, StatementGrounding
from coraplex.plans.executors import KinematicallySimulatedPlanExecutor, PlanOutcome
from coraplex.plans.plan_transformation import PlanRewriting, PlanTransformation
from cramph.context import ContextExtension, StatechartContext
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from semantic_digital_twin.adapters.mesh import STLParser
from semantic_digital_twin.adapters.urdf import URDFParser
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.robots.robot_parts import AbstractRobot, Arm
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Drawer,
    Floor,
    Handle,
    Milk,
    SemanticEnvironmentAnnotation,
    Spoon,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import (
    Connection6DoF,
    FixedConnection,
)
from semantic_digital_twin.world_description.geometry import Scale
from semantic_digital_twin.world_description.world_entity import Body

# %% the world


@dataclass(kw_only=True)
class ApartmentBuilder:
    """
    Builds the apartment with a milk carton and a cereal box on the counter and a spoon
    in a drawer, and puts a robot into it.
    """

    robot_type: type[AbstractRobot]
    """
    The robot to put into the apartment.
    """

    def build(self) -> World:
        """
        :return: The apartment with the robot standing at x 1.5, y 2.
        """
        world = self._furnished_apartment()
        world.merge_world_at_pose(
            other=self._robot_world(),
            pose=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(x=1.5, y=2),
        )
        return world

    def _robot_world(self) -> World:
        """
        :return: The robot alone, on a drive below the frames ``map`` and
            ``odom_combined``.
        """
        world = URDFParser.from_file(
            file_path=self.robot_type.get_ros_file_path(),
            use_visual_as_collision_backup=self.robot_type.uses_visual_as_collision_backup,
        ).create_world()
        self.robot_type.from_world(world=world)
        [robot] = world.get_semantic_annotations_by_type(
            semantic_annotation_type=self.robot_type
        )
        with world.modify_world():
            robot_root = world.root
            map_body = Body(name=PrefixedName(name="map"))
            odometry_body = Body(name=PrefixedName(name="odom_combined"))
            world.add_connection(
                connection=Connection6DoF.create_with_dofs(
                    world=world, parent=map_body, child=odometry_body
                )
            )
            drive = robot.mobile_base.get_drive_connection_type().create_with_dofs(
                world=world, parent=odometry_body, child=robot_root
            )
            world.add_connection(connection=drive)
            world.set_dofs_has_hardware_interface(dofs=drive.active_dofs, value=True)
        return world

    @staticmethod
    def _furnished_apartment() -> World:
        """
        :return: The apartment without a robot.
        """
        world = URDFParser.from_file(
            file_path="package://iai_apartment/urdf/apartment.urdf"
        ).create_world()
        for object_name, y in (("milk", 2.0), ("breakfast_cereal", 2.5)):
            world.merge_world_at_pose(
                other=STLParser(
                    file_path=f"package://iai_objects/objects/{object_name}.stl"
                ).create_world(),
                pose=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=2.37, y=y, z=1.05, reference_frame=world.root
                ),
            )
        spoon_world = STLParser(
            file_path="package://iai_objects/objects/spoon.stl"
        ).create_world()
        world.merge_world(
            other=spoon_world,
            root_connection=FixedConnection(
                parent=world.get_body_by_name(name="cabinet10_drawer_top"),
                child=spoon_world.root,
                parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=-0.05, y=-0.05, z=-0.02
                ),
            ),
        )
        with world.modify_world():
            footprint = (
                SemanticEnvironmentAnnotation(root=world.root, _world=world)
                .bounding_box_collection_at_origin(
                    origin=HomogeneousTransformationMatrix3Dimensional(
                        reference_frame=world.root
                    )
                )
                .bounding_box()
            )
            Floor.create_with_new_body_in_world(
                name="apartment_floor",
                world=world,
                scale=Scale(x=footprint.depth, y=footprint.width, z=0.01),
                world_root_T_self=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=float(footprint.center.x),
                    y=float(footprint.center.y),
                    z=-0.005,
                    reference_frame=world.root,
                ),
            )
            world.add_semantic_annotations(
                semantic_annotations=[
                    Milk(root=world.get_body_by_name(name="milk.stl")),
                    Spoon(root=world.get_body_by_name(name="spoon.stl")),
                ]
            )
            for drawer, handle in (
                ("cabinet10_drawer_top", "handle_cab10_t"),
                ("cabinet10_drawer_middle", "handle_cab10_m"),
            ):
                world.add_semantic_annotation_recursively(
                    semantic_annotation=Drawer(
                        root=world.get_body_by_name(name=drawer),
                        handle=Handle(root=world.get_body_by_name(name=handle)),
                    )
                )
        return world


# %% running a plan


@dataclass(kw_only=True)
class Bench:
    """
    One robot in the apartment, the plan it runs there and what is watched meanwhile.
    """

    robot_type: type[AbstractRobot]
    """
    The robot that runs the plan.
    """

    collision_avoidance: bool = False
    """
    Whether the robot keeps away from its surroundings.
    """

    plan_transformations: list[PlanTransformation] = field(default_factory=list)
    """
    The transformations the plan brings along.
    """

    watched_bodies: list[str] = field(default_factory=list)
    """
    The names of further bodies whose poses the trace shows.
    """

    watched_joints: list[str] = field(default_factory=list)
    """
    The names of further joints whose positions the trace shows.
    """

    world: World = field(init=False)
    """
    The world the plan runs in.
    """

    robot: AbstractRobot = field(init=False)
    """
    The robot in :attr:`world`.
    """

    base_track: list[np.ndarray] = field(default_factory=list, init=False)
    """
    The pose matrix of the base after every tick.
    """

    lines: list[str] = field(default_factory=list, init=False)
    """
    The trace printed so far.
    """

    executor: KinematicallySimulatedPlanExecutor = field(init=False)
    """
    The executor of the plan that ran last.
    """

    def __post_init__(self) -> None:
        self.world = ApartmentBuilder(robot_type=self.robot_type).build()
        [self.robot] = self.world.get_semantic_annotations_by_type(
            semantic_annotation_type=self.robot_type
        )

    # %% what plans need

    @property
    def extensions(self) -> list[ContextExtension]:
        """
        :return: What a plan of the robot reads from its context.
        """
        return [RobotAccess(robot=self.robot), StatementGrounding(sampling_seed=69)]

    @property
    def context(self) -> StatechartContext:
        """
        :return: A new context for building parts of a plan before it runs.
        """
        return StatechartContext.with_extensions(
            world=self.world, extensions=self.extensions
        )

    @property
    def arm(self) -> Arm:
        """
        :return: The left arm of the robot, or its only one.
        """
        return self.robot.get_left_arm_if_specified() or self.robot.all_arms[0]

    def handle(self, *, body_name: str) -> Handle:
        """
        :return: The handle annotation of the named body.
        """
        return next(
            handle
            for handle in self.world.get_semantic_annotations_by_type(
                semantic_annotation_type=Handle
            )
            if handle.root.name.name == body_name
        )

    def heading(self, *, stand: tuple[float, float], target: str) -> Pose3Dimensional:
        """
        :return: A pose at `stand` whose x-axis points at the body named `target`.
        """
        towards = self.position(body_name=target)
        return Pose3Dimensional.from_xyz_rpy(
            x=stand[0],
            y=stand[1],
            yaw=float(np.arctan2(towards[1] - stand[1], towards[0] - stand[0])),
            reference_frame=self.world.root,
        )

    def put_robot(self, *, stand: tuple[float, float], target: str) -> None:
        """
        Puts the robot at `stand` with its front towards the body named `target`.
        """
        self.robot.root.parent_connection.origin = self.robot.mobile_base.pose_facing(
            heading=self.heading(stand=stand, target=target)
        ).to_coordinate_change()
        self.world.notify_state_change()

    def put_body(self, *, body_name: str, x: float, y: float, z: float) -> None:
        """
        Puts the named body at a position in the world, upright.
        """
        body = self.world.get_body_by_name(name=body_name)
        body.parent_connection.origin = (
            HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=x, y=y, z=z, reference_frame=self.world.root
            )
        )
        self.world.notify_state_change()

    def position(self, *, body_name: str) -> np.ndarray:
        """
        :return: Where the named body is in the world, in metres.
        """
        return self.world.get_body_by_name(name=body_name).global_pose.to_np()[:3, 3]

    # %% running and tracing

    def run(self, *, plan: StatechartNode) -> PlanOutcome:
        """
        Runs `plan` and prints which nodes ran when, and where things were meanwhile.
        """
        self.executor = KinematicallySimulatedPlanExecutor(
            context=StatechartContext.with_extensions(
                world=self.world,
                extensions=[
                    *self.extensions,
                    PlanRewriting(transformations=self.plan_transformations),
                ],
            ),
            collision_avoidance=self.collision_avoidance,
        )
        statechart = Statechart(context=self.executor.context)
        statechart.add_node(node=plan)
        self.executor.compile(statechart=statechart)
        self.say(f"robot: {self.robot_type.__name__}")
        self.say("before: " + self.state_text())
        self.watch()
        outcome = self.executor.attempt()
        self.say(
            f"plan: {'SUCCEEDED' if outcome.succeeded else 'FAILED'}"
            f" after {float(self.executor.time):.2f} s simulated"
        )
        if outcome.failure is not None:
            self.say(f"failure: {type(outcome.failure).__name__}: {outcome.failure}")
        self.say("after: " + self.state_text())
        return outcome

    def say(self, line: str, /) -> None:
        """
        Prints a line of the trace and keeps it.
        """
        self.lines.append(line)
        print(line, flush=True)

    def state_text(self) -> str:
        """
        :return: Where the base, the tool frame and everything watched are now.
        """
        parts = [
            self.pose_text(label="base", matrix=self.robot.root.global_pose.to_np()),
            self.pose_text(
                label="tool",
                matrix=self.arm.end_effector.tool_frame.global_pose.to_np(),
            ),
        ]
        for body_name in self.watched_bodies:
            body = self.world.get_body_by_name(name=body_name)
            parts.append(
                self.pose_text(label=body_name, matrix=body.global_pose.to_np())
            )
        for joint_name in self.watched_joints:
            joint = self.world.get_connection_by_name(name=joint_name)
            parts.append(f"{joint_name}={float(joint.position):.3f}")
        return "; ".join(parts)

    @staticmethod
    def pose_text(*, label: str, matrix: np.ndarray) -> str:
        """
        :return: A position in metres and roll, pitch and yaw in degrees.
        """
        yaw = np.arctan2(matrix[1, 0], matrix[0, 0])
        pitch = np.arcsin(np.clip(-matrix[2, 0], -1, 1))
        roll = np.arctan2(matrix[2, 1], matrix[2, 2])
        x, y, z = matrix[:3, 3]
        turned = ",".join(f"{np.degrees(angle):.0f}" for angle in (roll, pitch, yaw))
        return f"{label} xyz=({x:.3f},{y:.3f},{z:.3f}) rpy=({turned})"

    def watch(self) -> None:
        """
        Makes every tick of the executor record the base and print the nodes that
        started or ended in it.
        """
        tick = self.executor.tick

        def recording_tick() -> None:
            history = self.executor.statechart.state_history
            recorded = len(history)
            tick()
            self.base_track.append(self.robot.root.global_pose.to_np().copy())
            if len(history) == recorded:
                return
            moment = f"t={float(self.executor.time):7.2f}"
            changed = False
            for node in history.nodes_ended_in_latest_item():
                if self._is_shown(node=node):
                    changed = True
                    self.say(
                        f"{moment} {node.life_cycle_state.name.lower():11s}"
                        f" {self._node_text(node=node)}"
                    )
            for node in history.nodes_started_in_latest_item():
                if self._is_shown(node=node):
                    self.say(f"{moment} started     {self._node_text(node=node)}")
            if changed:
                self.say(f"{moment}   now {self.state_text()}")

        self.executor.tick = recording_tick

    @staticmethod
    def _is_shown(*, node: StatechartNode) -> bool:
        """
        :return: Whether `node` belongs to the plan rather than to its supervision.
        """
        return node.parent_node is not None or "coraplex" in type(node).__module__

    @staticmethod
    def _node_text(*, node: StatechartNode) -> str:
        """
        :return: The class and name of `node`, indented by its depth in the plan.
        """
        return "  " * len(node.path) + f"{type(node).__name__} [{node.name}]"
