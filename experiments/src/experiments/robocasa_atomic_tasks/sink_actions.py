"""
Actions at the sink, written from what worked when the robot was driven there step by
step: lifting the hand out of the basin, lifting an object out of it, turning the faucet
on and off by pushing its handle with one finger, and turning the water hot or cold by
swinging the handle with the base.

Each parameter is a field defaulting to the value that worked, so that the values can be
varied and what works learned; the preconditions are EQL conditions checked when the
action starts.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import timedelta

import numpy as np

from coraplex.plans.context_extensions import RobotAccess
from coraplex.robot_plans.actions.base import GoalAction, SequentialAction
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveFingersToWidthAction,
    MoveTorsoAction,
    SetGripperAction,
)
from coraplex.robot_plans.mixins import HasGraspApproach, MovesToolCenterPoint
from cramph.composites import Deferred, Parallel
from cramph.data_types import ObservationStateValue
from cramph.monitors import CountSimulationTimeSeconds
from cramph.node import EndedByOwner, StatechartNode, SucceedsOnObservingTrue
from cramph.threaded_nodes import FunctionCall
from experiments.robocasa_atomic_tasks.exceptions import (
    FaucetNotTurnedOff,
    FaucetNotTurnedOn,
    HandleHasNoBar,
    LeverNotSwungFarEnough,
    LeverSwungAside,
    NoRoomToBackOff,
    ObjectStillInTheSink,
    PostureDoesNotFitTheArm,
    PreconditionsNotMet,
    SpoutHasNoBar,
    SpoutNotTurned,
)
from experiments.robocasa_atomic_tasks.geometry import ApproachFrame
from experiments.robocasa_atomic_tasks.skills import (
    DriveJoint,
    HoldsBase,
    MovesAsFarAsItGoes,
    MoveTheToolInAStraightLineAction,
    ReachThroughFreeSpaceAction,
    StandAction,
)
from experiments.robocasa_atomic_tasks.stands import RobotClearance
from giskardpy.motion_statechart.tasks.cartesian_tasks import (
    CartesianPose,
    HoldPose,
    RigidCoupling,
)
from giskardpy.motion_statechart.tasks.drive_tasks import HolonomicBaseGoal
from giskardpy.motion_statechart.tasks.joint_tasks import JointPositionList, JointState
from krrood.entity_query_language.factories import (
    a,
    and_,
    evaluate_condition,
    get_false_statements,
    not_,
    variable,
    ConditionType,
)
from krrood.entity_query_language.predicate import Predicate, RenderedFields
from krrood.entity_query_language.query.match import Match
from krrood.entity_query_language.verbalization.fragments.base import (
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.pipeline import VerbalizationPipeline
from krrood.entity_query_language.verbalization.vocabulary.parts_of_speech import (
    Adjective,
    Copula,
    Noun,
    clause,
)
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.adapters.multi_sim import MujocoSynchronizer
from semantic_digital_twin.collision_checking.collision_matrix import CollisionRule
from semantic_digital_twin.collision_checking.collision_rules import (
    AllowCollisionBetweenGroups,
    AllowCollisionForEndEffector,
    AvoidCollisionBetweenGroups,
)
from semantic_digital_twin.datastructures.definitions import GripperState, TorsoState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.grasping.surface_grasp import SurfaceGrasp
from semantic_digital_twin.reasoning.predicates import InsideOf, PlaceIsOccupied
from semantic_digital_twin.robots.robot_parts import AbstractRobot, Arm
from semantic_digital_twin.semantic_annotations.mixins import IsGraspable
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.geometry import (
    Cylinder,
    VolumetricBoundingBox,
)
from semantic_digital_twin.world_description.world_entity import (
    Body,
    KinematicStructureEntity,
)

# %% reading joints and boxes


@dataclass
class JointReading:
    """
    Where the joints of a world stand: as the physics last moved them where the world is
    simulated physically, as the world holds them otherwise.
    """

    world: World
    """
    The world the joints belong to.
    """

    def position(self, joint: ActiveConnection1DOF) -> float:
        """
        :param joint: A joint of :attr:`world`.
        :return: Where the joint stands.
        """
        synchronizer = next(
            iter(
                MujocoSynchronizer.all_callbacks_of_this_type_from_world(
                    world=self.world
                )
            ),
            None,
        )
        if synchronizer is None:
            return joint.position
        return synchronizer.simulated_position(connection=joint)


@dataclass
class Extent:
    """
    How far something reaches along each of three directions.
    """

    lower: np.ndarray
    """
    The least coordinate along each direction.
    """

    upper: np.ndarray
    """
    The greatest coordinate along each direction.
    """

    @classmethod
    def from_body(
        cls, body: Body, frame: KinematicStructureEntity, axes: np.ndarray
    ) -> Extent:
        """
        :param body: A body with collision geometry.
        :param frame: The frame its collision's bounding box is taken in.
        :param axes: The directions, as the rows of a matrix, in that frame.
        :return: How far the corners of that bounding box reach along the directions.
        """
        bounds = (
            body.collision.bounding_box_collection_in_frame(reference_frame=frame)
            .bounding_box()
            .to_array_bounds()
        )
        corners = np.array(
            [
                [x, y, z]
                for x in (bounds.lower[0], bounds.upper[0])
                for y in (bounds.lower[1], bounds.upper[1])
                for z in (bounds.lower[2], bounds.upper[2])
            ]
        )
        along = corners @ axes.T
        return cls(lower=along.min(axis=0), upper=along.max(axis=0))


@dataclass
class SpaceInTheWorld:
    """
    A box of space at a pose, as
    :class:`~semantic_digital_twin.reasoning.predicates.PlaceIsOccupied` takes it.
    """

    box: VolumetricBoundingBox
    """
    The box, about its own middle.
    """

    pose: Pose3Dimensional
    """
    Where the middle of the box stands, turned as the box is.
    """

    @classmethod
    def from_middle(
        cls, middle: np.ndarray, rotation: np.ndarray, size: np.ndarray, world: World
    ) -> SpaceInTheWorld:
        """
        :param middle: The middle of the box, in the world's root frame.
        :param rotation: The box's axes, as the columns of a matrix, in the world's root
            frame.
        :param size: How long the box is along each of its axes, in metres.
        :param world: The world the box stands in.
        :return: The box.
        """
        half = size / 2
        box = VolumetricBoundingBox(
            min_x=-half[0],
            min_y=-half[1],
            min_z=-half[2],
            max_x=half[0],
            max_y=half[1],
            max_z=half[2],
            origin=HomogeneousTransformationMatrix3Dimensional(
                reference_frame=world.root
            ),
        )
        world_T_middle = np.eye(4)
        world_T_middle[:3, :3] = rotation
        world_T_middle[:3, 3] = middle
        return cls(
            box=box,
            pose=HomogeneousTransformationMatrix3Dimensional(
                world_T_middle, reference_frame=world.root
            ).pose,
        )

    def occupied(self, world: World, allowed_bodies: list[Body]) -> PlaceIsOccupied:
        """
        :param world: The world the box stands in.
        :param allowed_bodies: The bodies that may stand in the box.
        :return: The statement that something other than ``allowed_bodies`` stands in
            the box.
        """
        return PlaceIsOccupied(
            box=variable(VolumetricBoundingBox, [self.box]),
            pose=self.pose,
            world=world,
            allowed_bodies=allowed_bodies,
        )


@dataclass
class FingerExtents:
    """
    How far each body of a gripper's fingers reaches along the axes of its tool frame,
    as the fingers stand now.
    """

    extents: list[Extent]
    """
    The extent of each finger body, in the tool frame.
    """

    @classmethod
    def from_arm(cls, arm: Arm) -> FingerExtents:
        """
        :param arm: An arm with a fingered gripper.
        :return: The extents of the bodies of its fingers, without the body the fingers
            hang from.
        """
        gripper = arm.end_effector
        hand = {finger.root for finger in gripper.fingers}
        return cls(
            extents=[
                Extent.from_body(body, gripper.tool_frame, np.eye(3))
                for body in gripper.bodies_with_collision
                if body not in hand
            ]
        )

    def front_of_the_lower_fingertip(self) -> np.ndarray:
        """
        :return: The middle of the front of the finger on the tool frame's negative x
            side, its end along the tool frame's z-axis, in the tool frame; with the
            tool frame's x-axis pointing up, that finger is the lower one.
        """
        lower_finger = [
            extent for extent in self.extents if extent.lower[0] + extent.upper[0] < 0.0
        ]
        lower = np.min([extent.lower for extent in lower_finger], axis=0)
        upper = np.max([extent.upper for extent in lower_finger], axis=0)
        return np.array(
            [(lower[0] + upper[0]) / 2, (lower[1] + upper[1]) / 2, upper[2]]
        )

    def side_of_the_lower_finger(self) -> np.ndarray:
        """
        :return: The middle of the face of the finger on the tool frame's negative x
            side that faces the tool frame's negative y-axis, in the tool frame; with
            the tool frame's x-axis pointing up, that finger is the lower one.
        """
        lower_finger = [
            extent for extent in self.extents if extent.lower[0] + extent.upper[0] < 0.0
        ]
        lower = np.min([extent.lower for extent in lower_finger], axis=0)
        upper = np.max([extent.upper for extent in lower_finger], axis=0)
        return np.array(
            [(lower[0] + upper[0]) / 2, lower[1], (lower[2] + upper[2]) / 2]
        )


# %% the faucet's handle


@dataclass(eq=False)
class FaucetIsOn(Predicate):
    """
    Whether water runs from a faucet, by how far its handle is lifted.
    """

    lift_joint: ActiveConnection1DOF
    """
    The joint the faucet's handle is lifted about.
    """

    water_runs_from: float = 0.4
    """
    How far the handle has to be lifted for the water to run, in radians; RoboCasa's own
    threshold.
    """

    def __call__(self) -> bool:
        return self.lift_joint.position > self.water_runs_from

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        """
        Reads as *"the lift joint is open"*.

        :param fields: The rendered fragment for each field, keyed by field name.
        """
        return clause(
            Noun(content=fields["lift_joint"]), Copula(), Adjective(word="open")
        )


@dataclass
class FaucetHandle:
    """
    A faucet's handle as a finger pushes it: the level direction pushing its top lifts
    it, the level direction from a robot in front of it towards it, and how far its
    collision reaches along these and upwards.
    """

    push: np.ndarray
    """
    The level direction pushing the handle's top lifts it, in the world's root frame.
    """

    facing: np.ndarray
    """
    The level direction along the lift joint's axis, from in front of the handle towards
    it, in the world's root frame.
    """

    extent: Extent
    """
    How far the handle's collision reaches along :attr:`push`, :attr:`facing` and up.
    """

    @classmethod
    def from_lift_joint(
        cls, lift_joint: ActiveConnection1DOF, handle: Body
    ) -> FaucetHandle:
        """
        :param lift_joint: The joint the handle is lifted about.
        :param handle: The handle.
        :return: The handle, as it stands now.
        """
        world = handle._world
        world_T_joint = (
            lift_joint.parent.global_pose.to_np()
            @ lift_joint.parent_T_connection_expression.to_np()
        )
        anchor = world_T_joint[:3, 3]
        axis = world_T_joint[:3, :3] @ lift_joint.screw_axis.unit_direction.to_np()[:3]
        up = np.array([0.0, 0.0, 1.0])
        facing = axis - (axis @ up) * up
        facing = facing / np.linalg.norm(facing)
        box = Extent.from_body(handle, world.root, np.eye(3))
        lever_arm = (box.lower + box.upper) / 2 - anchor
        push = np.cross(axis, lever_arm)
        push = push - (push @ up) * up - (push @ facing) * facing
        push = push / np.linalg.norm(push)
        axes = np.array([push, facing, up])
        return cls(
            push=push,
            facing=facing,
            extent=Extent.from_body(handle, world.root, axes),
        )

    @property
    def axes(self) -> np.ndarray:
        """
        :return: :attr:`push`, :attr:`facing` and up, as the rows of a matrix.
        """
        return np.array([self.push, self.facing, [0.0, 0.0, 1.0]])

    def point(self, along: np.ndarray) -> np.ndarray:
        """
        :param along: Coordinates along :attr:`push`, :attr:`facing` and up.
        :return: The point with these coordinates, in the world's root frame.
        """
        return self.axes.T @ along

    @property
    def tool_rotation(self) -> np.ndarray:
        """
        :return: The orientation of a tool frame facing the handle from the front, its
            fingers closing along :attr:`push`: its z-axis along :attr:`facing`, its
            x-axis against :attr:`push`, its y-axis up.
        """
        return np.column_stack([-self.push, [0.0, 0.0, 1.0], self.facing])

    def standing_pose_in_front(
        self, distance: float, sideways_offset: float
    ) -> np.ndarray:
        """
        :param distance: How far in front of the front of the handle's collision the
            pose lies, in metres; the front comes closer as the handle is swung towards
            the robot.
        :param sideways_offset: How far along :attr:`push` from the middle of the
            handle the pose lies, in metres.
        :return: The pose on the floor facing the handle, in the world's root frame.
        """
        middle = (self.extent.lower[0] + self.extent.upper[0]) / 2
        up = np.array([0.0, 0.0, 1.0])
        world_T_stand = np.eye(4)
        world_T_stand[:3, :3] = np.column_stack(
            [self.facing, np.cross(up, self.facing), up]
        )
        world_T_stand[:3, 3] = self.point(
            np.array([middle + sideways_offset, self.extent.lower[1] - distance, 0.0])
        )
        return world_T_stand


@dataclass
class LeverBar:
    """
    The bar of a faucet's lever handle, the longest cylinder of the handle's collision.
    """

    bottom: np.ndarray
    """
    The middle of the bar's lower end, in the world's root frame.
    """

    up_the_bar: np.ndarray
    """
    The direction along the bar towards its upper end, in the world's root frame.
    """

    length: float
    """
    How long the bar is, in metres.
    """

    radius: float
    """
    How thick the bar is from its middle line, in metres.
    """

    @classmethod
    def from_handle(cls, handle: Body) -> LeverBar:
        """
        :param handle: A lever handle.
        :return: Its bar, as it stands now.
        :raises HandleHasNoBar: If the handle's collision holds no cylinder.
        """
        cylinders = [
            shape for shape in handle.collision.shapes if isinstance(shape, Cylinder)
        ]
        if not cylinders:
            raise HandleHasNoBar(handle=handle)
        bar = max(cylinders, key=lambda cylinder: cylinder.height)
        world_T_bar = handle.global_pose.to_np() @ bar.origin.to_np()
        axis = world_T_bar[:3, 2]
        up_the_bar = axis if axis[2] > 0.0 else -axis
        return cls(
            bottom=world_T_bar[:3, 3] - bar.height / 2 * up_the_bar,
            up_the_bar=up_the_bar,
            length=bar.height,
            radius=bar.width / 2,
        )

    def point_up_the_bar(self, share: float) -> np.ndarray:
        """
        :param share: How far up the bar, as a share of its length.
        :return: The point on the bar's middle line there, in the world's root frame.
        """
        return self.bottom + share * self.length * self.up_the_bar


# %% preconditions


@dataclass(eq=False, repr=False, kw_only=True)
class HasPreconditions(SequentialAction, ABC):
    """
    A sequential action that first checks its preconditions, and fails with
    :class:`~experiments.robocasa_atomic_tasks.exceptions.PreconditionsNotMet` where
    they do not hold.
    """

    @abstractmethod
    def preconditions(self) -> ConditionType:
        """
        :return: What has to hold in the world for this action to start.
        """

    @abstractmethod
    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        """
        :return: New nodes doing what this action does, in order, run once the
            preconditions held.
        """

    def create_steps(self) -> list[StatechartNode | Match]:
        return [
            FunctionCall(
                name="check the preconditions",
                function=self.raise_unless_the_preconditions_hold,
            ),
            *self.create_steps_once_the_preconditions_hold(),
        ]

    def raise_unless_the_preconditions_hold(self) -> None:
        """
        :raises PreconditionsNotMet: If :meth:`preconditions` does not hold.
        """
        condition = self.preconditions()
        if evaluate_condition(condition):
            return
        pipeline = VerbalizationPipeline.plain()
        raise PreconditionsNotMet(
            action_name=type(self).__name__,
            false_preconditions=[
                pipeline.verbalize(expression=statement)
                for statement in get_false_statements(condition)
            ],
        )


@dataclass(eq=False, repr=False, kw_only=True)
class HasASinkBasin(StatechartNode, ABC):
    """
    A node that works at a sink, known by its basin.
    """

    basin: Body
    """
    The sink's basin; it and the bodies below it in the world, such as the faucet's
    spout and handle, make up the sink.
    """

    @property
    def sink_bodies(self) -> list[Body]:
        """
        :return: The bodies with collision of the sink, the basin and those below it.
        """
        branch = set(
            self.world.get_kinematic_structure_entities_of_branch(root=self.basin)
        )
        return [body for body in self.world.bodies_with_collision if body in branch]


@dataclass(eq=False, repr=False, kw_only=True)
class WorksAtTheSink(HasASinkBasin, HasPreconditions, ABC):
    """
    An action with preconditions whose gripper works at a sink's faucet, starting with
    the hand out of the basin; the gripper may touch the sink's bodies.
    """

    arm: Arm
    """
    The arm whose gripper works at the faucet.
    """

    def hand_is_outside_the_basin(self) -> ConditionType:
        """
        :return: The statement that no body of the gripper is inside the basin.
        """
        hand = variable(Body, self.arm.end_effector.bodies_with_collision)
        return not_(InsideOf(body=hand, other=self.basin))


# %% backing off


@dataclass(eq=False, repr=False, kw_only=True)
class DriveTheBaseAction(GoalAction):
    """
    Drives the base to a pose, in a plan tried in a copy of the world too, where a
    :class:`NavigateAction` is set down at its goal through what stands in between.
    """

    goal_pose: Pose3Dimensional
    """
    Where the base drives to.
    """

    def create_goal(self) -> StatechartNode:
        return HolonomicBaseGoal(
            mobile_base=self.robot.mobile_base, goal_pose=self.goal_pose
        )


@dataclass(eq=False, repr=False, kw_only=True)
class BackOffAction(MovesAsFarAsItGoes, SequentialAction):
    """
    Drives the robot's base straight backwards from where it stands when the action is
    expanded, as far as there is room, and fails where that is too little to get clear.
    """

    distance: float
    """
    How far the base backs off where there is room, in metres.
    """

    least_distance: float = 0.02
    """
    How far the base has to get for the robot to be clear of what it stood at, in
    metres; less than :attr:`distance`.
    """

    stall_timeout: timedelta = timedelta(seconds=1)
    """
    How long the base may go without getting further back before it has come as far as
    it can; shorter than what a statement running this action gives it.
    """

    def create_steps(self) -> list[StatechartNode]:
        world_T_goal = self.robot.root.global_pose.to_np().copy()
        world_T_goal[:3, 3] -= self.distance * world_T_goal[:3, 0]
        goal_pose = HomogeneousTransformationMatrix3Dimensional(
            world_T_goal, reference_frame=self.world.root
        ).pose
        return [
            self.move_until_it_stalls(
                step=DriveTheBaseAction(goal_pose=goal_pose),
                timeout=self.stall_timeout,
            ),
            CheckAfterBackingOff(
                goal_pose=goal_pose,
                distance=self.distance,
                least_distance=self.least_distance,
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class CheckAfterBackingOff(SucceedsOnObservingTrue, StatechartNode):
    """
    Succeeds if the base got far enough back, and otherwise fails the plan with
    :class:`~experiments.robocasa_atomic_tasks.exceptions.NoRoomToBackOff`.
    """

    goal_pose: Pose3Dimensional
    """
    Where the base was to back off to.
    """

    distance: float
    """
    How far from its start that is, in metres.
    """

    least_distance: float
    """
    See :attr:`BackOffAction.least_distance`.
    """

    reach: float = 0.1
    """
    How close a body is to the robot to be named as in its way, in metres.
    """

    def on_tick(self) -> ObservationStateValue:
        """
        :raises NoRoomToBackOff: If the base went less than :attr:`least_distance`.
        """
        world = self.context.world
        robot = self.context.require_extension(extension_type=RobotAccess).robot
        base_V_goal = (self.goal_pose.to_np() - robot.root.global_pose.to_np())[:2, 3]
        distance_gone = self.distance - float(np.linalg.norm(base_V_goal))
        if distance_gone >= self.least_distance:
            return ObservationStateValue.TRUE
        close = RobotClearance(world=world, robot=robot).bodies_too_close(self.reach)
        raise NoRoomToBackOff(
            distance_gone=distance_gone,
            least_distance=self.least_distance,
            bodies_in_the_way=sorted({pair.other.name.name for pair in close}),
        )


# %% leaving the sink


@dataclass(eq=False, repr=False, kw_only=True)
class LeaveTheSinkAction(SequentialAction):
    """
    Leads the hand through free space to a point above and in front of a sink's basin,
    turned as it is, then backs the base off.
    """

    arm: Arm
    """
    The arm whose hand leaves the sink.
    """

    basin: Body
    """
    The sink's basin.
    """

    exit_height_above_the_basin: float = 0.089
    """
    How far above the top of the basin's collision the tool frame is led, in metres.
    """

    exit_distance_in_front_of_the_basin: float = 0.136
    """
    How far in front of the basin's collision, along the way the robot faces, the tool
    frame is led, in metres.
    """

    path_clearance: float = 0.05
    """
    How far the path keeps the tool frame from everything else, in metres.
    """

    base_back_off: float = 0.3
    """
    How far the base backs off once the hand is out, in metres.
    """

    def space_behind_the_base(self) -> SpaceInTheWorld:
        """
        :return: The space the base sweeps through while it backs off.
        """
        base = self.robot.mobile_base
        root = self.robot.root
        footprints = [
            Extent.from_body(body, root, np.eye(3))
            for body in base.bodies_with_collision
        ]
        lower = np.min([footprint.lower for footprint in footprints], axis=0)
        upper = np.max([footprint.upper for footprint in footprints], axis=0)
        behind = np.array(
            [
                lower[0] - self.base_back_off / 2,
                (lower[1] + upper[1]) / 2,
                (lower[2] + upper[2]) / 2,
            ]
        )
        world_T_root = root.global_pose.to_np()
        return SpaceInTheWorld.from_middle(
            world_T_root[:3, :3] @ behind + world_T_root[:3, 3],
            world_T_root[:3, :3],
            np.array([self.base_back_off, upper[1] - lower[1], upper[2] - lower[2]]),
            self.world,
        )

    def create_steps(self) -> list[StatechartNode | Match]:
        return self.create_steps_leaving_the_sink()

    def create_steps_leaving_the_sink(self) -> list[StatechartNode | Match]:
        """
        :return: New nodes leading the hand out above and in front of the basin and
            backing the base off.
        """
        world = self.world
        world_T_tool = self.arm.end_effector.tool_frame.global_pose.to_np()
        forward = self.robot.root.global_pose.to_np()[:3, 0]
        forward[2] = 0.0
        forward = forward / np.linalg.norm(forward)
        sideways = np.cross([0.0, 0.0, 1.0], forward)
        axes = np.array([forward, sideways, [0.0, 0.0, 1.0]])
        basin = Extent.from_body(self.basin, world.root, axes)
        exit_along = np.array(
            [
                basin.lower[0] - self.exit_distance_in_front_of_the_basin,
                world_T_tool[:3, 3] @ sideways,
                basin.upper[2] + self.exit_height_above_the_basin,
            ]
        )
        world_T_exit = world_T_tool.copy()
        world_T_exit[:3, 3] = axes.T @ exit_along
        return [
            a(ReachThroughFreeSpaceAction)(
                goal=HomogeneousTransformationMatrix3Dimensional(
                    world_T_exit, reference_frame=world.root
                ).pose,
                arm=self.arm,
                clearance=self.path_clearance,
            ),
            a(BackOffAction)(distance=self.base_back_off),
        ]


# %% lifting the hand out of the sink


@dataclass(eq=False, repr=False, kw_only=True)
class LiftTheHandOutOfTheSinkAction(HasPreconditions, LeaveTheSinkAction):
    """
    Differs from :class:`LeaveTheSinkAction` in starting only with the hand inside the
    basin and the space behind the base free.
    """

    def preconditions(self) -> ConditionType:
        hand = variable(Body, self.arm.end_effector.bodies_with_collision)
        return and_(
            InsideOf(body=hand, other=self.basin),
            not_(
                self.space_behind_the_base().occupied(
                    self.world, list(self.robot.bodies)
                )
            ),
        )

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        return self.create_steps_leaving_the_sink()


# %% lifting an object out of the sink


@dataclass(eq=False, repr=False, kw_only=True)
class LiftAnObjectOutOfTheSinkAction(HasASinkBasin, HasGraspApproach, HasPreconditions):
    """
    Takes an object lying in a sink's basin by a grasp and lifts it out: the opened
    fingers go in a straight line to the grasp, close on the object and let it settle,
    then the hand goes straight up above the basin, the base free to move along.

    Starts only with the object inside the basin.
    """

    arm: Arm
    """
    The arm whose gripper takes the object.
    """

    grasp: GraspCandidate
    """
    The grasp the fingers close on, which also names the object.
    """

    opening: float = 0.7898
    """
    How far apart the fingers are when they go in, as a fraction of how far apart they
    are when fully open.
    """

    approach_clearance: float = 0.0743
    """
    How far from the grasp, back along the way the hand comes in, the straight approach
    starts, in metres.
    """

    approach_velocity: float = 0.0595
    """
    Speed of the tool frame on the way in, in m/s.
    """

    settling_time: float = 0.2938
    """
    How long the object is left to settle in the closed fingers before it is lifted, in
    seconds of simulated time.
    """

    lift_velocity: float = 0.1034
    """
    Speed of the tool frame on the way up, in m/s.
    """

    exit_height_above_the_basin: float = 0.05
    """
    How far above the top of the basin's collision the tool frame rises, in metres.
    """

    arm_margin_to_the_sink: float = 0.005
    """
    How far the robot's bodies other than its gripper keep from the sink's bodies, in
    metres.
    """

    def preconditions(self) -> ConditionType:
        taken = variable(Body, [self.grasp.graspable.root])
        return InsideOf(body=taken, other=self.basin)

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the robot to touch the object and for the gripper to
            touch the sink, while the rest of the robot keeps
            :attr:`arm_margin_to_the_sink` from the sink.
        """
        robot_bodies = list(self.robot.bodies_with_collision)
        gripper_bodies = set(self.arm.end_effector.bodies)
        return [
            AvoidCollisionBetweenGroups(
                body_group_a=[
                    body for body in robot_bodies if body not in gripper_bodies
                ],
                body_group_b=self.sink_bodies,
                buffer_zone_distance=self.arm_margin_to_the_sink,
                violated_distance=0.0,
            ),
            AllowCollisionBetweenGroups(
                body_group_a=robot_bodies, body_group_b=[self.grasp.graspable.root]
            ),
            AllowCollisionBetweenGroups(
                body_group_a=[body for body in robot_bodies if body in gripper_bodies],
                body_group_b=self.sink_bodies,
            ),
        ]

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        world = self.world
        gripper = self.arm.end_effector
        poses = self.grasp_pose_sequence(
            reference_T_grasp=self.grasp.grasp_pose,
            end_effector=gripper,
            grasp_candidate=self.grasp,
        )
        world_T_pre_grasp = world.transform(
            spatial_object=poses.pre_grasp, target_frame=world.root
        )
        world_T_grasp = world.transform(
            spatial_object=poses.grasp, target_frame=world.root
        )
        world_T_exit = world_T_grasp.to_coordinate_change().to_np().copy()
        world_T_exit[2, 3] = max(
            world_T_exit[2, 3],
            Extent.from_body(self.basin, world.root, np.eye(3)).upper[2]
            + self.exit_height_above_the_basin,
        )
        return [
            MoveFingersToWidthAction(
                two_finger_gripper=gripper,
                width=self.opening * gripper.separation_when_open,
            ),
            *self.straight_moves(
                poses=[world_T_pre_grasp, world_T_grasp],
                velocity=self.approach_velocity,
            ),
            MoveFingersToWidthAction(
                two_finger_gripper=gripper, width=0.0, squeeze=gripper.squeeze
            ),
            CountSimulationTimeSeconds(seconds=self.settling_time),
            MoveTheToolInAStraightLineAction(
                arm=self.arm,
                target_pose=HomogeneousTransformationMatrix3Dimensional(
                    world_T_exit, reference_frame=world.root
                ).pose,
                cruise_linear_velocity=self.lift_velocity,
                hold_base=False,
            ),
            FunctionCall(
                name="check the object is out of the sink",
                function=self.raise_unless_the_object_is_out,
                failure_types=(ObjectStillInTheSink,),
            ),
        ]

    def raise_unless_the_object_is_out(self) -> None:
        """
        :raises ObjectStillInTheSink: If the object still lies inside the basin.
        """
        taken = variable(Body, [self.grasp.graspable.root])
        if evaluate_condition(not_(InsideOf(body=taken, other=self.basin))):
            return
        raise ObjectStillInTheSink(object_name=self.grasp.graspable.root.name.name)

    def straight_moves(
        self, *, poses: list[Pose3Dimensional], velocity: float
    ) -> list[MoveTheToolInAStraightLineAction]:
        """
        :param poses: Where the tool frame goes, in turn.
        :param velocity: Its speed, in m/s.
        :return: New steps moving the tool frame in a straight line to each pose, the
            base standing still.
        """
        return [
            MoveTheToolInAStraightLineAction(
                arm=self.arm, target_pose=pose, cruise_linear_velocity=velocity
            )
            for pose in poses
        ]


# %% standing at a spot beside something


@dataclass(kw_only=True)
class StandingSpot:
    """
    Where a robot stands beside something: how far its root is from the thing along the
    world's axes, and which way it faces.
    """

    x: float
    """
    How far the robot's root is from the thing along the world's x-axis, in metres.
    """

    y: float
    """
    How far the robot's root is from the thing along the world's y-axis, in metres.
    """

    yaw: float
    """
    Which way the robot faces, as an angle about the world's z-axis, in radians.
    """

    def standing_pose(
        self, *, beside: KinematicStructureEntity, world: World
    ) -> Pose3Dimensional:
        """
        :param beside: The thing the robot stands beside.
        :param world: The world the thing is in.
        :return: Where the robot's root stands, on the floor.
        """
        position = beside.global_pose.to_np()[:3, 3]
        return HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=position[0] + self.x,
            y=position[1] + self.y,
            yaw=self.yaw,
            reference_frame=world.root,
        ).pose


@dataclass(eq=False, repr=False, kw_only=True)
class StandAtASpotAction(StandAction):
    """
    Takes the robot to a spot beside something, from where the thing is when the action
    is expanded.
    """

    spot: StandingSpot
    """
    Where the robot stands beside :attr:`beside`.
    """

    beside: KinematicStructureEntity
    """
    The thing the robot stands beside.
    """

    planar_goal_pose: Pose2Dimensional = field(init=False, default=None)
    """
    Where the robot stands, set when the action is expanded.
    """

    def create_goal(self) -> StatechartNode:
        self.planar_goal_pose = Pose2Dimensional.from_pose(
            pose=self.spot.standing_pose(beside=self.beside, world=self.world)
        )
        return super().create_goal()


# %% holding an object above another


@dataclass(eq=False, repr=False, kw_only=True)
class HoldTheObjectAboveAction(HoldsBase, GoalAction):
    """
    Moves the tool frame in a straight line, turned as it is, so that the object the
    gripper holds comes to hang above another body.
    """

    arm: Arm
    """
    The arm whose gripper holds the object.
    """

    held: Body
    """
    The object the gripper holds.
    """

    above: Body
    """
    The body the object comes to hang above.
    """

    height: float
    """
    How far the held object's origin ends above :attr:`above`'s origin, in metres.
    """

    cruise_linear_velocity: float | None = None
    """
    Speed of the tool frame, in m/s; the default of :class:`CartesianPose` when
    ``None``.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the tool frame moves, even where the robot
    otherwise moves its whole body.
    """

    def create_goal(self) -> StatechartNode:
        shift = (
            self.above.global_pose.to_np()[:3, 3] - self.held.global_pose.to_np()[:3, 3]
        )
        shift[2] += self.height
        world_T_tool = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_tool[:3, 3] += shift
        return self.tool_center_point_goal(
            target=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            arm=self.arm,
            cruise_linear_velocity=self.cruise_linear_velocity,
            in_a_straight_line=True,
            accompanying_goals=(self.base_hold(),) if self.hold_base else (),
        )


# %% taking an object out of the sink


@dataclass(kw_only=True)
class TakeOutOfTheSinkParameters:
    """
    How the robot takes an object out of a sink's basin: where it stands, how it holds
    the arm over the basin and how it lifts the object out.

    The defaults are those of the PandaOmron.
    """

    spot_for_the_arm_posture: StandingSpot = field(
        default_factory=lambda: StandingSpot(x=0.0975, y=-0.9215, yaw=1.4753)
    )
    """
    Where the robot stands beside the object while it takes :attr:`arm_posture`.
    """

    arm_posture: tuple[float, ...] = (
        0.0873,
        1.2628,
        -0.0085,
        -0.465,
        -0.0015,
        1.7609,
        0.8794,
    )
    """
    The positions of the arm's joints, from the shoulder out, that hold the hand over
    the basin before it goes in, in radians.
    """

    torso_height: float = 0.1253
    """
    The position of the torso's lift joint while the object is taken, in metres.
    """

    spot_beside_the_object: StandingSpot = field(
        default_factory=lambda: StandingSpot(x=0.0344, y=-0.6785, yaw=1.6371)
    )
    """
    Where the robot stands beside the object to take it.
    """

    standing_tolerance: float = 0.005
    """
    How far the robot's base may stop from :attr:`spot_beside_the_object`, in metres and
    in radians.
    """

    grasp: SurfaceGrasp = field(
        default_factory=lambda: SurfaceGrasp(
            yaw=0.4486, height=0.5811, depth=0.0313, pitch=0.5564, roll=-0.1554
        )
    )
    """
    The grasp the fingers close on, on the object's grasped part.
    """

    opening: float = 0.7898
    """
    How far apart the fingers are when they go in, as a fraction of how far apart they
    are when fully open.
    """

    approach_clearance: float = 0.0743
    """
    How far from the grasp, back along the way the hand comes in, the straight approach
    starts, in metres.
    """

    approach_velocity: float = 0.0595
    """
    Speed of the tool frame on the way in, in m/s.
    """

    settling_time_in_the_fingers: float = 0.2938
    """
    How long the object is left to settle in the closed fingers before it is lifted, in
    seconds of simulated time.
    """

    lift_velocity: float = 0.1034
    """
    Speed of the tool frame on the way out of the sink, in m/s.
    """

    def posture_step(self, *, arm: Arm, robot: AbstractRobot) -> JointPositionList:
        """
        :param arm: The arm that takes :attr:`arm_posture`.
        :param robot: The robot whose torso goes to :attr:`torso_height`.
        :return: A new step taking the arm into :attr:`arm_posture` and the torso to
            :attr:`torso_height`.
        :raises PostureDoesNotFitTheArm: If :attr:`arm_posture` has another number of
            positions than the arm has joints.
        """
        joints = [
            connection
            for connection in arm.active_connections
            if isinstance(connection, ActiveConnection1DOF)
        ]
        if len(joints) != len(self.arm_posture):
            raise PostureDoesNotFitTheArm(
                joint_positions=len(self.arm_posture), joints=len(joints)
            )
        [torso_lift] = [
            connection
            for connection in robot.get_torso().connections
            if isinstance(connection, ActiveConnection1DOF)
        ]
        return JointPositionList(
            goal_state=JointState(
                connections=[*joints, torso_lift],
                target_values=[*self.arm_posture, self.torso_height],
            )
        )

    def stand_beside_step(
        self, *, beside: KinematicStructureEntity
    ) -> StandAtASpotAction:
        """
        :param beside: The object the robot is to take.
        :return: A new step taking the robot to :attr:`spot_beside_the_object`, to within
            :attr:`standing_tolerance`.
        """
        return StandAtASpotAction(
            spot=self.spot_beside_the_object,
            beside=beside,
            threshold=self.standing_tolerance,
        )

    def lift_step(
        self, *, arm: Arm, basin: Body, graspable: IsGraspable
    ) -> LiftAnObjectOutOfTheSinkAction:
        """
        :param arm: The arm whose gripper lifts the object.
        :param basin: The sink's basin.
        :param graspable: The object lifted out.
        :return: A new step lifting the object out of the basin by :attr:`grasp`.
        """
        return LiftAnObjectOutOfTheSinkAction(
            arm=arm,
            basin=basin,
            grasp=self.grasp.grasp_candidate(graspable=graspable.grasped_part()),
            opening=self.opening,
            approach_clearance=self.approach_clearance,
            approach_velocity=self.approach_velocity,
            settling_time=self.settling_time_in_the_fingers,
            lift_velocity=self.lift_velocity,
        )


@dataclass(eq=False, repr=False, kw_only=True)
class JointPositionBound(EndedByOwner, StatechartNode, ABC):
    """
    Observes whether a joint stands on one side of a position, as :class:`JointReading`
    reads it.
    """

    joint: ActiveConnection1DOF
    """
    The joint observed; the joint of the same name is read in the world the node runs
    in, which may be a copy of this joint's world.
    """

    position: float
    """
    The position the joint is compared with.
    """

    @abstractmethod
    def is_on_the_side_observed(self, reading: float) -> bool:
        """
        :param reading: Where the joint stands.
        :return: Whether that is on the side of :attr:`position` this node observes.
        """

    def on_tick(self) -> ObservationStateValue | None:
        world = self.context.world
        joint = world.get_connection_by_name(name=self.joint.name)
        if self.is_on_the_side_observed(JointReading(world).position(joint)):
            return ObservationStateValue.TRUE
        return ObservationStateValue.FALSE


@dataclass(eq=False, repr=False, kw_only=True)
class JointPositionAtLeast(JointPositionBound):
    """
    Observes whether a joint stands at :attr:`position` or beyond it.
    """

    def is_on_the_side_observed(self, reading: float) -> bool:
        return reading >= self.position


@dataclass(eq=False, repr=False, kw_only=True)
class JointPositionAtMost(JointPositionBound):
    """
    Observes whether a joint stands at :attr:`position` or below it.
    """

    def is_on_the_side_observed(self, reading: float) -> bool:
        return reading <= self.position


# %% touching the faucet's handle


@dataclass(eq=False, repr=False, kw_only=True)
class TouchesTheFaucetHandle(MovesToolCenterPoint, ABC):
    """
    An action whose gripper comes against a faucet's handle.
    """

    arm: Arm
    """
    The arm whose finger pushes the handle.
    """

    handle: Body
    """
    The faucet's handle.
    """

    lift_joint: ActiveConnection1DOF
    """
    The joint the handle is lifted about.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the handle and the faucet around
            it.
        """
        return [AllowCollisionForEndEffector(end_effector=self.arm.end_effector)]

    def tool_goal_with_the_base_held(
        self, world_T_tool: np.ndarray, in_a_straight_line: bool
    ) -> StatechartNode:
        """
        :param world_T_tool: Where the tool frame is to go, in the world's root frame.
        :param in_a_straight_line: Whether the tool frame keeps to the line there.
        :return: The goal moving the tool frame there while the base stands still.
        """
        return self.tool_center_point_goal(
            target=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            arm=self.arm,
            in_a_straight_line=in_a_straight_line,
            accompanying_goals=(
                HoldPose(
                    name="hold base",
                    kinematic_chain=KinematicChain(
                        root=self.world.root, tip=self.robot.root
                    ),
                ),
            ),
        )

    def tool_goal_with_the_base_free(
        self, world_T_tool: np.ndarray, in_a_straight_line: bool
    ) -> StatechartNode:
        """
        :param world_T_tool: Where the tool frame is to go, in the world's root frame.
        :param in_a_straight_line: Whether the tool frame keeps to the line there.
        :return: The goal moving the tool frame there, the base moving along as needed.
        """
        return self.tool_center_point_goal(
            target=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            arm=self.arm,
            in_a_straight_line=in_a_straight_line,
        )

    def tool_goal_with_the_arm_held(self, world_T_tool: np.ndarray) -> StatechartNode:
        """
        :param world_T_tool: Where the tool frame is to go, in the world's root frame.
        :return: The goal moving the tool frame there in a straight line, the base
            carrying it while the arm keeps its posture.
        """
        return self.tool_center_point_goal(
            target=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            arm=self.arm,
            in_a_straight_line=True,
            accompanying_goals=(
                RigidCoupling(
                    name="arm keeps its posture",
                    kinematic_chain=KinematicChain(
                        root=self.robot.root, tip=self.arm.end_effector.tool_frame
                    ),
                ),
            ),
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PushesTheFaucetHandle(TouchesTheFaucetHandle, GoalAction, ABC):
    """
    Moves the hand straight one way, with the base held still, until the faucet's handle
    reaches a position or the hand went a distance.
    """

    push_distance: float
    """
    How far the hand goes at most, in metres.
    """

    @abstractmethod
    def push_direction(self, handle: FaucetHandle) -> np.ndarray:
        """
        :param handle: The handle as it stands when the push starts.
        :return: The level direction the hand goes, in the world's root frame.
        """

    @abstractmethod
    def create_handle_position_reached(self) -> JointPositionBound:
        """
        :return: A new node observing whether the handle reached the position it is
            pushed to.
        """

    def create_goal(self) -> StatechartNode:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        world_T_pushed = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_pushed[:3, 3] += self.push_distance * self.push_direction(handle)
        return Parallel(
            name="push the handle",
            nodes=[
                self.tool_goal_with_the_base_held(
                    world_T_pushed, in_a_straight_line=True
                ),
                self.create_handle_position_reached(),
            ],
            minimum_success=1,
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PutAFingerBesideTheFaucetHandleAction(TouchesTheFaucetHandle, SequentialAction):
    """
    Brings the hand in front of a faucet's handle, facing it, and straight in from there
    until one finger stands beside the handle, on the side the handle is pushed from.
    """

    finger_gap: float
    """
    How far the finger's collision stays from the handle's, in metres.
    """

    contact_height_share: float
    """
    How high up the handle's collision the tool frame comes in, as a share of its
    height.
    """

    insertion_depth: float
    """
    How far beyond the front of the handle's collision the tool frame comes in, in
    metres.
    """

    approach_distance: float
    """
    How far in front of where it comes in the tool frame starts its straight way in, in
    metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        # the finger beside the handle is the one on the tool frame's positive x side,
        # since the tool frame's x-axis points against the push
        finger_offset = min(
            extent.lower[0]
            for extent in FingerExtents.from_arm(self.arm).extents
            if extent.lower[0] > 0.0
        )
        extent = handle.extent
        world_T_in = np.eye(4)
        world_T_in[:3, :3] = handle.tool_rotation
        world_T_in[:3, 3] = handle.point(
            np.array(
                [
                    extent.lower[0] - self.finger_gap + finger_offset,
                    extent.lower[1] + self.insertion_depth,
                    extent.lower[2]
                    + self.contact_height_share * (extent.upper[2] - extent.lower[2]),
                ]
            )
        )
        world_T_approach = world_T_in.copy()
        world_T_approach[:3, 3] -= self.approach_distance * handle.facing
        return [
            self.tool_goal_with_the_base_held(
                world_T_approach, in_a_straight_line=False
            ),
            self.tool_goal_with_the_base_held(world_T_in, in_a_straight_line=True),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PushTheFaucetHandleAction(PushesTheFaucetHandle):
    """
    Moves the hand straight along the way that lifts a faucet's handle, until the handle
    is lifted to a position or the hand went a distance.
    """

    lift_goal: float
    """
    How far the handle is to be lifted, in radians.
    """

    def push_direction(self, handle: FaucetHandle) -> np.ndarray:
        return handle.push

    def create_handle_position_reached(self) -> JointPositionBound:
        return JointPositionAtLeast(
            name="handle lifted", joint=self.lift_joint, position=self.lift_goal
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PushTheFaucetHandleDownAction(PushesTheFaucetHandle):
    """
    Moves the hand straight against the way that lifts a faucet's handle, until the
    handle is lowered to a position or the hand went a distance.
    """

    lowered_goal: float
    """
    How far down the handle is to be lowered, in radians of lift.
    """

    def push_direction(self, handle: FaucetHandle) -> np.ndarray:
        return -handle.push

    def create_handle_position_reached(self) -> JointPositionBound:
        return JointPositionAtMost(
            name="handle lowered", joint=self.lift_joint, position=self.lowered_goal
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PutTheLowerFingerBesideTheLeverBarAction(
    TouchesTheFaucetHandle, SequentialAction
):
    """
    Brings the hand in front of a faucet's lever, its fingers spread up the lever's bar,
    and straight in from there until the lower finger stands beside the bar, on the side
    pushing the bar's top lowers the lever.

    The base moves along as needed.
    """

    bar_share: float
    """
    How far up the bar the lower finger comes, as a share of the bar's length.
    """

    finger_gap: float
    """
    How far the lower finger's collision stays from the bar's, in metres.
    """

    approach_distance: float
    """
    How far in front of where it comes in the tool frame starts its straight way in, in
    metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        bar = LeverBar.from_handle(self.handle)
        beside = np.cross(handle.facing, bar.up_the_bar)
        rotation = np.column_stack([bar.up_the_bar, beside, handle.facing])
        world_T_in = np.eye(4)
        world_T_in[:3, :3] = rotation
        world_T_in[:3, 3] = (
            bar.point_up_the_bar(self.bar_share)
            + (bar.radius + self.finger_gap) * beside
            - rotation @ FingerExtents.from_arm(self.arm).side_of_the_lower_finger()
        )
        world_T_approach = world_T_in.copy()
        world_T_approach[:3, 3] -= self.approach_distance * handle.facing
        return [
            self.tool_goal_with_the_base_free(
                world_T_approach, in_a_straight_line=False
            ),
            self.tool_goal_with_the_base_free(world_T_in, in_a_straight_line=True),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheHandBackFromTheFaucetHandleAction(TouchesTheFaucetHandle, GoalAction):
    """
    Moves the hand straight back from a faucet's handle, towards the robot in front of
    it, with the base held still.
    """

    retreat_distance: float
    """
    How far the hand goes back, in metres.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        Differs from :meth:`TouchesTheFaucetHandle.create_temporary_collision_rules` in
        allowing the whole arm to touch, since pushing the handle may leave a link of
        the arm against the faucet.
        """
        arm = set(self.arm.bodies_with_collision)
        return [
            AllowCollisionBetweenGroups(
                body_group_a=list(arm),
                body_group_b=[
                    body for body in self.world.bodies_with_collision if body not in arm
                ],
            )
        ]

    def create_goal(self) -> StatechartNode:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        world_T_back = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_back[:3, 3] -= self.retreat_distance * handle.facing
        return self.tool_goal_with_the_base_held(world_T_back, in_a_straight_line=True)


# %% working close to the faucet's lever


@dataclass(eq=False, repr=False, kw_only=True)
class WorksCloseToTheFaucetLever(TouchesTheFaucetHandle, ABC):
    """
    An action whose hand works in the narrow space around a faucet's lever, between the
    lever, the faucet and the wall behind them.
    """

    small_buffer: float = 0.003
    """
    How far the arm keeps from every body other than the robot and the lever, in metres.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        Differs from :meth:`TouchesTheFaucetHandle.create_temporary_collision_rules` in
        letting the gripper touch only the lever, and the arm come within
        :attr:`small_buffer` of everything else, since the arm otherwise swings away
        from the wall as soon as it moves.
        """
        robot = set(self.robot.bodies)
        surroundings = [
            body
            for body in self.world.bodies_with_collision
            if body not in robot and body is not self.handle
        ]
        return [
            AvoidCollisionBetweenGroups(
                body_group_a=list(self.arm.bodies_with_collision),
                body_group_b=surroundings,
                buffer_zone_distance=self.small_buffer,
            ),
            AllowCollisionBetweenGroups(
                body_group_a=list(self.arm.end_effector.bodies_with_collision),
                body_group_b=[self.handle],
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PutTheLowerFingerBehindTheLeverBarAction(
    WorksCloseToTheFaucetLever, SequentialAction
):
    """
    Brings the open hand to the right of a faucet's lever, pointing left with its
    fingers one above the other, and slides it straight left, the base carrying it,
    until the lower finger stands behind the lever's bar.

    The base moves along as needed on the way to the right of the lever.
    """

    bar_share: float
    """
    How far up the bar the lower finger comes, as a share of the bar's length.
    """

    finger_gap: float
    """
    How far the lower finger's collision stays from the bar's, in metres.
    """

    approach_distance: float
    """
    How far to the right of where it ends the tool frame starts sliding left, in metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        bar = LeverBar.from_handle(self.handle)
        pointing = -handle.push
        up = np.array([0.0, 0.0, 1.0])
        behind = np.cross(pointing, up)
        rotation = np.column_stack([up, behind, pointing])
        world_T_behind = np.eye(4)
        world_T_behind[:3, :3] = rotation
        world_T_behind[:3, 3] = (
            bar.point_up_the_bar(self.bar_share)
            + (bar.radius + self.finger_gap) * behind
            - rotation @ FingerExtents.from_arm(self.arm).side_of_the_lower_finger()
        )
        world_T_right = world_T_behind.copy()
        world_T_right[:3, 3] += self.approach_distance * handle.push
        return [
            self.tool_goal_with_the_base_free(world_T_right, in_a_straight_line=False),
            self.tool_goal_with_the_arm_held(world_T_behind),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheFaucetLeverWithTheBaseAction(WorksCloseToTheFaucetLever, GoalAction):
    """
    Backs the base off slowly, the hand behind a faucet's lever pulling the lever
    towards the robot, until the lever is swung to near the upper limit of its
    temperature joint or the base went a distance.
    """

    temperature_joint: ActiveConnection1DOF
    """
    The joint the lever is swung about to choose the water's temperature; pulling the
    lever towards the robot moves it towards its upper limit.
    """

    temperature_margin: float
    """
    How far short of the temperature joint's upper limit the pull ends, in radians.
    """

    pull_distance: float
    """
    How far the base backs off at most, in metres.
    """

    pull_speed: float
    """
    How fast the base backs off, in metres per second.
    """

    def create_goal(self) -> StatechartNode:
        world_T_base = self.robot.root.global_pose.to_np().copy()
        world_T_base[:3, 3] -= self.pull_distance * world_T_base[:3, 0]
        return Parallel(
            name="pull the lever with the base",
            nodes=[
                CartesianPose(
                    name="back off slowly",
                    kinematic_chain=KinematicChain(
                        root=self.world.root, tip=self.robot.root
                    ),
                    goal_pose=HomogeneousTransformationMatrix3Dimensional(
                        world_T_base, reference_frame=self.world.root
                    ).pose,
                    cruise_linear_velocity=self.pull_speed,
                ),
                JointPositionAtLeast(
                    name="lever swung to its end",
                    joint=self.temperature_joint,
                    position=self.temperature_joint.dof.limits.upper.position
                    - self.temperature_margin,
                ),
            ],
            minimum_success=1,
        )


@dataclass
class FingertipInFrontOfTheLeverBar:
    """
    Where the tool frame stands with the hand pointing at a faucet's lever, its fingers
    one above the other, the front of the lower fingertip in front of the lever's bar.
    """

    world_T_touch: np.ndarray
    """
    The tool frame with the fingertip a gap in front of the bar, in the world's root
    frame.
    """

    world_T_approach: np.ndarray
    """
    The tool frame further back towards the robot, in the world's root frame.
    """

    @classmethod
    def from_lever(
        cls,
        arm: Arm,
        handle: Body,
        lift_joint: ActiveConnection1DOF,
        bar_share: float,
        fingertip_gap: float,
        approach_distance: float,
    ) -> FingertipInFrontOfTheLeverBar:
        """
        :param arm: The arm whose fingertip touches the bar.
        :param handle: The faucet's lever.
        :param lift_joint: The joint the lever is lifted about.
        :param bar_share: How far up the bar the fingertip comes, as a share of the
            bar's length.
        :param fingertip_gap: How far the fingertip's collision stays in front of the
            bar's, in metres.
        :param approach_distance: How far further back towards the robot the approach
            lies, in metres.
        :return: The tool frame's poses, as the lever stands now.
        """
        faucet_handle = FaucetHandle.from_lift_joint(lift_joint, handle)
        bar = LeverBar.from_handle(handle)
        up = np.array([0.0, 0.0, 1.0])
        facing = faucet_handle.facing
        rotation = np.column_stack([up, np.cross(facing, up), facing])
        world_T_touch = np.eye(4)
        world_T_touch[:3, :3] = rotation
        world_T_touch[:3, 3] = (
            bar.point_up_the_bar(bar_share)
            - (bar.radius + fingertip_gap) * facing
            - rotation @ FingerExtents.from_arm(arm).front_of_the_lower_fingertip()
        )
        world_T_approach = world_T_touch.copy()
        world_T_approach[:3, 3] -= approach_distance * facing
        return cls(world_T_touch=world_T_touch, world_T_approach=world_T_approach)


@dataclass(eq=False, repr=False, kw_only=True)
class PointTheHandAtTheLeverAction(ReachThroughFreeSpaceAction):
    """
    Leads the hand through the free space to the approach of its
    :class:`FingertipInFrontOfTheLeverBar`, pointing at a faucet's lever with its fingers
    one above the other.
    """

    handle: Body
    """
    The faucet's lever.
    """

    lift_joint: ActiveConnection1DOF
    """
    The joint the lever is lifted about.
    """

    bar_share: float
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    fingertip_gap: float
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    approach_distance: float
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    def tool_goal(self) -> Pose3Dimensional:
        """
        Differs from :meth:`ReachThroughFreeSpaceAction.tool_goal` in finding the
        approach from the fingers as they stand when the reach begins.
        """
        fingertip = FingertipInFrontOfTheLeverBar.from_lever(
            self.arm,
            self.handle,
            self.lift_joint,
            self.bar_share,
            self.fingertip_gap,
            self.approach_distance,
        )
        return HomogeneousTransformationMatrix3Dimensional(
            fingertip.world_T_approach, reference_frame=self.world.root
        ).pose


@dataclass(eq=False, repr=False, kw_only=True)
class PushTheFaucetLeverWithTheBaseAction(WorksCloseToTheFaucetLever, GoalAction):
    """
    Drives the base forward slowly, every other joint of the robot held where it stands,
    the hand in front of a faucet's lever pushing the lever away from the robot, until
    the lever is swung to a position of its temperature joint or the base went a
    distance.
    """

    temperature_joint: ActiveConnection1DOF
    """
    The joint the lever is swung about to choose the water's temperature; pushing the
    lever away from the robot moves it towards its lower limit.
    """

    temperature_goal: float
    """
    The position of the temperature joint at or below which the push ends, in radians.
    """

    push_distance: float
    """
    How far the base drives at most, in metres.
    """

    push_speed: float
    """
    How fast the base drives, in metres per second.
    """

    base_buffer: float
    """
    How far the robot's bodies other than the arm keep from everything else, in metres.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        Differs from :meth:`WorksCloseToTheFaucetLever.create_temporary_collision_rules`
        in also letting the robot's bodies other than the arm come within
        :attr:`base_buffer` of everything else.
        """
        robot = set(self.robot.bodies)
        arm = set(self.arm.bodies_with_collision)
        return [
            AvoidCollisionBetweenGroups(
                body_group_a=[
                    body for body in self.robot.bodies_with_collision if body not in arm
                ],
                body_group_b=[
                    body
                    for body in self.world.bodies_with_collision
                    if body not in robot and body is not self.handle
                ],
                buffer_zone_distance=self.base_buffer,
            ),
            *super().create_temporary_collision_rules(),
        ]

    def create_goal(self) -> StatechartNode:
        world_T_base = self.robot.root.global_pose.to_np().copy()
        world_T_base[:3, 3] += self.push_distance * world_T_base[:3, 0]
        held = [
            connection
            for connection in self.robot.connections
            if isinstance(connection, ActiveConnection1DOF)
        ]
        drive = Parallel(
            name="drive forward with every other joint held",
            nodes=[
                CartesianPose(
                    name="drive forward slowly",
                    kinematic_chain=KinematicChain(
                        root=self.world.root, tip=self.robot.root
                    ),
                    goal_pose=HomogeneousTransformationMatrix3Dimensional(
                        world_T_base, reference_frame=self.world.root
                    ).pose,
                    cruise_linear_velocity=self.push_speed,
                ),
                JointPositionList(
                    name="every other joint held",
                    goal_state=JointState(
                        connections=held,
                        target_values=[connection.position for connection in held],
                    ),
                ),
            ],
        )
        return Parallel(
            name="push the lever with the base",
            nodes=[
                drive,
                JointPositionAtMost(
                    name="lever swung far enough",
                    joint=self.temperature_joint,
                    position=self.temperature_goal,
                ),
            ],
            minimum_success=1,
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheHandAwayFromTheLeverBarAction(
    WorksCloseToTheFaucetLever, SequentialAction
):
    """
    Slides the hand straight right, away from a faucet's lever, and then straight back
    towards the robot, away from the wall, the base carrying it.
    """

    slide_distance: float
    """
    How far the hand slides right, in metres.
    """

    back_distance: float
    """
    How far the hand then comes back towards the robot, in metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        world_T_out = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_out[:3, 3] += self.slide_distance * handle.push
        world_T_back = world_T_out.copy()
        world_T_back[:3, 3] -= self.back_distance * handle.facing
        return [
            self.tool_goal_with_the_arm_held(world_T_out),
            self.tool_goal_with_the_arm_held(world_T_back),
        ]


# %% moving the faucet's handle with a finger


@dataclass(eq=False, repr=False, kw_only=True)
class FaucetMovedWithAFingerAction(WorksAtTheSink, ABC):
    """
    An action that stands in front of a faucet's handle and moves the handle with one
    finger.
    """

    handle: Body
    """
    The faucet's handle.
    """

    lift_joint: ActiveConnection1DOF
    """
    The joint the handle is lifted about.
    """

    stand_distance: float = 0.815
    """
    How far in front of the front of the handle's collision the robot's root stands, in
    metres.
    """

    stand_sideways_offset: float = 0.0
    """
    How far along the push from the middle of the handle the robot's root stands, in
    metres.
    """

    def create_navigation_in_front_of_the_handle(self) -> NavigateAction:
        """
        :return: A new action driving the robot to stand in front of the handle, facing
            it.
        """
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        return NavigateAction(
            planar_goal_pose=Pose2Dimensional.from_pose(
                pose=HomogeneousTransformationMatrix3Dimensional(
                    handle.standing_pose_in_front(
                        self.stand_distance, self.stand_sideways_offset
                    ),
                    reference_frame=self.world.root,
                ).pose
            )
        )

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the sink's bodies, the handle and
            the spout among them, from one step to the next.
        """
        return [
            AllowCollisionBetweenGroups(
                body_group_a=list(self.arm.end_effector.bodies_with_collision),
                body_group_b=self.sink_bodies,
            )
        ]

    def faucet_is_on(self) -> FaucetIsOn:
        """
        :return: The statement that the water runs.
        """
        return FaucetIsOn(lift_joint=variable(ActiveConnection1DOF, [self.lift_joint]))


# %% turning the faucet on with a finger


@dataclass(eq=False, repr=False, kw_only=True)
class TurnOnTheFaucetWithAFingerAction(FaucetMovedWithAFingerAction):
    """
    Stands in front of a faucet's handle, lowers the torso, opens the gripper, puts one
    finger beside the handle and pushes the handle up with it until the water runs.
    """

    temperature_joint: ActiveConnection1DOF
    """
    The joint the handle is swung about to choose the water's temperature.
    """

    stand_distance: float = 0.848
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_distance`.
    """

    stand_sideways_offset: float = 0.035
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_sideways_offset`.
    """

    torso_state: TorsoState = TorsoState.LOW
    """
    Where the torso is moved before the arm reaches.
    """

    finger_gap: float = 0.011
    """
    See :attr:`PutAFingerBesideTheFaucetHandleAction.finger_gap`.
    """

    contact_height_share: float = 0.872
    """
    See :attr:`PutAFingerBesideTheFaucetHandleAction.contact_height_share`.
    """

    insertion_depth: float = 0.04
    """
    See :attr:`PutAFingerBesideTheFaucetHandleAction.insertion_depth`.
    """

    approach_distance: float = 0.122
    """
    See :attr:`PutAFingerBesideTheFaucetHandleAction.approach_distance`.
    """

    placement_tolerance: float = 0.02
    """
    How close the tool frame has to come to where it is led in front of the handle and
    beside it, in metres.
    """

    placement_orientation_tolerance: float = 0.35
    """
    How far the tool frame may stay turned away from facing the handle there, in
    radians; the wrist may not turn far enough to face it squarely.
    """

    push_distance: float = 0.1
    """
    See :attr:`PushTheFaucetHandleAction.push_distance`.
    """

    lift_goal: float = 0.47
    """
    How far the handle is to be lifted, in radians; the water runs above 0.4 rad, and
    the handle stops at 0.5 rad.
    """

    temperature_tolerance: float = 0.02
    """
    How far the handle may be swung about :attr:`temperature_joint` meanwhile, in
    radians.
    """

    temperature_at_the_start: float = field(init=False, default=0.0)
    """
    Where :attr:`temperature_joint` stood when the action started.
    """

    def on_start(self) -> None:
        super().on_start()
        self.temperature_at_the_start = JointReading(self.world).position(
            self.temperature_joint
        )

    def preconditions(self) -> ConditionType:
        return and_(
            not_(self.faucet_is_on()),
            self.hand_is_outside_the_basin(),
            not_(
                self.space_for_the_finger().occupied(
                    self.world, [*self.robot.bodies, *self.sink_bodies]
                )
            ),
        )

    def space_for_the_finger(self) -> SpaceInTheWorld:
        """
        :return: The space beside the handle the finger comes into: as thick as the
            finger, :attr:`finger_gap` from the handle, from its
            front to :attr:`insertion_depth` beyond it, at the height the finger comes
            in.
        """
        handle = FaucetHandle.from_lift_joint(self.lift_joint, self.handle)
        finger = FingerExtents.from_arm(self.arm).extents
        thickness = max(extent.upper[0] - extent.lower[0] for extent in finger)
        height = max(extent.upper[1] - extent.lower[1] for extent in finger)
        extent = handle.extent
        lower = np.array(
            [
                extent.lower[0] - self.finger_gap - thickness,
                extent.lower[1],
                extent.lower[2]
                + self.contact_height_share * (extent.upper[2] - extent.lower[2])
                - height / 2,
            ]
        )
        size = np.array([thickness, self.insertion_depth, height])
        return SpaceInTheWorld.from_middle(
            handle.point(lower + size / 2), handle.axes.T, size, self.world
        )

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        gripper = self.arm.end_effector
        return [
            self.create_navigation_in_front_of_the_handle(),
            MoveTorsoAction(torso_state=self.torso_state),
            SetGripperAction(
                gripper_configuration=gripper.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            a(PutAFingerBesideTheFaucetHandleAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                finger_gap=self.finger_gap,
                contact_height_share=self.contact_height_share,
                insertion_depth=self.insertion_depth,
                approach_distance=self.approach_distance,
                position_threshold=self.placement_tolerance,
                orientation_threshold=self.placement_orientation_tolerance,
            ),
            a(PushTheFaucetHandleAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                lift_goal=self.lift_goal,
                push_distance=self.push_distance,
            ),
            FunctionCall(
                name="check the water runs",
                function=self.raise_unless_the_water_runs_as_it_did,
            ),
        ]

    def raise_unless_the_water_runs_as_it_did(self) -> None:
        """
        :raises FaucetNotTurnedOn: If the handle stands short of :attr:`lift_goal`.
        :raises LeverSwungAside: If the handle was swung about :attr:`temperature_joint`
            by more than :attr:`temperature_tolerance`.
        """
        reading = JointReading(self.world)
        lift = reading.position(self.lift_joint)
        if lift < self.lift_goal:
            raise FaucetNotTurnedOn(
                lift_joint=self.lift_joint, position=lift, goal=self.lift_goal
            )
        change = (
            reading.position(self.temperature_joint) - self.temperature_at_the_start
        )
        if abs(change) > self.temperature_tolerance:
            raise LeverSwungAside(
                joint=self.temperature_joint,
                change=change,
                tolerance=self.temperature_tolerance,
            )


# %% turning the faucet off with a finger


@dataclass(eq=False, repr=False, kw_only=True)
class TurnOffTheFaucetWithAFingerAction(FaucetMovedWithAFingerAction):
    """
    Stands in front of a faucet's lever, opens the gripper, puts the lower finger beside
    the lever's bar and pushes the bar down with it until the water stops, then pulls
    the hand back and leaves the sink.
    """

    bar_share: float = 0.85
    """
    See :attr:`PutTheLowerFingerBesideTheLeverBarAction.bar_share`; lower down, the hand
    comes to rest on the disc at the lever's pivot and jams there while pushing.
    """

    finger_gap: float = 0.01
    """
    See :attr:`PutTheLowerFingerBesideTheLeverBarAction.finger_gap`.
    """

    approach_distance: float = 0.13
    """
    See :attr:`PutTheLowerFingerBesideTheLeverBarAction.approach_distance`.
    """

    push_distance: float = 0.06
    """
    See :attr:`PushTheFaucetHandleDownAction.push_distance`.
    """

    lowered_goal: float = 0.005
    """
    How far down the lever is to be lowered, in radians of lift; the water stops at or
    below 0.4 rad, and the lever stops at 0 rad.
    """

    retreat_distance: float = 0.13
    """
    See :attr:`PullTheHandBackFromTheFaucetHandleAction.retreat_distance`.
    """

    def preconditions(self) -> ConditionType:
        return and_(self.faucet_is_on(), self.hand_is_outside_the_basin())

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        gripper = self.arm.end_effector
        return [
            self.create_navigation_in_front_of_the_handle(),
            SetGripperAction(
                gripper_configuration=gripper.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            a(PutTheLowerFingerBesideTheLeverBarAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                bar_share=self.bar_share,
                finger_gap=self.finger_gap,
                approach_distance=self.approach_distance,
            ),
            a(PushTheFaucetHandleDownAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                lowered_goal=self.lowered_goal,
                push_distance=self.push_distance,
            ),
            FunctionCall(
                name="check the water stopped",
                function=self.raise_unless_the_lever_is_down,
            ),
            a(PullTheHandBackFromTheFaucetHandleAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                retreat_distance=self.retreat_distance,
            ),
            Deferred(
                name="leave the sink",
                task=LeaveTheSinkAction(arm=self.arm, basin=self.basin),
            ),
        ]

    def raise_unless_the_lever_is_down(self) -> None:
        """
        :raises FaucetNotTurnedOff: If the lever stands above :attr:`lowered_goal`.
        """
        lift = JointReading(self.world).position(self.lift_joint)
        if lift > self.lowered_goal:
            raise FaucetNotTurnedOff(
                lift_joint=self.lift_joint, position=lift, goal=self.lowered_goal
            )


# %% swinging the faucet's lever with the base


@dataclass(eq=False, repr=False, kw_only=True)
class SwingsTheFaucetLeverWithTheBase(FaucetMovedWithAFingerAction, ABC):
    """
    Stands in front of a faucet's lever, puts a finger against the lever's bar and
    swings the lever about its temperature joint by moving the base, then takes the hand
    away and leaves the sink.
    """

    temperature_joint: ActiveConnection1DOF
    """
    The joint the lever is swung about to choose the water's temperature.
    """

    small_buffer: float = 0.003
    """
    See :attr:`WorksCloseToTheFaucetLever.small_buffer`.
    """

    @abstractmethod
    def swing_goal(self) -> float:
        """
        :return: The position of the temperature joint the lever is swung to, in
            radians.
        """

    @abstractmethod
    def is_swung_far_enough(self, position: float) -> bool:
        """
        :param position: Where the temperature joint stands, in radians.
        :return: Whether that is :meth:`swing_goal` or beyond it.
        """

    @abstractmethod
    def create_steps_away_from_the_lever(self) -> list[StatechartNode | Match]:
        """
        :return: New nodes taking the hand away from the swung lever.
        """

    def preconditions(self) -> ConditionType:
        return self.hand_is_outside_the_basin()

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        Differs from
        :meth:`FaucetMovedWithAFingerAction.create_temporary_collision_rules` in
        allowing the gripper to touch only the lever, from one step to the next.
        """
        return [
            AllowCollisionBetweenGroups(
                body_group_a=list(self.arm.end_effector.bodies_with_collision),
                body_group_b=[self.handle],
            )
        ]

    def create_steps_leaving_the_lever(self) -> list[StatechartNode | Match]:
        """
        :return: New nodes checking that the lever is swung far enough, taking the hand
            away from it and leaving the sink.
        """
        return [
            FunctionCall(
                name="check the lever is swung far enough",
                function=self.raise_unless_the_lever_is_swung_far_enough,
            ),
            *self.create_steps_away_from_the_lever(),
            Deferred(
                name="leave the sink",
                task=LeaveTheSinkAction(arm=self.arm, basin=self.basin),
            ),
        ]

    def raise_unless_the_lever_is_swung_far_enough(self) -> None:
        """
        :raises LeverNotSwungFarEnough: If the lever stands short of
            :meth:`swing_goal`.
        """
        position = JointReading(self.world).position(self.temperature_joint)
        if self.is_swung_far_enough(position):
            return
        raise LeverNotSwungFarEnough(
            temperature_joint=self.temperature_joint,
            position=position,
            goal=self.swing_goal(),
        )


# %% turning the water hot with a finger


@dataclass(eq=False, repr=False, kw_only=True)
class TurnTheWaterHotWithAFingerAction(SwingsTheFaucetLeverWithTheBase):
    """
    Stands in front of a faucet's lever, opens the gripper, slides the lower finger in
    behind the lever's bar from the right and backs the base off until the lever is
    swung towards the robot, to hot, then slides the hand out and leaves the sink.

    .. warning:: Sliding the finger in may push the lever down far enough to stop the
        water; :class:`TurnOnTheFaucetWithAFingerAction` lifts it again.
    """

    stand_distance: float = 0.802
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_distance`.
    """

    stand_sideways_offset: float = -0.01
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_sideways_offset`.
    """

    bar_share: float = 0.506
    """
    See :attr:`PutTheLowerFingerBehindTheLeverBarAction.bar_share`.
    """

    finger_gap: float = 0.002
    """
    See :attr:`PutTheLowerFingerBehindTheLeverBarAction.finger_gap`.
    """

    approach_distance: float = 0.126
    """
    See :attr:`PutTheLowerFingerBehindTheLeverBarAction.approach_distance`.
    """

    temperature_margin: float = 0.01
    """
    How far short of the temperature joint's upper limit the swing ends, in radians.
    """

    pull_distance: float = 0.139
    """
    See :attr:`PullTheFaucetLeverWithTheBaseAction.pull_distance`.
    """

    pull_speed: float = 0.01
    """
    See :attr:`PullTheFaucetLeverWithTheBaseAction.pull_speed`.
    """

    slide_distance: float = 0.157
    """
    See :attr:`PullTheHandAwayFromTheLeverBarAction.slide_distance`.
    """

    back_distance: float = 0.094
    """
    See :attr:`PullTheHandAwayFromTheLeverBarAction.back_distance`.
    """

    def swing_goal(self) -> float:
        return (
            self.temperature_joint.dof.limits.upper.position - self.temperature_margin
        )

    def is_swung_far_enough(self, position: float) -> bool:
        return position >= self.swing_goal()

    def create_steps_away_from_the_lever(self) -> list[StatechartNode | Match]:
        return [
            a(PullTheHandAwayFromTheLeverBarAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                small_buffer=self.small_buffer,
                slide_distance=self.slide_distance,
                back_distance=self.back_distance,
            )
        ]

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        gripper = self.arm.end_effector
        return [
            self.create_navigation_in_front_of_the_handle(),
            SetGripperAction(
                gripper_configuration=gripper.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            a(PutTheLowerFingerBehindTheLeverBarAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                small_buffer=self.small_buffer,
                bar_share=self.bar_share,
                finger_gap=self.finger_gap,
                approach_distance=self.approach_distance,
            ),
            a(PullTheFaucetLeverWithTheBaseAction)(
                arm=self.arm,
                handle=self.handle,
                lift_joint=self.lift_joint,
                small_buffer=self.small_buffer,
                temperature_joint=self.temperature_joint,
                temperature_margin=self.temperature_margin,
                pull_distance=self.pull_distance,
                pull_speed=self.pull_speed,
            ),
            *self.create_steps_leaving_the_lever(),
        ]


# %% turning the water cold with a finger


@dataclass(eq=False, repr=False, kw_only=True)
class TurnTheWaterColdWithAFingerAction(SwingsTheFaucetLeverWithTheBase):
    """
    Stands in front of and to the right of a faucet's lever, opens the gripper, reaches
    through the free space to point the hand at the lever, fingers one above the other,
    and drives the base forward, every other joint held, until the front of the lower
    fingertip has pushed the lever away from the robot far enough for the water to run
    cold, then backs the base off and leaves the sink.

    Pointing the hand at the lever and the push depend on where the robot stands, so
    they are :class:`Deferred`, created once the steps before them ended; as statements
    their trials would run the push in a world without contact, where the lever never
    swings.
    """

    stand_distance: float = 0.836
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_distance`.
    """

    stand_sideways_offset: float = 0.305
    """
    See :attr:`FaucetMovedWithAFingerAction.stand_sideways_offset`.
    """

    bar_share: float = 0.866
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    fingertip_gap: float = 0.005
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    approach_distance: float = 0.094
    """
    See :meth:`FingertipInFrontOfTheLeverBar.from_lever`.
    """

    reach_buffer: float = 0.005
    """
    How far the robot keeps from everything else on its way to point the hand at the
    lever, in metres; at the usual distance the base stands too far back for the arm.
    """

    cold_share: float = 0.4
    """
    How far along the temperature joint's range the water still runs cold, as a share of
    the range; RoboCasa's own threshold.
    """

    cold_margin: float = 0.02
    """
    How far beyond :attr:`cold_share` the lever is pushed, in radians.
    """

    push_distance: float = 0.199
    """
    See :attr:`PushTheFaucetLeverWithTheBaseAction.push_distance`.
    """

    push_speed: float = 0.01
    """
    See :attr:`PushTheFaucetLeverWithTheBaseAction.push_speed`.
    """

    base_buffer: float = 0.005
    """
    See :attr:`PushTheFaucetLeverWithTheBaseAction.base_buffer`.
    """

    retreat_distance: float = 0.101
    """
    How far the base backs off from the lever once it is pushed, in metres.
    """

    def swing_goal(self) -> float:
        limits = self.temperature_joint.dof.limits
        return (
            limits.lower.position
            + self.cold_share * (limits.upper.position - limits.lower.position)
            - self.cold_margin
        )

    def is_swung_far_enough(self, position: float) -> bool:
        return position <= self.swing_goal()

    def create_steps_away_from_the_lever(self) -> list[StatechartNode | Match]:
        # Trying it first in a copy of the world would fail on the finger at the lever.
        return [
            Deferred(
                name="back off from the lever",
                task=BackOffAction(distance=self.retreat_distance),
            )
        ]

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        gripper = self.arm.end_effector
        return [
            self.create_navigation_in_front_of_the_handle(),
            SetGripperAction(
                gripper_configuration=gripper.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            Deferred(
                name="point the hand at the lever",
                task=PointTheHandAtTheLeverAction(
                    goal=None,
                    arm=self.arm,
                    handle=self.handle,
                    lift_joint=self.lift_joint,
                    bar_share=self.bar_share,
                    fingertip_gap=self.fingertip_gap,
                    approach_distance=self.approach_distance,
                    surroundings_buffer=self.reach_buffer,
                ),
            ),
            Deferred(
                name="push the lever with the base",
                task=PushTheFaucetLeverWithTheBaseAction(
                    arm=self.arm,
                    handle=self.handle,
                    lift_joint=self.lift_joint,
                    small_buffer=self.small_buffer,
                    temperature_joint=self.temperature_joint,
                    temperature_goal=self.swing_goal(),
                    push_distance=self.push_distance,
                    push_speed=self.push_speed,
                    base_buffer=self.base_buffer,
                ),
            ),
            *self.create_steps_leaving_the_lever(),
        ]


# %% turning the spout with the side of the gripper


@dataclass
class SpoutBar:
    """
    The level bar of a faucet's spout, the longest level cylinder of the spout's
    collision, as it stands.
    """

    end: np.ndarray
    """
    The middle of the bar's free end, in the world's root frame.
    """

    outward: np.ndarray
    """
    The level direction along the bar towards its free end, away from the post the spout
    turns on, in the world's root frame.
    """

    radius: float
    """
    How thick the bar is from its middle line, in metres.
    """

    turning: np.ndarray
    """
    The level direction the bar's end moves in while the spout's joint position grows,
    in the world's root frame.
    """

    @classmethod
    def from_spout(
        cls, spout: Body, spout_joint: ActiveConnection1DOF, level_share: float = 0.5
    ) -> SpoutBar:
        """
        :param spout: A faucet's spout.
        :param spout_joint: The joint it turns about.
        :param level_share: How far at most a cylinder's axis may rise, as the share of
            its length, for the cylinder to count as level.
        :return: Its bar, as it stands now.
        :raises SpoutHasNoBar: If the spout's collision holds no level cylinder.
        """
        world_T_spout = spout.global_pose.to_np()
        cylinders = [
            (world_T_spout @ shape.origin.to_np(), shape)
            for shape in spout.collision.shapes
            if isinstance(shape, Cylinder)
        ]
        level = [
            (world_T_cylinder, shape)
            for world_T_cylinder, shape in cylinders
            if abs(world_T_cylinder[2, 2]) < level_share
        ]
        if not level:
            raise SpoutHasNoBar(spout=spout)
        world_T_bar, bar = max(level, key=lambda pair: pair[1].height)
        world_T_joint_parent = spout_joint.parent.global_pose.to_np()
        joint_axis = (
            world_T_joint_parent[:3, :3]
            @ spout_joint.parent_T_connection_expression.to_np()[:3, :3]
            @ spout_joint.screw_axis.unit_direction.to_np()[:3]
        )
        world_P_joint = (
            world_T_joint_parent @ spout_joint.parent_T_connection_expression.to_np()
        )[:3, 3]
        axis = world_T_bar[:3, 2].copy()
        axis[2] = 0.0
        axis = axis / np.linalg.norm(axis)
        middle = world_T_bar[:3, 3]
        outward = axis if (middle - world_P_joint) @ axis > 0.0 else -axis
        turning = np.cross(joint_axis, outward)
        turning[2] = 0.0
        return cls(
            end=middle + bar.height / 2 * outward,
            outward=outward,
            radius=bar.width / 2,
            turning=turning / np.linalg.norm(turning),
        )

    def push_direction(self, joint_position: float, goal_position: float) -> np.ndarray:
        """
        :param joint_position: Where the spout's joint stands.
        :param goal_position: Where it is to be turned to.
        :return: The level direction the bar's end is pushed in to turn the spout there.
        """
        return self.turning if goal_position >= joint_position else -self.turning


@dataclass(eq=False, repr=False, kw_only=True)
class TouchesTheSpoutBar(MovesToolCenterPoint, ABC):
    """
    An action whose gripper comes against the bar of a faucet's spout, the base, torso
    and arm moving it together.
    """

    arm: Arm
    """
    The arm whose gripper touches the bar.
    """

    spout: Body
    """
    The faucet's spout.
    """

    spout_joint: ActiveConnection1DOF
    """
    The joint the spout turns about.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the spout and what stands around
            it.
        """
        return [AllowCollisionForEndEffector(end_effector=self.arm.end_effector)]

    def tool_goal_shifted_by(self, shifts: list[np.ndarray]) -> list[StatechartNode]:
        """
        :param shifts: Straight moves of the tool frame, one after another, in the
            world's root frame.
        :return: New goals moving the tool frame by them, turned as it is now.
        """
        world_T_tool = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        goals = []
        for shift in shifts:
            world_T_tool = world_T_tool.copy()
            world_T_tool[:3, 3] += shift
            goals.append(
                self.tool_center_point_goal(
                    target=HomogeneousTransformationMatrix3Dimensional(
                        world_T_tool, reference_frame=self.world.root
                    ).pose,
                    arm=self.arm,
                    in_a_straight_line=True,
                )
            )
        return goals


@dataclass(eq=False, repr=False, kw_only=True)
class PressTheGripperAgainstTheSpoutBarAction(TouchesTheSpoutBar, SequentialAction):
    """
    Moves the gripper, standing beside the bar of a faucet's spout, straight sideways
    until its side presses against the bar, on the side the bar is pushed from.
    """

    goal_position: float
    """
    The position the spout is to be turned to, which decides the side pressed.
    """

    distance: float
    """
    How far the gripper moves, in metres: the gap to the bar and how far it presses in.
    """

    def create_steps(self) -> list[StatechartNode]:
        bar = SpoutBar.from_spout(self.spout, self.spout_joint)
        push = bar.push_direction(self.spout_joint.position, self.goal_position)
        return self.tool_goal_shifted_by([self.distance * push])


@dataclass(eq=False, repr=False, kw_only=True)
class TakeTheGripperOffTheSpoutBarAction(TouchesTheSpoutBar, SequentialAction):
    """
    Moves the gripper, pressed against the bar of a faucet's spout, straight off the
    bar's side and then out along the bar past its end.
    """

    pushed_as_the_joint_grows: bool
    """
    Whether the bar was pushed the way its end moves while the joint position grows,
    which decides the side the gripper is on.
    """

    release_distance: float
    """
    How far the gripper moves off the bar's side, in metres.
    """

    exit_distance: float
    """
    How far the gripper then moves out along the bar, in metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        bar = SpoutBar.from_spout(self.spout, self.spout_joint)
        push = bar.turning if self.pushed_as_the_joint_grows else -bar.turning
        return self.tool_goal_shifted_by(
            [-self.release_distance * push, self.exit_distance * bar.outward]
        )


@dataclass(eq=False, repr=False, kw_only=True)
class TurnTheSpoutWithTheGripperAction(WorksAtTheSink):
    """
    Stands in front of a faucet's spout, to the side its bar is pushed from, leads the
    level gripper, fingers one above the other, along a path through free space beside
    the bar near its end, presses the gripper's side against the bar and turns the spout
    to a position with the gripper following the bar round; then takes the gripper off
    the bar and leaves the sink.

    The steps after standing depend on where the robot stands and how far the spout
    turned, so they are :class:`Deferred`.
    """

    spout: Body
    """
    The faucet's spout.
    """

    spout_joint: ActiveConnection1DOF
    """
    The joint the spout turns about.
    """

    goal_position: float
    """
    The position the spout is turned to, in radians.
    """

    stand_distance: float = 0.854
    """
    How far out along the bar from its end the robot's root stands, in metres.
    """

    stand_sideways_offset: float = 0.1
    """
    How far from the bar's end, against the push, the robot's root stands, in metres.
    """

    inset: float = 0.068
    """
    How far in from the bar's end, along the bar, the tool frame comes beside it, in
    metres.
    """

    approach_gap: float = 0.04
    """
    The gap between the gripper's side and the bar where the gripper comes beside it, in
    metres.
    """

    press_depth: float = 0.015
    """
    How far the gripper presses beyond where the bounding box of its collision would
    touch the bar, in metres; the box reaches wider than the gripper at the bar's
    height.
    """

    path_clearance: float = 0.02
    """
    How far the path beside the bar keeps the tool frame from everything else, in
    metres.
    """

    reach_buffer: float = 0.005
    """
    How far the robot keeps from everything else on its way beside the bar, in metres;
    at the usual distance the wall cabinet above the spout holds the wrist back.
    """

    threshold: float = 0.02
    """
    How close the spout has to come to :attr:`goal_position`, in radians.
    """

    release_distance: float = 0.04
    """
    See :attr:`TakeTheGripperOffTheSpoutBarAction.release_distance`.
    """

    exit_distance: float = 0.08
    """
    See :attr:`TakeTheGripperOffTheSpoutBarAction.exit_distance`.
    """

    def preconditions(self) -> ConditionType:
        return self.hand_is_outside_the_basin()

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the sink's bodies, the spout
            among them, from one step to the next.
        """
        return [
            AllowCollisionBetweenGroups(
                body_group_a=list(self.arm.end_effector.bodies_with_collision),
                body_group_b=self.sink_bodies,
            )
        ]

    def push_direction(self) -> np.ndarray:
        """
        :return: The level direction the bar's end is pushed in, as the spout stands
            now.
        """
        bar = SpoutBar.from_spout(self.spout, self.spout_joint)
        return bar.push_direction(self.spout_joint.position, self.goal_position)

    def standing_pose(self) -> Pose3Dimensional:
        """
        :return: Where the robot's root stands, facing along the bar towards the spout's
            post.
        """
        bar = SpoutBar.from_spout(self.spout, self.spout_joint)
        forward = -bar.outward
        world_T_root = np.eye(4)
        world_T_root[:3, 0] = forward
        world_T_root[:3, 1] = np.cross([0.0, 0.0, 1.0], forward)
        world_T_root[:3, 3] = (
            bar.end
            + self.stand_distance * bar.outward
            - self.stand_sideways_offset * self.push_direction()
        )
        world_T_root[2, 3] = 0.0
        return HomogeneousTransformationMatrix3Dimensional(
            world_T_root, reference_frame=self.world.root
        ).pose

    def beside_the_bar(self) -> Pose3Dimensional:
        """
        :return: The tool frame goal beside the bar near its end, gripper level and
            pointing along the bar towards the post, fingers one above the other,
            :attr:`approach_gap` between the gripper's side and the bar.
        """
        bar = SpoutBar.from_spout(self.spout, self.spout_joint)
        push = self.push_direction()
        gripper = self.arm.end_effector
        frame = ApproachFrame(
            position=bar.end - self.inset * bar.outward,
            approach=-bar.outward,
            closing=np.array([0.0, 0.0, 1.0]),
        ).in_reference_frame(self.world.root)
        world_T_tool = (
            self.world.transform(
                spatial_object=gripper.tool_frame_goal_for_grasp(grasp_pose=frame.pose),
                target_frame=self.world.root,
            )
            .to_coordinate_change()
            .to_np()
        )
        push_in_the_tool = world_T_tool[:3, :3].T @ push
        side = max(
            Extent.from_body(body, gripper.tool_frame, push_in_the_tool[None]).upper[0]
            for body in gripper.bodies_with_collision
        )
        world_T_tool[:3, 3] -= (bar.radius + side + self.approach_gap) * push
        return HomogeneousTransformationMatrix3Dimensional(
            world_T_tool, reference_frame=self.world.root
        ).pose

    def create_steps_once_the_preconditions_hold(self) -> list[StatechartNode | Match]:
        return [
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_pose(pose=self.standing_pose())
            ),
            Deferred(
                name="beside the spout's bar",
                task=ReachThroughFreeSpaceAction(
                    goal=self.beside_the_bar(),
                    arm=self.arm,
                    clearance=self.path_clearance,
                    surroundings_buffer=self.reach_buffer,
                ),
            ),
            Deferred(
                name="press the gripper against the bar",
                task=PressTheGripperAgainstTheSpoutBarAction(
                    arm=self.arm,
                    spout=self.spout,
                    spout_joint=self.spout_joint,
                    goal_position=self.goal_position,
                    distance=self.approach_gap + self.press_depth,
                ),
            ),
            DriveJoint(
                name="turn the spout",
                tip_link=self.arm.end_effector.tool_frame,
                environment_link=self.spout,
                joint=self.spout_joint,
                goal_position=self.goal_position,
                threshold=self.threshold,
            ),
            FunctionCall(
                name="check the spout is turned",
                function=self.raise_unless_the_spout_is_turned,
            ),
            Deferred(
                name="take the gripper off the bar",
                task=TakeTheGripperOffTheSpoutBarAction(
                    arm=self.arm,
                    spout=self.spout,
                    spout_joint=self.spout_joint,
                    pushed_as_the_joint_grows=(
                        self.goal_position >= self.spout_joint.position
                    ),
                    release_distance=self.release_distance,
                    exit_distance=self.exit_distance,
                ),
            ),
            Deferred(
                name="leave the sink",
                task=LeaveTheSinkAction(arm=self.arm, basin=self.basin),
            ),
        ]

    def raise_unless_the_spout_is_turned(self) -> None:
        """
        :raises SpoutNotTurned: If the spout stands farther than :attr:`threshold` from
            :attr:`goal_position`.
        """
        position = JointReading(self.world).position(self.spout_joint)
        if abs(position - self.goal_position) <= self.threshold:
            return
        raise SpoutNotTurned(
            spout_joint=self.spout_joint, position=position, goal=self.goal_position
        )
