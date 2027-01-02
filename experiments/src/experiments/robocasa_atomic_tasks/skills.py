"""
The actions the PR2 performs RoboCasa's atomic tasks with, beyond those coraplex ships:
moving a fixture's mechanism by one of its parts to a given position, pressing and
pushing with the fingertips or with one finger of the open gripper, and standing
somewhere picked from a list of candidates.

Each comes with a counterpart that also walks the robot to a stand, picked among a
list of candidates, as is the grasp, by coraplex trying them, and then may lead the
gripper along a path through the kitchen's free space to where its last straight
approach begins.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from datetime import timedelta

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from coraplex.datastructures.trajectory import PoseTrajectory
from coraplex.querying.grasp_closeness import GraspCloseness
from coraplex.robot_plans.actions.base import GoalAction, SequentialAction
from coraplex.robot_plans.actions.core.container import (
    CloseAction,
    MovesContainerByItsHandle,
    OpenAction,
)
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import (
    FollowToolCenterPointPathAction,
)
from coraplex.robot_plans.mixins import (
    HasArmParameter,
    HasGraspApproach,
    HasGraspCandidateParameter,
    MovesToolCenterPoint,
    OperatesGripper,
)
from cramph.composites import Parallel
from cramph.data_types import ObservationStateValue
from cramph.monitors import CountSimulationTimeSeconds
from cramph.node import (
    CompositeNode,
    EndedByOwner,
    NodeArtifacts,
    StatechartNode,
    SucceedsOnObservingTrue,
)
from experiments.robocasa_atomic_tasks.exceptions import (
    NotBetweenTheFingers,
    NothingTouched,
)
from experiments.robocasa_atomic_tasks.free_space import FreeSpacePathPlanner
from experiments.robocasa_atomic_tasks.geometry import ApproachFrame, BodyBounds
from experiments.robocasa_atomic_tasks.grasps import KitchenGrasps
from giskardpy.motion_statechart.graph_node import MotionNodeArtifacts
from giskardpy.motion_statechart.mixins import HasTwoFingerGripperParameter
from giskardpy.motion_statechart.monitors.progress_monitors import (
    Stalled,
    StillProgressing,
)
from giskardpy.motion_statechart.tasks.cartesian_tasks import CartesianPose, HoldPose
from giskardpy.motion_statechart.tasks.grasped_mechanism import (
    ArticulateGraspedMechanism,
)
from giskardpy.motion_statechart.tasks.gripper import MoveGripper
from giskardpy.motion_statechart.tasks.joint_tasks import JointPositionList, JointState
from giskardpy.motion_statechart.weights import DefaultWeights
from krrood.entity_query_language.factories import a, flat_variable, variable
from krrood.entity_query_language.predicate import RenderedFields, SymbolicFunction
from krrood.entity_query_language.query.match import Match
from krrood.entity_query_language.verbalization.fragments.base import (
    VerbalizationFragment,
)
from krrood.entity_query_language.verbalization.vocabulary.parts_of_speech import (
    FunctionVerbalizationTemplates,
)
from krrood.patterns.classproperty import classproperty
import krrood.symbolic_math.symbolic_math as sm
from krrood.symbolic_math.symbolic_math import FloatVariable, trinary_logic_and
from semantic_digital_twin.adapters.multi_sim import MujocoSynchronizer
from semantic_digital_twin.collision_checking.collision_matrix import CollisionRule
from semantic_digital_twin.collision_checking.collision_rules import (
    AllowCollisionForEndEffector,
    AvoidCollisionBetweenGroups,
)
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.robots.robot_parts import Arm, EndEffector
from semantic_digital_twin.semantic_annotations.mixins import IsGraspable
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Handle,
    KnobWithHandle,
)
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Point3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.geometry import CoordinateBounds
from semantic_digital_twin.world_description.world_entity import (
    Body,
    KinematicStructureEntity,
)

# %% standing somewhere


@dataclass(eq=False, repr=False, kw_only=True)
class StandAction(NavigateAction):
    """
    Takes the robot to where it is to stand, as close as a base driven by its wheels'
    velocities settles in a physical simulation.
    """

    threshold: float = 0.03
    """
    How far the base may be from where it is to stand, in metres and in radians.
    """


# %% which grasps are tried from a stand


@dataclass(eq=False)
class GraspsClosestTo(SymbolicFunction):
    """
    The grasps of a list that are among the :attr:`number_of_grasps` closest to a
    standing position, in the order the list gives them, see
    :class:`~coraplex.querying.grasp_closeness.GraspCloseness`.
    """

    grasps: list[GraspCandidate]
    """
    The grasps, best first.
    """

    standing_position: Pose2Dimensional
    """
    Where the robot stands while taking one of the grasps, read when the grasps are
    chosen.
    """

    number_of_grasps: int | None = None
    """
    How many of the closest grasps are kept, all of them if None.
    """

    def __call__(self) -> list[GraspCandidate]:
        if self.number_of_grasps is None:
            return list(self.grasps)
        world = self.standing_position.reference_frame._world
        world_P_standing = world.transform(
            spatial_object=self.standing_position.pose, target_frame=world.root
        ).to_np()[:, 3]
        closest = sorted(
            self.grasps,
            key=lambda grasp: GraspCloseness.from_grasp(
                grasp=grasp,
                world_T_object=grasp.graspable.root.global_transform.to_np(),
                world_P_standing=world_P_standing,
            ),
        )[: self.number_of_grasps]
        return [grasp for grasp in self.grasps if grasp in closest]

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        """
        :param fields: The rendered fragment for each field.
        :return: The noun phrase *"the grasps closest to <standing position> of
            <grasps>"*.
        """
        return FunctionVerbalizationTemplates.possessive(
            cls, fields["grasps"], fields["standing_position"]
        )


# %% reaching through free space


@dataclass(eq=False, repr=False, kw_only=True)
class ReachThroughFreeSpaceAction(MovesToolCenterPoint, SequentialAction):
    """
    Leads the tool frame from where it is to a goal along a path through the free space
    around the two, turning it towards the goal's orientation on the way; straight to
    the goal where the straight way is free.
    """

    goal: Pose3Dimensional | None
    """
    The pose the tool frame is led to; ``None`` where :meth:`tool_goal` finds it
    only once the reach begins.
    """

    arm: Arm
    """
    The arm whose tool frame is led.
    """

    clearance: float = 0.05
    """
    How far the path keeps the tool frame from everything else, in metres.
    """

    waypoint_threshold: float = 0.03
    """
    How close the tool frame has to come to each point of the path, in metres.
    """

    surroundings_buffer: float | None = None
    """
    How far the whole robot keeps from everything else while the tool frame is led, in
    metres; ``None`` keeps the distances it usually keeps.
    """

    surroundings_touch_tolerance: float = 0.0
    """
    How deep the robot may brush everything else within :attr:`surroundings_buffer`
    before the reach counts as colliding, in metres.
    """

    def tool_goal(self) -> Pose3Dimensional:
        """
        :return: The pose the tool frame is led to.
        """
        return self.goal

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to come close to what it reaches for,
            after the robot is let come within :attr:`surroundings_buffer` of
            everything else.
        """
        allowance = AllowCollisionForEndEffector(end_effector=self.arm.end_effector)
        if self.surroundings_buffer is None:
            return [allowance]
        robot = set(self.robot.bodies)
        return [
            AvoidCollisionBetweenGroups(
                body_group_a=list(self.robot.bodies_with_collision),
                body_group_b=[
                    body
                    for body in self.world.bodies_with_collision
                    if body not in robot
                ],
                buffer_zone_distance=self.surroundings_buffer,
                violated_distance=-self.surroundings_touch_tolerance,
            ),
            allowance,
        ]

    def create_steps(self) -> list[StatechartNode]:
        world = self.world
        goal = self.tool_goal()
        world_T_start = self.arm.end_effector.tool_frame.global_pose.to_np()
        world_T_goal = (
            world.transform(spatial_object=goal, target_frame=world.root)
            .to_coordinate_change()
            .to_np()
        )
        path = FreeSpacePathPlanner(
            world=world, robot=self.robot, clearance=self.clearance
        ).path(world_T_start[:3, 3], world_T_goal[:3, 3])
        onto_the_goal = self.tool_center_point_goal(target=goal, arm=self.arm)
        if path is None or len(path) <= 2:
            return [onto_the_goal]
        lengths = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        turning = Slerp(
            [0.0, 1.0],
            Rotation.from_matrix([world_T_start[:3, :3], world_T_goal[:3, :3]]),
        )
        waypoints = []
        for point, length in zip(path[1:-1], lengths[1:-1]):
            world_T_waypoint = np.eye(4)
            world_T_waypoint[:3, :3] = turning(length / lengths[-1]).as_matrix()
            world_T_waypoint[:3, 3] = point
            waypoints.append(
                HomogeneousTransformationMatrix3Dimensional(
                    world_T_waypoint, reference_frame=world.root
                ).pose
            )
        return [
            FollowToolCenterPointPathAction(
                target_locations=PoseTrajectory(poses=waypoints),
                arm=self.arm,
                position_threshold=self.waypoint_threshold,
            ),
            onto_the_goal,
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class ReachAboveThePlacementAction(ReachThroughFreeSpaceAction):
    """
    Leads the tool frame, holding an object, through free space to above where a place
    puts the object down, where the place's own motions begin.
    """

    goal: Pose3Dimensional | None = None

    place: PlaceAction
    """
    The place whose start is reached.
    """

    def tool_goal(self) -> Pose3Dimensional:
        return self.place.release_of_the_current_grasp().retreat


@dataclass(kw_only=True, eq=False)
class MayReachThroughFreeSpace:
    """
    A step that walks the robot to a stand and acts from there, and may lead the
    gripper there along a path through free space first.
    """

    through_free_space: bool = False
    """
    Whether the gripper is led along a path through free space to where the action's
    own motions begin, rather than left to them alone.
    """

    def reaching(self, reach: Match) -> list[Match]:
        """
        :param reach: The statement of the reach through free space to where the action
            begins, grounded once the reach begins, so that its path sets off from where
            the tool frame then is.
        :return: The reach, if the step reaches through free space; nothing otherwise.
        """
        return [reach] if self.through_free_space else []


# %% moving a mechanism to a position


@dataclass(eq=False, repr=False, kw_only=True)
class MeasuredJointPosition(JointPositionList):
    """
    Differs from :class:`JointPositionList` in observing its goal as reached only once
    the physics of the MuJoCo model the world is synchronized with has moved the joints
    there, while the controller still drives the world's own positions of them.
    Without such a model it observes the world's positions, as the base does.
    """

    _synchronizer: MujocoSynchronizer | None = field(
        init=False, default=None, repr=False
    )
    """
    The synchronization with the MuJoCo model the positions are measured in.
    """

    _measured_positions: dict[ActiveConnection1DOF, FloatVariable] = field(
        init=False, default_factory=dict, repr=False
    )
    """
    The variable holding each joint's position as the physics last measured it.
    """

    def set_up(self) -> None:
        self._synchronizer = next(
            iter(
                MujocoSynchronizer.all_callbacks_of_this_type_from_world(
                    world=self.context.world
                )
            ),
            None,
        )
        if self._synchronizer is None:
            return
        self._measured_positions = {
            connection: FloatVariable(f"{self.name}/measured {connection.name}")
            for connection, _ in self.goal_state.items()
        }
        for variable in self._measured_positions.values():
            self.context.float_variable_data.register_expression(expression=variable)

    def build(self) -> MotionNodeArtifacts:
        """
        Differs from :meth:`JointPositionList.build` in observing the measured positions.
        """
        artifacts = super().build()
        if self._synchronizer is None:
            return artifacts
        measured_errors = [
            sm.abs(
                self.apply_limits_to_target(target=target, connection=connection)
                - self._measured_positions[connection]
            )
            for connection, target in self.goal_state.items()
        ]
        artifacts.observation = self.goal_reached_at(
            error=sm.max(sm.Vector(measured_errors))
        )
        return artifacts

    def on_tick(self) -> ObservationStateValue | None:
        for connection, variable in self._measured_positions.items():
            self.context.float_variable_data.set_value(
                expression=variable,
                value=self._synchronizer.simulated_position(connection=connection),
            )
        return None

    def read_position(self, *, connection: ActiveConnection1DOF) -> float:
        """
        Differs from :meth:`JointPositionList.read_position` in asking the physics where
        there is any.
        """
        if self._synchronizer is None:
            return super().read_position(connection=connection)
        return self._synchronizer.simulated_position(connection=connection)


@dataclass(eq=False, repr=False, kw_only=True)
class DriveJoint(EndedByOwner, CompositeNode):
    """
    Move one joint of the environment to a position while keeping the robot's tool
    frame fixed relative to a part the joint moves, as a hand holding or pushing that
    part would.

    Unlike
    :class:`~giskardpy.motion_statechart.tasks.grasped_mechanism.ArticulateGraspedMechanism`,
    the joint is named rather than taken to be the first one above the part.
    """

    tip_link: KinematicStructureEntity
    """
    The robot's tool frame.
    """

    environment_link: KinematicStructureEntity
    """
    The part the tool frame stays fixed to.
    """

    joint: ActiveConnection1DOF
    """
    The joint moved.
    """

    goal_position: float
    """
    The position the joint is moved to.
    """

    threshold: float = 0.01
    """
    How close the joint has to come to :attr:`goal_position`.
    """

    mechanism_weight: float = DefaultWeights.WEIGHT_BELOW_COLLISION_AVOIDANCE
    """
    Weight of the goal on the joint, see
    :attr:`~giskardpy.motion_statechart.tasks.grasped_mechanism.ArticulateGraspedMechanism.mechanism_weight`.
    """

    grasp_weight: float = DefaultWeights.WEIGHT_ABOVE_COLLISION_AVOIDANCE
    """
    Weight of the goal keeping the tool frame fixed to the part, see
    :attr:`~giskardpy.motion_statechart.tasks.grasped_mechanism.ArticulateGraspedMechanism.grasp_weight`.
    """

    def expand(self) -> None:
        self._add_children_to_statechart(
            nodes=[
                MeasuredJointPosition(
                    name="joint goal",
                    goal_state=JointState.from_mapping(
                        mapping={self.joint: self.goal_position}
                    ),
                    threshold=self.threshold,
                    weight=self.mechanism_weight,
                ),
                CartesianPose(
                    name="hold part",
                    kinematic_chain=KinematicChain(
                        root=self.environment_link, tip=self.tip_link
                    ),
                    goal_pose=Pose3Dimensional(reference_frame=self.tip_link),
                    weight=self.grasp_weight,
                ),
            ]
        )

    def build_artifacts(self) -> NodeArtifacts:
        """
        Observe the goal reached once the joint and the hold on the part both are.
        """
        return NodeArtifacts(
            observation=trinary_logic_and(
                *[node.observation_variable for node in self.nodes]
            )
        )


@dataclass(eq=False, repr=False, kw_only=True)
class HoldsBase(MovesToolCenterPoint, ABC):
    """
    An action that may keep the robot's base where it stands while it moves the tool
    center point, even where the robot otherwise moves its whole body.
    """

    def base_hold(self) -> HoldPose:
        """
        :return: A new task keeping the robot's base at the pose it has when the task
            starts.
        """
        return HoldPose(
            name="hold base",
            kinematic_chain=KinematicChain(root=self.world.root, tip=self.robot.root),
        )


@dataclass(eq=False, repr=False, kw_only=True)
class DrivesAJointByAPart(HoldsBase, ABC):
    """
    An action that moves a joint of the environment by a part the gripper holds or
    pushes.
    """

    def joint_drive(
        self,
        part: Body,
        arm: Arm,
        joint: ActiveConnection1DOF,
        goal_position: float,
        threshold: float,
        hold_base: bool,
    ) -> StatechartNode:
        """
        :param part: The part the gripper holds or pushes.
        :param arm: The arm whose gripper is on the part.
        :param joint: The joint moved.
        :param goal_position: The position the joint is moved to.
        :param threshold: How close the joint has to come to ``goal_position``.
        :param hold_base: Whether the base stands still while the joint moves, as for a
            knob turned by the wrist alone.
        :return: A new goal moving the joint while the gripper stays on the part.
        """
        drive = DriveJoint(
            tip_link=arm.end_effector.tool_frame,
            environment_link=part,
            joint=joint,
            goal_position=goal_position,
            threshold=threshold,
        )
        if not hold_base:
            return drive
        return Parallel(nodes=[drive, self.base_hold()])


@dataclass(eq=False, repr=False, kw_only=True)
class OperateMechanismAction(DrivesAJointByAPart, MovesContainerByItsHandle):
    """
    Takes hold of a part of a fixture, moves a joint the part hangs from to a position
    once the fingers have closed on it, lets go of the part and backs off it.
    """

    joint: ActiveConnection1DOF | None = None
    """
    The joint moved; the first one above the part if not given.
    """

    goal_position: float = 0.0
    """
    The position the joint is moved to.
    """

    threshold: float = 0.01
    """
    How close the joint has to come to :attr:`goal_position`.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the joint moves, see
    :meth:`DrivesAJointByAPart.joint_drive`.
    """

    settling_time: float = 0.0
    """
    How much simulated time, in seconds, the fingers are given to close on the part
    before the joint moves.
    """

    release_clearance: float = 0.12
    """
    The gap in metres between the part and the gripper once it has let go.
    """

    @property
    def mechanism(self) -> ActiveConnection1DOF:
        """
        Differs from :attr:`MovesContainerByItsHandle.mechanism` in being :attr:`joint`
        where one is given.
        """
        if self.joint is not None:
            return self.joint
        return super().mechanism

    def back_off_pose(
        self, *, grasp_pose: Pose3Dimensional, end_effector: EndEffector
    ) -> Pose3Dimensional:
        """
        Differs from :meth:`MovesContainerByItsHandle.back_off_pose` in clearing the
        part where it stands once the joint is at :attr:`goal_position`, stated relative
        to what the joint hangs from.
        """
        world = self.world
        joint = self.mechanism
        back_off = super().back_off_pose(
            grasp_pose=grasp_pose, end_effector=end_effector
        )
        with world.reset_state_context():
            joint.position = self.goal_position
            world_T_back_off = world.transform(
                spatial_object=back_off, target_frame=world.root
            )
        return world.transform(
            spatial_object=world_T_back_off, target_frame=joint.parent
        )

    def _create_mechanism_goal(self) -> StatechartNode:
        return self.joint_drive(
            self.grasp_candidate.graspable.root,
            self.arm,
            self.mechanism,
            self.goal_position,
            self.threshold,
            self.hold_base,
        )

    def create_steps(self) -> list[StatechartNode]:
        end_effector = self.arm.end_effector
        settling = (
            [CountSimulationTimeSeconds(seconds=self.settling_time)]
            if self.settling_time > 0
            else []
        )
        return [
            self.create_grasping_action(
                grasp_candidate=self.grasp_candidate, arm=self.arm
            ),
            *settling,
            self._create_mechanism_goal(),
            self.gripper_goal_type.create_gripper_goal(
                configuration=end_effector.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            self.tool_center_point_goal(
                target=self.back_off_pose(
                    grasp_pose=self.grasp_candidate.grasp_pose,
                    end_effector=end_effector,
                ),
                arm=self.arm,
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class StandAndOperateMechanismAction(MayReachThroughFreeSpace, SequentialAction):
    """
    Walks to where the robot stands and moves the mechanism by the part.
    """

    navigate: NavigateAction
    """
    The step to where the robot stands.
    """

    operate: OperateMechanismAction
    """
    The step that moves the mechanism.
    """

    @classmethod
    def from_stands(
        cls,
        handle: Handle,
        arm: Arm,
        stands: list[Pose3Dimensional],
        joint: ActiveConnection1DOF,
        goal_position: float,
        grasps: list[GraspCandidate],
        threshold: float = 0.01,
        number_of_grasps: int | None = None,
        approach_clearance: float = 0.2,
        through_free_space: bool = False,
        hold_base: bool = False,
        settling_time: float = 0.0,
    ) -> Match:
        """
        :param handle: The part the mechanism is moved by.
        :param arm: The arm that moves it.
        :param stands: Where the robot may stand, best first.
        :param joint: The joint moved.
        :param goal_position: The position the joint is moved to.
        :param grasps: The grasps the part may be taken hold of by, best first.
        :param threshold: How close the joint has to come to ``goal_position``.
        :param number_of_grasps: How many of the grasps closest to a stand are tried
            from there; all of them if not given.
        :param approach_clearance: How far from the part the gripper starts its last
            straight approach onto it, in metres.
        :param through_free_space: Whether the gripper is led to the part along a
            path through free space.
        :param hold_base: See :attr:`OperateMechanismAction.hold_base`.
        :param settling_time: See :attr:`OperateMechanismAction.settling_time`.
        :return: The step, with the stand and the grasp left open.
        """
        stand = variable(
            Pose2Dimensional,
            domain=[Pose2Dimensional.from_pose(pose=pose) for pose in stands],
        )
        return a(cls)(
            navigate=a(StandAction)(planar_goal_pose=stand),
            operate=a(OperateMechanismAction)(
                grasp_candidate=flat_variable(
                    GraspsClosestTo(
                        grasps=grasps,
                        standing_position=stand,
                        number_of_grasps=number_of_grasps,
                    )
                ),
                arm=arm,
                joint=joint,
                goal_position=goal_position,
                threshold=threshold,
                approach_clearance=approach_clearance,
                hold_base=hold_base,
                settling_time=settling_time,
            ),
            through_free_space=through_free_space,
        )

    def create_steps(self) -> list[StatechartNode]:
        operate = self.operate
        pre_grasp = operate.grasp_pose_sequence(
            reference_T_grasp=operate.grasp_candidate.grasp_pose,
            end_effector=operate.arm.end_effector,
            grasp_candidate=operate.grasp_candidate,
        ).pre_grasp
        return [
            self.navigate,
            *self.reaching(
                a(ReachThroughFreeSpaceAction)(goal=pre_grasp, arm=operate.arm)
            ),
            operate,
        ]


# %% turning a knob by its bar


@dataclass(eq=False, repr=False, kw_only=True)
class TurnTheKnobByItsBarAction(StandAndOperateMechanismAction):
    """
    Walks to a stand facing a knob, takes the bar on its face with the fingers closing
    across it and clear of the face, turns the knob to a position and lets go of it.

    .. note:: The base should move with the arm, as the robot's full body controlled.
    """

    @classmethod
    def from_knob(
        cls,
        *,
        knob: KnobWithHandle,
        arm: Arm,
        stands: list[Pose3Dimensional],
        goal_position: float,
        approach_direction: np.ndarray | None = None,
        threshold: float = 0.01,
        through_free_space: bool = False,
        settling_time: float = 0.0,
    ) -> Match:
        """
        :param knob: The knob.
        :param arm: The arm that turns it.
        :param stands: Where the robot may stand, best first.
        :param goal_position: The position :attr:`KnobWithHandle.turning_joint` is
            turned to.
        :param approach_direction: The horizontal direction the hand comes from, if it
            matters.
        :param threshold: How close the knob has to come to ``goal_position``.
        :param through_free_space: Whether the gripper is led to the bar along a path
            through free space.
        :param settling_time: See :attr:`OperateMechanismAction.settling_time`.
        :return: The step, with the stand and the grasp left open.
        """
        end_effector = arm.end_effector
        grasps = KitchenGrasps.keep_the_grasps_that_fit(
            knob.turning_grasp_candidates(
                direction=approach_direction,
                fingers_reach=end_effector.finger_links_reach_beyond_the_grasp,
            ),
            end_effector.separation_when_open,
        )
        return cls.from_stands(
            handle=knob.handle,
            arm=arm,
            stands=stands,
            joint=knob.turning_joint,
            goal_position=goal_position,
            grasps=grasps,
            threshold=threshold,
            through_free_space=through_free_space,
            settling_time=settling_time,
        )


# %% letting go of a handle


@dataclass(eq=False, repr=False, kw_only=True)
class LetGoOfTheHandleAction(
    OperatesGripper,
    MovesToolCenterPoint,
    SequentialAction,
    HasGraspCandidateParameter,
    HasArmParameter,
):
    """
    Opens the gripper on the handle it holds by :attr:`grasp_candidate`, centres the
    tool frame on that grasp again, so that no finger stays hooked behind the handle,
    and backs off in a straight line along the way the gripper came in until the
    gripper clears the handle.
    """

    release_clearance: float = 0.12
    """
    The gap in metres between the handle and the gripper once it has backed off.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the handle while it opens on it,
            centres on it and backs off it.
        """
        return [AllowCollisionForEndEffector(end_effector=self.arm.end_effector)]

    def create_steps(self) -> list[StatechartNode]:
        end_effector = self.arm.end_effector
        grasp_pose = self.grasp_candidate.grasp_pose
        return [
            self.gripper_goal_type.create_gripper_goal(
                configuration=end_effector.default_configuration(
                    state_type=GripperState.OPEN
                )
            ),
            self.tool_center_point_goal(
                target=end_effector.tool_frame_goal_for_grasp(grasp_pose=grasp_pose),
                arm=self.arm,
            ),
            self.tool_center_point_goal(
                target=HasGraspApproach.pre_grasp_pose(
                    reference_T_grasp=grasp_pose,
                    end_effector=end_effector,
                    distance=self.back_off_distance,
                ),
                arm=self.arm,
                in_a_straight_line=True,
            ),
        ]

    @property
    def back_off_distance(self) -> float:
        """
        How far in metres the gripper backs off from the grasp along the way it came in:
        out of the handle's bounding box and :attr:`release_clearance` beyond.
        """
        handle = self.grasp_candidate.graspable.root
        return (
            HasGraspApproach.distance_out_of(
                bounding_box=handle.collision.bounding_box_collection_in_frame(
                    reference_frame=handle
                ).bounding_box(),
                reference_T_grasp=self.grasp_candidate.grasp_pose,
            )
            + self.release_clearance
        )


@dataclass(eq=False, repr=False, kw_only=True)
class CloseByTheHandleAction(CloseAction):
    """
    Closes a container like object by its handle and lets go of the handle by
    :class:`LetGoOfTheHandleAction`.
    """

    def create_steps(self) -> list[StatechartNode]:
        """
        Differs from :meth:`CloseAction.create_steps` in letting go of the handle by
        :class:`LetGoOfTheHandleAction`.
        """
        return [
            self.create_grasping_action(
                grasp_candidate=self.grasp_candidate, arm=self.arm
            ),
            self._create_mechanism_goal(),
            LetGoOfTheHandleAction(grasp_candidate=self.grasp_candidate, arm=self.arm),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class OpenByTheHandleAction(OpenAction):
    """
    Opens a container like object by its handle, as far as
    :attr:`opened_joint_position`, and lets go of the handle by
    :class:`LetGoOfTheHandleAction`.
    """

    opened_joint_position: float | None = None
    """
    The joint position, in meters or radians, the container's mechanism is driven to;
    its upper limit if not given.
    """

    release_clearance: float = 0.12
    """
    The gap in meters between the handle and the gripper once it has let go, see
    :attr:`LetGoOfTheHandleAction.release_clearance`.
    """

    def _create_mechanism_goal(self) -> StatechartNode:
        """
        Differs from :meth:`OpenAction._create_mechanism_goal` in driving the mechanism
        to :attr:`opened_joint_position` where one is given, and in being done once it
        is measured there and the hand gets no closer to its exact grip.
        """
        return ArticulateGraspedMechanism(
            tip_link=self.arm.end_effector.tool_frame,
            environment_link=self.grasp_candidate.graspable.root,
            goal_position=(
                self.mechanism.dof.limits.upper.position
                if self.opened_joint_position is None
                else self.opened_joint_position
            ),
            joint_goal_type=MeasuredJointPosition,
            accepts_inexact_grip=True,
        )

    def create_steps(self) -> list[StatechartNode]:
        """
        Differs from :meth:`OpenAction.create_steps` in letting go of the handle by
        :class:`LetGoOfTheHandleAction`.
        """
        return [
            self.create_grasping_action(
                grasp_candidate=self.grasp_candidate, arm=self.arm
            ),
            self._create_mechanism_goal(),
            LetGoOfTheHandleAction(
                grasp_candidate=self.grasp_candidate,
                arm=self.arm,
                release_clearance=self.release_clearance,
            ),
        ]


# %% pressing a button


@dataclass(eq=False, repr=False, kw_only=True)
class PlacesFingertips:
    """
    An action that puts an arm's fingertips on a point, coming in along a direction.
    """

    point: np.ndarray
    """
    The point the fingertips come in to, in the world's root frame.
    """

    approach: np.ndarray
    """
    The direction they come in along, in the world's root frame.
    """

    arm: Arm
    """
    The arm whose fingertips are placed.
    """

    def open_fingertip_boxes(self) -> list[CoordinateBounds]:
        """
        :return: The boxes bounding the collision shapes of the fingertips while the
            gripper is open, in the tool frame.
        """
        end_effector = self.arm.end_effector
        world = self.arm._world
        with world.reset_state_context():
            end_effector.default_configuration(
                state_type=GripperState.OPEN
            ).joint_state.apply_to(world=world)
            return [
                box.to_array_bounds()
                for finger in end_effector.fingers
                for box in finger.tip.collision.bounding_box_collection_in_frame(
                    reference_frame=end_effector.tool_frame
                ).bounding_boxes
            ]

    def fingertips_goal(
        self, distance_before_the_point: float, degenerate_closing: float = 1e-6
    ) -> Pose3Dimensional:
        """
        :param distance_before_the_point: How far back along the approach the
            fingertips stay from the point, in metres.
        :param degenerate_closing: How short a closing direction across a vertical
            approach counts as none, in which case the fingers close along the world's
            y-axis.
        :return: The tool frame goal that puts the fingertips there, with the fingers
            closing level across the approach.
        """
        approach = self.approach / np.linalg.norm(self.approach)
        closing = np.cross([0.0, 0.0, 1.0], approach)
        if np.linalg.norm(closing) < degenerate_closing:
            closing = np.array([0.0, 1.0, 0.0])
        world_T_press = ApproachFrame(
            position=self.point - approach * distance_before_the_point,
            approach=approach,
            closing=closing,
        ).in_reference_frame(self.arm._world.root)
        return self.arm.end_effector.tool_frame_goal_for_grasp(
            grasp_pose=world_T_press.pose
        )


@dataclass(eq=False, repr=False, kw_only=True)
class PressAction(
    PlacesFingertips, MovesToolCenterPoint, OperatesGripper, SequentialAction
):
    """
    Brings the gripper into :attr:`gripper_state` and pushes its fingertips against a
    point, coming in along a direction; the gripper stays on the point.
    """

    approach_distance: float = 0.25
    """
    How far before the point the straight push onto it starts, in metres.
    """

    @classproperty
    def gripper_state(cls) -> GripperState:
        """
        The state the gripper is in while it presses: closed.
        """
        return GripperState.CLOSE

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch what it presses.
        """
        return [AllowCollisionForEndEffector(end_effector=self.arm.end_effector)]

    def create_steps(self) -> list[StatechartNode]:
        return [
            self.gripper_goal_type.create_gripper_goal(
                configuration=self.arm.end_effector.default_configuration(
                    state_type=self.gripper_state
                )
            ),
            self.tool_center_point_goal(
                target=self.fingertips_goal(self.approach_distance), arm=self.arm
            ),
            self.tool_center_point_goal(
                target=self.fingertips_goal(0.0), arm=self.arm, in_a_straight_line=True
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PushAction(DrivesAJointByAPart, SequentialAction):
    """
    Presses a part of a fixture with the fingertips and pushes it on, moving the joint
    it hangs from to a position, the way a switch or a lever is pushed down.
    """

    press: PressAction
    """
    The press that puts the fingertips on the part.
    """

    part: Body
    """
    The part pushed.
    """

    joint: ActiveConnection1DOF
    """
    The joint the push moves.
    """

    goal_position: float
    """
    The position the joint is pushed to.
    """

    threshold: float = 0.0005
    """
    How close the joint has to come to :attr:`goal_position`.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the joint moves, see
    :meth:`DrivesAJointByAPart.joint_drive`.
    """

    def create_steps(self) -> list[StatechartNode]:
        return [
            self.press,
            self.joint_drive(
                self.part,
                self.press.arm,
                self.joint,
                self.goal_position,
                self.threshold,
                hold_base=self.hold_base,
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class WithdrawAction(PlacesFingertips, HoldsBase, SequentialAction):
    """
    Draws the gripper straight back from a point it pressed, the way it came in.
    """

    distance: float = PressAction.approach_distance
    """
    How far back from the point the gripper withdraws, in metres.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the gripper withdraws, as after a push that held
    it, so that the base does not drive into what it stands close to.
    """

    def goals_held_while_withdrawing(self) -> tuple[HoldPose, ...]:
        """
        :return: The tasks held while the gripper moves away from the point: the hold
            on the base if :attr:`hold_base`, none otherwise.
        """
        return (self.base_hold(),) if self.hold_base else ()

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch what it pressed while it leaves.
        """
        return [AllowCollisionForEndEffector(end_effector=self.arm.end_effector)]

    def create_steps(self) -> list[StatechartNode]:
        return [
            self.tool_center_point_goal(
                target=self.fingertips_goal(self.distance),
                arm=self.arm,
                in_a_straight_line=True,
                accompanying_goals=self.goals_held_while_withdrawing(),
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class StandAndPressAction(MayReachThroughFreeSpace, OperatesGripper, SequentialAction):
    """
    Walks to where the robot stands, brings the gripper into the press's
    :attr:`PressAction.gripper_state` and presses the point.
    """

    navigate: NavigateAction
    """
    The step to where the robot stands.
    """

    press: PressAction | PushAction
    """
    The step that presses the point, and pushes on if it is a push.
    """

    @classmethod
    def from_stands(
        cls,
        point: np.ndarray,
        approach: np.ndarray,
        arm: Arm,
        stands: list[Pose3Dimensional],
        pushed_joint: ActiveConnection1DOF | None = None,
        goal_position: float = 0.0,
        threshold: float = 0.0005,
        through_free_space: bool = False,
    ) -> Match:
        """
        :param point: The point pressed, in the world's root frame.
        :param approach: The direction the fingertips come in along.
        :param arm: The arm that presses.
        :param stands: Where the robot may stand, best first.
        :param pushed_joint: The joint the press pushes on to ``goal_position``, the
            one the pressed part hangs from; ``None`` for a press alone.
        :param goal_position: The position ``pushed_joint`` is pushed to.
        :param threshold: How close ``pushed_joint`` has to come to ``goal_position``.
        :param through_free_space: Whether the gripper is led to where the press
            begins along a path through free space.
        :return: The step, with the stand left open.
        """
        press = a(PressAction)(point=point, approach=approach, arm=arm)
        return a(cls)(
            navigate=a(StandAction)(
                planar_goal_pose=variable(
                    Pose2Dimensional,
                    domain=[Pose2Dimensional.from_pose(pose=pose) for pose in stands],
                )
            ),
            press=(
                press
                if pushed_joint is None
                else a(PushAction)(
                    press=press,
                    part=pushed_joint.child,
                    joint=pushed_joint,
                    goal_position=goal_position,
                    threshold=threshold,
                )
            ),
            through_free_space=through_free_space,
        )

    def create_steps(self) -> list[StatechartNode]:
        press = self.press if isinstance(self.press, PressAction) else self.press.press
        return [
            self.navigate,
            self.gripper_goal_type.create_gripper_goal(
                configuration=press.arm.end_effector.default_configuration(
                    state_type=press.gripper_state
                )
            ),
            *self.reaching(
                a(ReachThroughFreeSpaceAction)(
                    goal=press.fingertips_goal(press.approach_distance), arm=press.arm
                )
            ),
            self.press,
        ]


# %% pushing a part with one finger of the open gripper


@dataclass
class FingerApproach:
    """
    How the open gripper comes in beside a part to push it with one fingertip, the way
    a finger nudges a lever.
    """

    approach: np.ndarray
    """
    The direction the fingertips come in along, across the push, in the world's root
    frame.
    """

    closing: np.ndarray
    """
    The direction the fingers close along, the direction the part is pushed in, square
    to :attr:`approach`.
    """

    @classmethod
    def across(
        cls, push: np.ndarray, tilts: tuple[float, ...] = (0.0, 30.0, 60.0, 90.0)
    ) -> list[FingerApproach]:
        """
        :param push: The direction the part is pushed in, in the world's root frame.
        :param tilts: How far below level the fingertips may come in, in degrees,
            best first; 90 comes in from straight above.
        :return: The ways to come in across the push from either side, tilted down by
            each of ``tilts``, the fingers closing along the push.
        """
        up = np.array([0.0, 0.0, 1.0])
        push = push / np.linalg.norm(push)
        across = np.cross(up, push)
        across = across / np.linalg.norm(across)
        downward = np.cross(across, push)
        downward = downward if downward @ up < 0.0 else -downward
        approaches = []
        for tilt in np.radians(tilts):
            for side in (1.0, -1.0) if np.cos(tilt) > 1e-9 else (1.0,):
                approach = side * across * np.cos(tilt) + downward * np.sin(tilt)
                approaches.append(cls(approach=approach, closing=push))
        return approaches


@dataclass(eq=False, repr=False, kw_only=True)
class PlacesOneFingertip(PlacesFingertips):
    """
    An action that puts the inner face of one fingertip of the open gripper on a point,
    coming in along a direction with the fingers spread along another; the other
    fingertip lies on the far side of the point.
    """

    closing: np.ndarray
    """
    The direction the fingers close along, in the world's root frame, square to
    :attr:`approach`; the fingertip that trails it is put on the point.
    """

    def fingertips_goal(
        self, distance_before_the_point: float, degenerate_closing: float = 1e-6
    ) -> Pose3Dimensional:
        """
        Differs from :meth:`PlacesFingertips.fingertips_goal` in closing the fingers
        along :attr:`closing` and putting the inner face of the fingertip that trails it
        on the point, rather than the middle between the fingertips;
        ``degenerate_closing`` is not used.
        """
        approach = self.approach / np.linalg.norm(self.approach)
        world_T_press = ApproachFrame(
            position=self.point - approach * distance_before_the_point,
            approach=approach,
            closing=self.closing,
        ).in_reference_frame(self.arm._world.root)
        end_effector = self.arm.end_effector
        return end_effector.tool_frame_goal_for_point(
            tool_P_point=self.trailing_fingertip_face(), grasp_pose=world_T_press.pose
        )

    def trailing_fingertip_face(self) -> Point3Dimensional:
        """
        :return: The middle of the inner face of the fingertip that lies against the
            closing axis while the gripper is open, in the tool frame.
        """
        end_effector = self.arm.end_effector
        closing = end_effector.closing_axis.to_np()[:3]
        trailing = min(
            self.open_fingertip_boxes(),
            key=lambda bounds: (bounds.lower + bounds.upper) @ closing,
        )
        center = (trailing.lower + trailing.upper) / 2.0
        half_extent = (trailing.upper - trailing.lower) / 2.0
        face = center + closing * (np.abs(closing) @ half_extent)
        return Point3Dimensional(*face, reference_frame=end_effector.tool_frame)


@dataclass(eq=False, repr=False, kw_only=True)
class FingerPressAction(PlacesOneFingertip, PressAction):
    """
    Opens the gripper and brings one fingertip onto a point beside a part, the fingers
    spread along the way the part is pushed; the gripper stays there.
    """

    @classproperty
    def gripper_state(cls) -> GripperState:
        """
        The state the gripper is in while it presses: open.
        """
        return GripperState.OPEN


@dataclass(eq=False, repr=False, kw_only=True)
class FingerWithdrawAction(PlacesOneFingertip, WithdrawAction):
    """
    Draws the open gripper straight back from a point it was brought to by a
    :class:`FingerPressAction`, the way it came in, then straight up.
    """

    rise: float = 0.15
    """
    How far the gripper rises straight up once drawn back, in metres, so that parking
    the arm sets off above what stands around the pushed part.
    """

    def create_steps(self) -> list[StatechartNode]:
        """
        Differs from :meth:`WithdrawAction.create_steps` in rising by :attr:`rise` once
        drawn back.
        """
        world = self.world
        world_T_risen = (
            world.transform(
                spatial_object=self.fingertips_goal(self.distance),
                target_frame=world.root,
            )
            .to_coordinate_change()
            .to_np()
        )
        world_T_risen[2, 3] += self.rise
        return [
            *super().create_steps(),
            self.tool_center_point_goal(
                target=HomogeneousTransformationMatrix3Dimensional(
                    world_T_risen, reference_frame=world.root
                ).pose,
                arm=self.arm,
                in_a_straight_line=True,
                accompanying_goals=self.goals_held_while_withdrawing(),
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class StandAndPushWithAFingerAction(StandAndPressAction):
    """
    Walks to where the robot stands, opens the gripper, brings one fingertip beside a
    part and pushes the part on with it, moving the joint it hangs from to a position.
    """

    @classmethod
    def from_stands_beside(
        cls,
        point: np.ndarray,
        finger_approach: FingerApproach,
        arm: Arm,
        stands: list[Pose3Dimensional],
        pushed_joint: ActiveConnection1DOF,
        goal_position: float,
        threshold: float,
        through_free_space: bool,
    ) -> Match:
        """
        :param point: Where the fingertip comes to rest beside the part, in the world's
            root frame.
        :param finger_approach: How the gripper comes in.
        :param arm: The arm that pushes.
        :param stands: Where the robot may stand, best first.
        :param pushed_joint: The joint the part hangs from.
        :param goal_position: The position ``pushed_joint`` is pushed to.
        :param threshold: How close ``pushed_joint`` has to come to ``goal_position``.
        :param through_free_space: Whether the gripper is led to where it comes in from
            along a path through free space.
        :return: The step, with the stand left open.
        """
        return a(cls)(
            navigate=a(StandAction)(
                planar_goal_pose=variable(
                    Pose2Dimensional,
                    domain=[Pose2Dimensional.from_pose(pose=pose) for pose in stands],
                )
            ),
            press=a(PushAction)(
                press=a(FingerPressAction)(
                    point=point,
                    approach=finger_approach.approach,
                    closing=finger_approach.closing,
                    arm=arm,
                ),
                part=pushed_joint.child,
                joint=pushed_joint,
                goal_position=goal_position,
                threshold=threshold,
            ),
            through_free_space=through_free_space,
        )


# %% picking an object up and putting it down


@dataclass(eq=False, repr=False, kw_only=True)
class StandAndPickUpAction(MayReachThroughFreeSpace, SequentialAction):
    """
    Walks to where the robot stands and picks the object up.
    """

    navigate: NavigateAction
    """
    The step to where the robot stands.
    """

    pick_up: PickUpAction
    """
    The step that picks the object up.
    """

    @classmethod
    def from_stands(
        cls,
        graspable: IsGraspable,
        arm: Arm,
        stands: list[Pose3Dimensional],
        grasps: list[GraspCandidate],
        number_of_grasps: int | None = None,
        through_free_space: bool = False,
    ) -> Match:
        """
        :param graspable: The object to pick up.
        :param arm: The arm to pick it up with.
        :param stands: Where the robot may stand, best first.
        :param grasps: The grasps the object may be taken by, best first.
        :param number_of_grasps: How many of the grasps closest to a stand are tried
            from there; all of them if not given.
        :param through_free_space: Whether the gripper is led to the object along a
            path through free space.
        :return: The step, with the stand and the grasp left open.
        """
        stand = variable(
            Pose2Dimensional,
            domain=[Pose2Dimensional.from_pose(pose=pose) for pose in stands],
        )
        return a(cls)(
            navigate=a(StandAction)(planar_goal_pose=stand),
            pick_up=a(PickUpAction)(
                grasp_candidate=flat_variable(
                    GraspsClosestTo(
                        grasps=grasps,
                        standing_position=stand,
                        number_of_grasps=number_of_grasps,
                    )
                ),
                arm=arm,
            ),
            through_free_space=through_free_space,
        )

    def create_steps(self) -> list[StatechartNode]:
        pick_up = self.pick_up
        pre_grasp = pick_up.grasp_pose_sequence(
            reference_T_grasp=pick_up.grasp_candidate.grasp_pose,
            end_effector=pick_up.arm.end_effector,
            grasp_candidate=pick_up.grasp_candidate,
        ).pre_grasp
        return [
            self.navigate,
            *self.reaching(
                a(ReachThroughFreeSpaceAction)(goal=pre_grasp, arm=pick_up.arm)
            ),
            pick_up,
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class StandAndPlaceAction(MayReachThroughFreeSpace, SequentialAction):
    """
    Walks to where the robot stands and puts the object it holds down.
    """

    navigate: NavigateAction
    """
    The step to where the robot stands.
    """

    place: PlaceAction
    """
    The step that puts the object down.
    """

    arm: Arm
    """
    The arm that holds the object.
    """

    @classmethod
    def from_stands(
        cls,
        graspable: IsGraspable,
        arm: Arm,
        target_poses: list[Pose3Dimensional],
        stands: list[Pose3Dimensional],
        retreat_distance: float = 0.1,
        through_free_space: bool = False,
    ) -> Match:
        """
        :param graspable: The object the robot holds.
        :param arm: The arm that holds it.
        :param target_poses: Where the object may be put down, best first.
        :param stands: Where the robot may stand, best first.
        :param retreat_distance: How far above where it is put down the object is
            carried before it is lowered there, and the gripper rises after letting go.
        :param through_free_space: Whether the object is carried to above where it is
            put down along a path through free space.
        :return: The step, with the stand and the pose left open.
        """
        return a(cls)(
            navigate=a(StandAction)(
                planar_goal_pose=variable(
                    Pose2Dimensional,
                    domain=[Pose2Dimensional.from_pose(pose=pose) for pose in stands],
                )
            ),
            place=a(PlaceAction)(
                arm=arm,
                graspable=graspable,
                goal_pose=variable(Pose3Dimensional, domain=target_poses),
                retreat_distance=retreat_distance,
            ),
            arm=arm,
            through_free_space=through_free_space,
        )

    def create_steps(self) -> list[StatechartNode]:
        return [
            self.navigate,
            *self.reaching(
                a(ReachAboveThePlacementAction)(arm=self.arm, place=self.place)
            ),
            self.place,
        ]


# %% touching


@dataclass
class BodyContacts:
    """
    Tells whether bodies of a world touch: by the contacts of the MuJoCo model the
    world is synchronized with, or, without such a model, by the world's own collision
    checking.
    """

    world: World
    """
    The world the bodies are looked up in by their names.
    """

    def touch(self, bodies: list[Body], others: list[Body]) -> bool:
        """
        :param bodies: Bodies of one group.
        :param others: Bodies of the other group.
        :return: Whether one of ``bodies`` touches one of ``others``.
        """
        bodies = [self.world.get_body_by_name(name=body.name) for body in bodies]
        others = [self.world.get_body_by_name(name=body.name) for body in others]
        synchronizer = next(
            iter(
                MujocoSynchronizer.all_callbacks_of_this_type_from_world(
                    world=self.world
                )
            ),
            None,
        )
        if synchronizer is None:
            return self.touch_in_the_world(bodies, others)
        return self.touch_in_the_physics(synchronizer, bodies, others)

    @staticmethod
    def touch_in_the_physics(
        synchronizer: MujocoSynchronizer, bodies: list[Body], others: list[Body]
    ) -> bool:
        """
        :param synchronizer: The synchronization with the MuJoCo model.
        :param bodies: Bodies of the world.
        :param others: Other bodies of the world.
        :return: Whether MuJoCo reports a contact between one of ``bodies`` and one of
            ``others``.
        """
        names = synchronizer.element_names
        names_of_the_others = {names.element_name(entity=other) for other in others}
        return any(
            names_of_the_others
            & synchronizer.simulator.get_contact_bodies(
                body_name=names.element_name(entity=body), including_children=False
            ).result
            for body in bodies
        )

    def touch_in_the_world(self, bodies: list[Body], others: list[Body]) -> bool:
        """
        :param bodies: Bodies of the world.
        :param others: Other bodies of the world.
        :return: Whether the collision geometry of one of ``bodies`` touches or
            penetrates that of one of ``others``.
        """
        detector = self.world.collision_manager.collision_detector
        detector.sync_world_state()
        return any(
            detector.check_collision_between_bodies(
                body_a=body, body_b=other, distance=0.0
            )
            is not None
            for body in bodies
            for other in others
        )


@dataclass(eq=False, repr=False, kw_only=True)
class BodyContactNode(StatechartNode, ABC):
    """
    A node looking at whether a body of one group touches a body of another, as
    :class:`BodyContacts` tells it in the world the node runs in.
    """

    bodies: list[Body]
    """
    The bodies of one group; the bodies of the same names are observed in the world the
    node runs in, which may be a copy of theirs.
    """

    others: list[Body]
    """
    The bodies of the other group.
    """

    def is_touching(self) -> bool:
        """
        :return: Whether one of :attr:`bodies` touches one of :attr:`others` right now.
        """
        return BodyContacts(world=self.context.world).touch(self.bodies, self.others)


@dataclass(eq=False, repr=False, kw_only=True)
class BodiesTouch(EndedByOwner, BodyContactNode):
    """
    Observes whether a body of one group touches a body of another.
    """

    def on_tick(self) -> ObservationStateValue:
        if self.is_touching():
            return ObservationStateValue.TRUE
        return ObservationStateValue.FALSE


@dataclass(eq=False, repr=False, kw_only=True)
class TouchCheckAfterLowering(SucceedsOnObservingTrue, BodyContactNode):
    """
    Succeeds if a body of one group touched a body of another while the tool was lowered
    or touches it now, and otherwise fails the plan with
    :class:`~experiments.robocasa_atomic_tasks.exceptions.NothingTouched`.
    """

    distance: float
    """
    How far the tool frame was lowered at most, in metres.
    """

    touching_while_lowering: BodiesTouch | None = None
    """
    The observation that ended the lowering where the bodies touched, which counts even
    if they have come apart again since; ``None`` if only a touch now counts.
    """

    @property
    def has_touched_while_lowering(self) -> bool:
        """
        Whether :attr:`touching_while_lowering` last observed the bodies touching.
        """
        return (
            self.touching_while_lowering is not None
            and self.touching_while_lowering.last_observation_state
            == ObservationStateValue.TRUE
        )

    def on_tick(self) -> ObservationStateValue:
        """
        :raises NothingTouched: If no body of :attr:`bodies` touched one of
            :attr:`others` while lowering, and none does now.
        """
        if self.has_touched_while_lowering or self.is_touching():
            return ObservationStateValue.TRUE
        raise NothingTouched(
            body_names=[body.name.name for body in self.bodies],
            other_names=[body.name.name for body in self.others],
            distance=self.distance,
        )


# %% holding between two fingers


@dataclass(eq=False, repr=False, kw_only=True)
class TwoFingerContactNode(StatechartNode, HasTwoFingerGripperParameter, ABC):
    """
    A node looking at whether both fingers of a gripper touch a body, as
    :class:`BodyContacts` tells it in the world the node runs in.
    """

    body: Body
    """
    The body between the fingers.
    """

    def are_both_fingers_touching(self) -> bool:
        """
        :return: Whether each of the two fingers touches :attr:`body` right now.
        """
        contacts = BodyContacts(world=self.context.world)
        return all(
            contacts.touch(finger_bodies, [self.body])
            for finger_bodies in self.two_finger_gripper.bodies_of_each_finger
        )


@dataclass(eq=False, repr=False, kw_only=True)
class BothFingersTouch(EndedByOwner, TwoFingerContactNode):
    """
    Observes whether both fingers of a gripper touch a body.
    """

    def on_tick(self) -> ObservationStateValue:
        """
        :return: Whether both fingers touch :attr:`body` on this tick.
        """
        if self.are_both_fingers_touching():
            return ObservationStateValue.TRUE
        return ObservationStateValue.FALSE


@dataclass(eq=False, repr=False, kw_only=True)
class HeldCheck(SucceedsOnObservingTrue, TwoFingerContactNode):
    """
    Succeeds if both fingers of a gripper touch a body, and otherwise fails the plan
    with :class:`~experiments.robocasa_atomic_tasks.exceptions.NotBetweenTheFingers`.
    """

    def on_tick(self) -> ObservationStateValue:
        """
        :raises NotBetweenTheFingers: If one of the fingers does not touch
            :attr:`body`.
        """
        if self.are_both_fingers_touching():
            return ObservationStateValue.TRUE
        raise NotBetweenTheFingers(
            body=self.body,
            separation=self.two_finger_gripper.fingertips.separation,
        )


@dataclass(eq=False, repr=False, kw_only=True)
class CloseUntilBothFingersTouchAction(GoalAction, HasTwoFingerGripperParameter):
    """
    Closes a two-finger gripper until both fingers touch a body between them, or until
    it is shut where they do not.
    """

    body: Body
    """
    The body to close on.
    """

    def create_goal(self) -> StatechartNode:
        return Parallel(
            name="close until both fingers touch",
            nodes=[
                MoveGripper(
                    name="shut the gripper",
                    two_finger_gripper=self.two_finger_gripper,
                    width=self.two_finger_gripper.separation_in(
                        state_type=GripperState.CLOSE
                    ),
                ),
                BothFingersTouch(
                    name="both fingers touch",
                    two_finger_gripper=self.two_finger_gripper,
                    body=self.body,
                ),
            ],
            minimum_success=1,
        )


# %% moving as far as there is room


@dataclass(eq=False, repr=False, kw_only=True)
class MovesAsFarAsItGoes(StatechartNode, ABC):
    """
    An action with steps that are done where they stop getting closer to their goal,
    even short of it.
    """

    @staticmethod
    def move_until_it_stalls(
        *, step: StatechartNode, timeout: timedelta = StillProgressing.timeout
    ) -> Parallel:
        """
        :param step: A step that moves the robot.
        :param timeout: How long the step may go without getting closer to its goal.
        :return: A new node running the step, done once it reached its goal or stopped
            approaching it.
        """
        return Parallel(
            nodes=[step, Stalled(monitored_node=step, timeout=timeout)],
            minimum_success=1,
        )


# %% moving the tool straight up or down


@dataclass(eq=False, repr=False, kw_only=True)
class MovesTheToolVertically(HoldsBase, ABC):
    """
    An action that moves the tool frame straight up or down from where it is, turned as
    it is.
    """

    arm: Arm
    """
    The arm whose tool frame moves.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the tool frame moves, even where the robot
    otherwise moves its whole body.
    """

    def vertical_tool_goal(
        self, height: float, cruise_linear_velocity: float | None = None
    ) -> StatechartNode:
        """
        :param height: How far the tool frame rises, in metres; it goes down where this
            is negative.
        :param cruise_linear_velocity: Speed of the tool frame, in m/s, or ``None`` for
            the default of :class:`CartesianPose`.
        :return: A new goal moving the tool frame there in a straight line.
        """
        world_T_tool = self.arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_tool[2, 3] += height
        return self.tool_center_point_goal(
            target=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            arm=self.arm,
            cruise_linear_velocity=cruise_linear_velocity,
            in_a_straight_line=True,
            accompanying_goals=(self.base_hold(),) if self.hold_base else (),
        )


@dataclass(eq=False, repr=False, kw_only=True)
class RaiseTheToolAction(MovesTheToolVertically, GoalAction):
    """
    Raises the tool frame straight up.
    """

    height: float
    """
    How far the tool frame rises, in metres.
    """

    def create_goal(self) -> StatechartNode:
        return self.vertical_tool_goal(self.height)


@dataclass(eq=False, repr=False, kw_only=True)
class MoveTheToolInAStraightLineAction(HoldsBase, GoalAction):
    """
    Moves the tool frame of an arm in a straight line from where it is to a pose.
    """

    arm: Arm
    """
    The arm whose tool frame moves.
    """

    target_pose: Pose3Dimensional
    """
    Where the tool frame ends up.
    """

    cruise_linear_velocity: float | None = None
    """
    Speed of the tool frame, in m/s; the default of :class:`CartesianPose` when ``None``.
    """

    hold_base: bool = True
    """
    Whether the base stands still while the tool frame moves, even where the robot
    otherwise moves its whole body.
    """

    def create_goal(self) -> StatechartNode:
        return self.tool_center_point_goal(
            target=self.target_pose,
            arm=self.arm,
            cruise_linear_velocity=self.cruise_linear_velocity,
            in_a_straight_line=True,
            accompanying_goals=(self.base_hold(),) if self.hold_base else (),
        )


@dataclass(eq=False, repr=False, kw_only=True)
class LowerTheToolUntilTouchingAction(MovesTheToolVertically, SequentialAction):
    """
    Lowers the tool frame straight down until a body of one group touches a body of
    another, as :class:`BodiesTouch` observes it, and fails with
    :class:`~experiments.robocasa_atomic_tasks.exceptions.NothingTouched` where the tool
    frame went the whole distance without them touching.
    """

    bodies: list[Body]
    """
    The bodies of one group, such as the palm of the gripper or the object it holds.
    """

    others: list[Body]
    """
    The bodies of the other group, such as the object below the gripper or the floor
    the held object is set down on.
    """

    distance: float = 0.25
    """
    How far the tool frame goes down at most, in metres.
    """

    linear_velocity: float = 0.03
    """
    How fast the tool frame goes down, in m/s, slow enough to stop soon after the
    bodies touch.
    """

    def create_steps(self) -> list[StatechartNode]:
        touching = BodiesTouch(name="touching", bodies=self.bodies, others=self.others)
        return [
            Parallel(
                name="lower until touching",
                nodes=[
                    self.vertical_tool_goal(-self.distance, self.linear_velocity),
                    touching,
                ],
                minimum_success=1,
            ),
            TouchCheckAfterLowering(
                name="check the bodies touch",
                bodies=self.bodies,
                others=self.others,
                distance=self.distance,
                touching_while_lowering=touching,
            ),
        ]


# %% carrying an object through free space


@dataclass(eq=False, repr=False, kw_only=True)
class CarryThroughFreeSpaceAction(HoldsBase, SequentialAction):
    """
    Leads the middle of an object the gripper holds along a path through the free space
    around it to a goal, the tool frame turned as it is; straight to the goal where no
    path is found.
    """

    arm: Arm
    """
    The arm whose gripper holds the object.
    """

    carried: Body
    """
    The object the gripper holds, which is no obstacle to its own path.
    """

    goal: Point3Dimensional
    """
    Where the middle of the box bounding the object is led.
    """

    clearance: float = 0.01
    """
    How far beyond half the height of the object the path keeps its middle from
    everything else, in metres.
    """

    room_below_obstacles: float = 0.0
    """
    How far below every obstacle the path also stays out, in metres: the room the arm
    above the object needs.
    """

    waypoint_threshold: float = 0.03
    """
    How close the tool frame has to come to each point of the path, in metres.
    """

    hold_base: bool = False
    """
    Whether the base stands still while the object is carried, even where the robot
    otherwise moves its whole body.
    """

    def create_steps(self) -> list[StatechartNode]:
        world = self.world
        bounds = BodyBounds(world=world).of_body(self.carried)
        middle = (np.asarray(bounds.lower) + np.asarray(bounds.upper)) / 2
        half_height = (bounds.upper[2] - bounds.lower[2]) / 2
        goal = world.transform(
            spatial_object=self.goal, target_frame=world.root
        ).to_np()[:3]
        path = FreeSpacePathPlanner(
            world=world,
            robot=self.robot,
            clearance=half_height + self.clearance,
            room_below_obstacles=self.room_below_obstacles,
            ignored=[self.carried],
        ).path(middle, goal) or [middle, goal]
        world_T_tool = self.arm.end_effector.tool_frame.global_pose.to_np()
        tool_poses = []
        for point in path[1:]:
            world_T_waypoint = world_T_tool.copy()
            world_T_waypoint[:3, 3] = point + world_T_tool[:3, 3] - middle
            tool_poses.append(
                HomogeneousTransformationMatrix3Dimensional(
                    world_T_waypoint, reference_frame=world.root
                ).pose
            )
        accompanying_goals = (self.base_hold(),) if self.hold_base else ()
        onto_the_goal = self.tool_center_point_goal(
            target=tool_poses[-1], arm=self.arm, accompanying_goals=accompanying_goals
        )
        if len(tool_poses) == 1:
            return [onto_the_goal]
        along_the_path = FollowToolCenterPointPathAction(
            target_locations=PoseTrajectory(poses=tool_poses[:-1]),
            arm=self.arm,
            position_threshold=self.waypoint_threshold,
        )
        if self.hold_base:
            along_the_path = Parallel(nodes=[along_the_path, self.base_hold()])
        return [along_the_path, onto_the_goal]
