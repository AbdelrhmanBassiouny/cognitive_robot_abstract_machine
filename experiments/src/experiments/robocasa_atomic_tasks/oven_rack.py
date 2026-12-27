"""
Pulling the oven's rack fully out with the PandaOmron in a physical simulation: the
gripper comes down onto the rack's front bar at a slant, grips it near the corner nearer
the robot, pulls, turns about the bar until it comes from straight above, pulls on, lets
the base pull the last bit, and lets go by opening the finger the bar does not lean on
and wiping the hand up and outwards off the bar, so that what it drags comes out too.

Each step is planned from the world as the step before left it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

from coraplex.robot_plans.actions.base import SequentialAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveFingersToWidthAction,
    SetGripperAction,
)
from cramph.composites import Deferred, Parallel, TaskHandOver
from cramph.data_types import LifeCycleValue
import krrood.symbolic_math.symbolic_math as sm
from cramph.node import EndedByOwner, NodeArtifacts, StatechartNode
from experiments.robocasa_atomic_tasks.geometry import ApproachFrame
from experiments.robocasa_atomic_tasks.skills import (
    MoveTheToolInAStraightLineAction,
    RaiseTheToolAction,
    ReachThroughFreeSpaceAction,
)
from giskardpy.motion_statechart.monitors.progress_monitors import Stalled
from giskardpy.motion_statechart.tasks.cartesian_tasks import HoldPose
from giskardpy.motion_statechart.tasks.joint_tasks import JointPositionList, JointState
from giskardpy.motion_statechart.weights import DefaultWeights
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Point3Dimensional,
    Pose3Dimensional,
)
from semantic_digital_twin.adapters.multi_sim import MujocoSynchronizer
from semantic_digital_twin.collision_checking.collision_matrix import CollisionRule
from semantic_digital_twin.collision_checking.collision_rules import (
    AllowCollisionBetweenGroups,
    AvoidCollisionBetweenGroups,
)
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.robots.robot_parts import Arm
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.geometry import Box
from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
from semantic_digital_twin.world_description.world_entity import Body

# %% the rack


@dataclass(kw_only=True)
class OvenRack:
    """
    The rack of an oven, which slides out of the oven along its joint, and the parts of
    the oven a robot pulling it comes close to.
    """

    joint: ActiveConnection1DOF
    """
    The joint the rack slides along; its position grows as the rack comes out.
    """

    door: Body
    """
    The oven's door, which the gripper may touch while it turns about the bar.
    """

    temperature_knob: Body
    """
    The oven's temperature knob, whose bodies the arm may brush while the gripper turns
    about the bar and pulls.
    """

    @property
    def body(self) -> Body:
        """
        The rack's body.
        """
        return self.joint.child

    def pull_direction(self) -> np.ndarray:
        """
        :return: The horizontal unit vector the rack comes out along.
        """
        parent = self.joint.parent.global_pose.to_np()[:3, :3]
        direction = parent @ self.joint.screw_axis.unit_direction.to_np()[:3]
        direction[2] = 0.0
        return direction / np.linalg.norm(direction)

    def measured_position(self) -> float:
        """
        :return: Where the physics has moved the rack along its joint, while a running
            plan leaves it to the physics of a simulation the world is synchronized
            with; where the world has it otherwise.
        """
        for synchronizer in MujocoSynchronizer.all_callbacks_of_this_type_from_world(
            world=self.body._world
        ):
            if self.joint in synchronizer.connections_left_to_the_physics:
                return synchronizer.simulated_position(connection=self.joint)
        return self.joint.position

    def take_the_simulated_position(self) -> None:
        """
        Move the rack in the world to its :meth:`measured_position`.
        """
        self.joint.position = self.measured_position()

    def travel_left(self) -> float:
        """
        :return: How far the rack has yet to slide out until it is fully out, in metres.
        """
        return self.joint.dof.limits.upper.position - self.joint.position

    def distance_from_fully_in(self) -> float:
        """
        :return: How far the rack has yet to slide in until it is fully in, in metres.
        """
        return self.measured_position() - self.joint.dof.limits.lower.position

    def temperature_knob_bodies(self) -> list[Body]:
        """
        :return: The bodies with a collision of the temperature knob and what hangs from
            it.
        """
        world = self.body._world
        colliding = set(world.bodies_with_collision)
        return [
            entity
            for entity in world.get_kinematic_structure_entities_of_branch(
                root=self.temperature_knob
            )
            if entity in colliding
        ]

    def front_bar(self) -> Box:
        """
        :return: The box of the rack's collision that reaches furthest out of the oven.
        """
        world_T_rack = self.body.global_pose.to_np()
        return max(
            (shape for shape in self.body.collision.shapes if isinstance(shape, Box)),
            key=lambda box: (
                (world_T_rack @ box.origin.to_np())[:3, 3] @ self.pull_direction()
            ),
        )

    def grasp_point(self, *, corner_inset: float, nearer_to: Body) -> Point3Dimensional:
        """
        :param corner_inset: How far in from the end of the front bar the point lies, in
            metres.
        :param nearer_to: The body whose nearer end of the bar is taken.
        :return: The point on the middle line of :meth:`front_bar` that far in from its
            end nearer the body, in the rack's frame.
        """
        bar = self.front_bar()
        rack_T_bar = bar.origin.to_np()
        half_lengths = np.array([bar.scale.x, bar.scale.y, bar.scale.z]) / 2
        long_axis = int(np.argmax(half_lengths))
        along = rack_T_bar[:3, long_axis]
        ends = [
            rack_T_bar[:3, 3] + sign * (half_lengths[long_axis] - corner_inset) * along
            for sign in (-1.0, 1.0)
        ]
        world_T_rack = self.body.global_pose.to_np()
        near = nearer_to.global_pose.to_np()[:3, 3]
        nearest = min(
            ends,
            key=lambda end: np.linalg.norm(
                (world_T_rack[:3, :3] @ end + world_T_rack[:3, 3] - near)[:2]
            ),
        )
        return Point3Dimensional(*nearest, reference_frame=self.body)


@dataclass(kw_only=True)
class RackHandling:
    """
    What every step of pulling the rack out by its front bar shares: which arm grips
    where, and how close the robot comes to the kitchen meanwhile.
    """

    arm: Arm
    """
    The arm whose gripper grips the bar.
    """

    rack: OvenRack
    """
    The rack that is pulled out.
    """

    grasp_point: Point3Dimensional
    """
    Where the gripper grips the front bar, in the rack's frame.
    """

    surroundings_buffer_zone_distance: float
    """
    How close to everything else the robot may come, in metres.
    """

    touch_tolerance: float
    """
    How deep the robot may brush everything else before a motion counts as colliding, in
    metres.
    """


# %% how a step ends once it stops moving


@dataclass
class TaskHandOverGivenUpOnAStall(TaskHandOver):
    """
    Hands a :class:`DeferredGivenUpOnAStall` its task and gives up on the task once
    nothing below it approaches its goal any more.
    """

    def failure_monitors_for(
        self, *, node: Deferred, child: StatechartNode
    ) -> list[StatechartNode]:
        """
        :return: A monitor firing once nothing below `child` approaches its goal.
        """
        return [Stalled(monitored_node=child)]


@dataclass(eq=False, repr=False, kw_only=True)
class DeferredGivenUpOnAStall(Deferred):
    """
    Differs from :class:`~cramph.composites.Deferred` in failing once its task stops
    approaching its goal.
    """

    def choose_child(self) -> None:
        self.choose_child_with(chooser=TaskHandOverGivenUpOnAStall())


@dataclass(eq=False, repr=False, kw_only=True)
class RackAlreadyThere(EndedByOwner, StatechartNode):
    """
    The step that is left where the rack is already where it is to go: it is at its goal
    from the start.
    """

    def build_artifacts(self) -> NodeArtifacts:
        return NodeArtifacts(observation=sm.Scalar.const_true())


# %% the steps


@dataclass(eq=False, repr=False, kw_only=True)
class HandlesTheOvenRack(SequentialAction, ABC):
    """
    A step of pulling the oven's rack out by its front bar, planned when it starts.
    """

    handling: RackHandling
    """
    Which arm grips the bar where, and how close the robot comes to the kitchen.
    """

    def expand(self) -> None:
        """
        Differs from :meth:`~coraplex.robot_plans.actions.base.Action.expand` in first
        taking where the physics has moved the rack, so the step is planned from there.
        """
        self.handling.rack.take_the_simulated_position()
        super().expand()

    def touching_allowed(
        self, *, gripper_may_touch: list[Body], arm_may_touch: list[Body]
    ) -> list[CollisionRule]:
        """
        :param gripper_may_touch: The bodies the gripper may touch.
        :param arm_may_touch: The bodies the rest of the arm may touch.
        :return: New rules keeping the robot
            :attr:`RackHandling.surroundings_buffer_zone_distance` from everything else
            but these, brushing it by at most :attr:`RackHandling.touch_tolerance`.
        """
        arm = self.handling.arm
        robot = set(self.robot.bodies)
        rules = [
            AvoidCollisionBetweenGroups(
                body_group_a=list(self.robot.bodies_with_collision),
                body_group_b=[
                    body
                    for body in self.world.bodies_with_collision
                    if body not in robot
                ],
                buffer_zone_distance=self.handling.surroundings_buffer_zone_distance,
                violated_distance=-self.handling.touch_tolerance,
            ),
            AllowCollisionBetweenGroups(
                body_group_a=list(arm.end_effector.bodies_with_collision),
                body_group_b=gripper_may_touch,
            ),
        ]
        if arm_may_touch:
            rules.append(
                AllowCollisionBetweenGroups(
                    body_group_a=list(arm.bodies_with_collision),
                    body_group_b=arm_may_touch,
                )
            )
        return rules

    def grasp_position(self) -> np.ndarray:
        """
        :return: Where :attr:`RackHandling.grasp_point` lies in the world's root frame,
            as the rack stands now.
        """
        return self.world.transform(
            spatial_object=self.handling.grasp_point, target_frame=self.world.root
        ).to_np()[:3]

    def approach(self, *, tilt: float) -> np.ndarray:
        """
        :param tilt: How far below the horizontal the gripper comes onto the bar, in
            radians.
        :return: The unit vector the gripper comes onto the bar along: into the oven and
            down.
        """
        return -np.cos(tilt) * self.handling.rack.pull_direction() - np.sin(
            tilt
        ) * np.array([0.0, 0.0, 1.0])

    def tool_goal(self, *, position: np.ndarray, tilt: float) -> Pose3Dimensional:
        """
        :param position: Where the grasp lies, in the world's root frame.
        :param tilt: How far below the horizontal the gripper comes onto the bar, in
            radians.
        :return: The tool frame goal gripping the bar at the position, the fingers
            closing across it in the plane of the approach.
        """
        closing = -np.sin(tilt) * self.handling.rack.pull_direction() + np.cos(
            tilt
        ) * np.array([0.0, 0.0, 1.0])
        world_T_grasp = ApproachFrame(
            position=position, approach=self.approach(tilt=tilt), closing=closing
        ).in_reference_frame(self.world.root)
        return self.handling.arm.end_effector.tool_frame_goal_for_grasp(
            grasp_pose=world_T_grasp.pose
        )

    def move_the_tool_by(
        self, *, offset: np.ndarray, speed: float, hold_base: bool
    ) -> MoveTheToolInAStraightLineAction:
        """
        :param offset: How far the tool frame moves, in the world's root frame, in
            metres.
        :param speed: How fast it moves, in m/s.
        :param hold_base: Whether the base stands still meanwhile.
        :return: A new action moving the tool frame in a straight line by the offset,
            turned as it is.
        """
        arm = self.handling.arm
        world_T_tool = arm.end_effector.tool_frame.global_pose.to_np().copy()
        world_T_tool[:3, 3] += offset
        return MoveTheToolInAStraightLineAction(
            arm=arm,
            target_pose=HomogeneousTransformationMatrix3Dimensional(
                world_T_tool, reference_frame=self.world.root
            ).pose,
            cruise_linear_velocity=speed,
            hold_base=hold_base,
        )

    @property
    def torso(self) -> ActiveConnection1DOF:
        """
        The joint lifting the robot's torso.
        """
        (torso,) = self.robot.mobile_base.torso.active_connections
        return torso

    @property
    def arm_joints(self) -> list[ActiveConnection1DOF]:
        """
        The joints of the arm, without the fingers' and the torso's.
        """
        arm = self.handling.arm
        fingers = set(arm.end_effector.finger_connections)
        return [
            connection
            for connection in arm.active_connections
            if isinstance(connection, ActiveConnection1DOF)
            and connection not in fingers
            and connection != self.torso
        ]

    @staticmethod
    def hold(*, connections: list[ActiveConnection1DOF]) -> JointPositionList:
        """
        :param connections: The joints held.
        :return: A new task keeping the joints where they stand, weighted above
            collision avoidance.
        """
        return JointPositionList(
            goal_state=JointState(
                connections=connections,
                target_values=[connection.position for connection in connections],
            ),
            weight=DefaultWeights.WEIGHT_ABOVE_COLLISION_AVOIDANCE,
        )

    def base_hold(self) -> HoldPose:
        """
        :return: A new task keeping the robot's base at the pose it has when the task
            starts.
        """
        return HoldPose(
            name="hold base",
            kinematic_chain=KinematicChain(root=self.world.root, tip=self.robot.root),
        )

    def free_finger(self) -> ActiveConnection1DOF:
        """
        :return: The finger joint whose finger lies furthest out of the oven: pulling
            drags the bar with the other finger, so the bar does not lean on this one.
        """
        pull_direction = self.handling.rack.pull_direction()
        return max(
            self.handling.arm.end_effector.finger_connections,
            key=lambda finger: finger.child.global_pose.to_np()[:3, 3] @ pull_direction,
        )

    def open_fingers(self, *, fingers: list[ActiveConnection1DOF]) -> JointPositionList:
        """
        :param fingers: Finger joints of the gripper.
        :return: A new goal moving the fingers to where they stand in the open gripper.
        """
        state = self.handling.arm.end_effector.default_configuration(
            state_type=GripperState.OPEN
        ).joint_state
        open_positions = dict(zip(state.connections, state.target_values))
        return JointPositionList(
            goal_state=JointState(
                connections=fingers,
                target_values=[open_positions[finger] for finger in fingers],
            )
        )


@dataclass(eq=False, repr=False, kw_only=True)
class TouchingAllowedAction(HandlesTheOvenRack):
    """
    Runs its steps keeping the robot
    :attr:`RackHandling.surroundings_buffer_zone_distance` from everything but what the
    gripper and the arm may touch, brushing it by at most
    :attr:`RackHandling.touch_tolerance`.
    """

    gripper_may_touch: list[Body]
    """
    The bodies the gripper may touch.
    """

    arm_may_touch: list[Body] = field(default_factory=list)
    """
    The bodies the rest of the arm may touch.
    """

    steps: list[StatechartNode]
    """
    The steps, run one after another.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        return self.touching_allowed(
            gripper_may_touch=self.gripper_may_touch, arm_may_touch=self.arm_may_touch
        )

    def create_steps(self) -> list[StatechartNode]:
        return self.steps


@dataclass(eq=False, repr=False, kw_only=True)
class TakeHoldOfTheRackBarAction(HandlesTheOvenRack):
    """
    Opens the gripper, moves the torso to :attr:`torso_height`, reaches through the free
    space to :attr:`reach_distance` before the grasp point, goes straight onto it at
    :attr:`tilt` and closes the fingers on the bar.
    """

    tilt: float
    """
    How far below the horizontal the gripper comes onto the bar, in radians.
    """

    torso_height: float
    """
    The position the torso moves to before the gripper reaches for the bar, in metres.
    """

    reach_distance: float
    """
    How far before the grasp point the reach through the free space ends, in metres.
    """

    squeeze: float
    """
    How much narrower than the bar the fingers close, in metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        arm = self.handling.arm
        gripper = arm.end_effector
        grasp_position = self.grasp_position()
        return [
            TouchingAllowedAction(
                handling=self.handling,
                gripper_may_touch=[self.handling.rack.body],
                steps=[
                    SetGripperAction(
                        gripper_configuration=gripper.default_configuration(
                            state_type=GripperState.OPEN
                        )
                    ),
                    JointPositionList(
                        goal_state=JointState(
                            connections=[self.torso], target_values=[self.torso_height]
                        )
                    ),
                ],
            ),
            ReachThroughFreeSpaceAction(
                goal=self.tool_goal(
                    position=grasp_position
                    - self.reach_distance * self.approach(tilt=self.tilt),
                    tilt=self.tilt,
                ),
                arm=arm,
                surroundings_buffer=self.handling.surroundings_buffer_zone_distance,
                surroundings_touch_tolerance=self.handling.touch_tolerance,
            ),
            TouchingAllowedAction(
                handling=self.handling,
                gripper_may_touch=[self.handling.rack.body],
                steps=[
                    MoveTheToolInAStraightLineAction(
                        arm=arm,
                        target_pose=self.tool_goal(
                            position=grasp_position, tilt=self.tilt
                        ),
                        hold_base=False,
                    ),
                    MoveFingersToWidthAction(
                        two_finger_gripper=gripper,
                        width=self.handling.rack.front_bar().scale.z,
                        squeeze=self.squeeze,
                    ),
                ],
            ),
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheRackBarAction(HandlesTheOvenRack):
    """
    Moves the gripper straight to the grasp point as the bar stands, moved out by
    :attr:`distance`, at :attr:`tilt`, at most to where the rack is fully out; a
    distance of 0 turns the gripper about the bar where it is.
    """

    tilt: float
    """
    How far below the horizontal the gripper comes onto the bar, in radians.
    """

    distance: float
    """
    How far the bar is pulled out, in metres.
    """

    speed: float
    """
    How fast the tool frame moves, in m/s.
    """

    hold_base: bool = False
    """
    Whether the base stands still meanwhile.
    """

    def create_steps(self) -> list[StatechartNode]:
        rack = self.handling.rack
        target = (
            self.grasp_position()
            + min(self.distance, rack.travel_left()) * rack.pull_direction()
        )
        return [
            MoveTheToolInAStraightLineAction(
                arm=self.handling.arm,
                target_pose=self.tool_goal(position=target, tilt=self.tilt),
                cruise_linear_velocity=self.speed,
                hold_base=self.hold_base,
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheRestWithTheBaseAction(HandlesTheOvenRack):
    """
    Pulls the bar straight out by the rest of the rack's travel and :attr:`overshoot`,
    the base driving back while the arm and the torso hold still; a rack already fully
    out is left as it is.
    """

    overshoot: float
    """
    How far beyond where the rack is fully out the tool frame pulls, in metres.
    """

    speed: float
    """
    How fast the tool frame pulls, in m/s.
    """

    def create_steps(self) -> list[StatechartNode]:
        rack = self.handling.rack
        travel_left = rack.travel_left()
        if travel_left <= 0.0:
            return [RackAlreadyThere()]
        return [
            Parallel(
                nodes=[
                    self.hold(connections=[*self.arm_joints, self.torso]),
                    self.move_the_tool_by(
                        offset=(travel_left + self.overshoot) * rack.pull_direction(),
                        speed=self.speed,
                        hold_base=False,
                    ),
                ]
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class OpenTheFreeFingerAction(HandlesTheOvenRack):
    """
    Opens the finger the bar does not lean on, the arm, the torso and the base holding
    still.
    """

    def create_steps(self) -> list[StatechartNode]:
        return [
            Parallel(
                nodes=[
                    self.hold(connections=[*self.arm_joints, self.torso]),
                    self.base_hold(),
                    self.open_fingers(fingers=[self.free_finger()]),
                ]
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class WipeOffTheRackBarAction(HandlesTheOvenRack):
    """
    Wipes the hand :attr:`outwards` and :attr:`up` off the bar, so that what it drags
    comes out too, the fingers and the base holding still.
    """

    outwards: float
    """
    How far outwards the hand wipes, in metres.
    """

    up: float
    """
    How far up the hand wipes, in metres.
    """

    speed: float
    """
    How fast the hand wipes, in m/s.
    """

    def create_steps(self) -> list[StatechartNode]:
        fingers = list(self.handling.arm.end_effector.finger_connections)
        return [
            Parallel(
                nodes=[
                    self.hold(connections=fingers),
                    self.move_the_tool_by(
                        offset=self.outwards * self.handling.rack.pull_direction()
                        + self.up * np.array([0.0, 0.0, 1.0]),
                        speed=self.speed,
                        hold_base=True,
                    ),
                ]
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class OpenTheHandOffTheRackBarAction(HandlesTheOvenRack):
    """
    Opens both fingers off the bar, the finger the bar leans on, the torso and the base
    holding still, so that the hand gives way outwards instead of that finger pushing
    the rack back in.
    """

    leaned_on_finger_slack: float = 0.02
    """
    How far the finger the bar leans on may drift from where it was and still count as
    held, in metres.
    """

    leaned_on_finger_turn_slack: float = 0.2
    """
    How far the finger the bar leans on may turn from how it was and still count as
    held, in radians.
    """

    def create_steps(self) -> list[StatechartNode]:
        free_finger = self.free_finger()
        fingers = list(self.handling.arm.end_effector.finger_connections)
        (leaned_on,) = [finger for finger in fingers if finger != free_finger]
        return [
            Parallel(
                nodes=[
                    self.hold(connections=[self.torso]),
                    HoldPose(
                        name="hold the finger the bar leans on",
                        kinematic_chain=KinematicChain(
                            root=self.world.root, tip=leaned_on.child
                        ),
                        position_threshold=self.leaned_on_finger_slack,
                        orientation_threshold=self.leaned_on_finger_turn_slack,
                    ),
                    self.base_hold(),
                    self.open_fingers(fingers=fingers),
                ]
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class LiftTheHandOffTheRackAction(HandlesTheOvenRack):
    """
    Lifts the open hand off the bar by :attr:`height` with the arm, which leaves the
    torso below the door, the base holding still.
    """

    height: float
    """
    How far the hand rises, in metres.
    """

    def create_steps(self) -> list[StatechartNode]:
        return [
            RaiseTheToolAction(
                arm=self.handling.arm, height=self.height, hold_base=True
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class BackAwayFromTheOvenAction(HandlesTheOvenRack):
    """
    Backs the robot away from the oven by :attr:`distance`, the arm, the fingers and the
    torso holding still.
    """

    distance: float
    """
    How far the robot backs away, in metres.
    """

    speed: float
    """
    How fast the tool frame moves meanwhile, in m/s.
    """

    def create_steps(self) -> list[StatechartNode]:
        fingers = list(self.handling.arm.end_effector.finger_connections)
        return [
            Parallel(
                nodes=[
                    self.hold(connections=[*self.arm_joints, *fingers, self.torso]),
                    self.move_the_tool_by(
                        offset=self.distance * self.handling.rack.pull_direction(),
                        speed=self.speed,
                        hold_base=False,
                    ),
                ]
            )
        ]


@dataclass(eq=False, repr=False, kw_only=True)
class UnlessTheRackIsThereAction(HandlesTheOvenRack, ABC):
    """
    Runs its steps unless the rack is where it is to go when it starts.
    """

    slack: float
    """
    How short of the end of its travel the rack may stand and still count as there, in
    metres.
    """

    steps: list[StatechartNode]
    """
    The steps moving the rack.
    """

    @abstractmethod
    def distance_left(self) -> float:
        """
        :return: How far the rack stands from where it is to go, in metres.
        """

    def create_steps(self) -> list[StatechartNode]:
        if self.distance_left() > self.slack:
            return self.steps
        return [RackAlreadyThere()]


@dataclass(eq=False, repr=False, kw_only=True)
class UnlessTheRackIsOutAction(UnlessTheRackIsThereAction):
    """
    Runs its steps unless the rack is fully out when it starts.
    """

    def distance_left(self) -> float:
        return self.handling.rack.travel_left()


@dataclass(eq=False, repr=False, kw_only=True)
class UnlessTheRackIsInAction(UnlessTheRackIsThereAction):
    """
    Runs its steps unless the rack is fully in when it starts.
    """

    def distance_left(self) -> float:
        return self.handling.rack.distance_from_fully_in()


# %% pulling the rack out


@dataclass(eq=False, repr=False, kw_only=True)
class PullTheOvenRackOutAction(SequentialAction):
    """
    Pulls the oven's rack fully out by its front bar, taking hold of the bar again up to
    :attr:`pulls` times while it stops short, and lets go of it.

    The defaults are those of the PandaOmron, standing where the episode composed it.

    .. note:: The base should move with the arm, as the robot's full body controlled.
    """

    arm: Arm
    """
    The arm whose gripper grips the bar.
    """

    rack: OvenRack
    """
    The rack that is pulled out.
    """

    corner_inset: float = 0.03
    """
    How far in from the end of the front bar nearer the robot the gripper grips it, in
    metres.
    """

    torso_height: float = 0.02
    """
    The position the torso moves to before the gripper reaches for the bar, in metres.
    """

    reach_distance: float = 0.2
    """
    How far before the grasp point the reach through the free space ends, in metres.
    """

    squeeze: float = 0.001
    """
    How much narrower than the bar the fingers close, in metres.
    """

    surroundings_buffer_zone_distance: float = 0.008
    """
    How close to everything else the robot may come throughout, in metres.
    """

    touch_tolerance: float = 0.004
    """
    How deep the robot may brush everything else before a motion counts as colliding, in
    metres.
    """

    first_tilt: float = np.radians(34)
    """
    How far below the horizontal the gripper comes onto the bar and pulls first, in
    radians.
    """

    first_pull: float = 0.064
    """
    How far the gripper pulls the bar at :attr:`first_tilt`, in metres.
    """

    second_tilt: float = np.radians(66.5)
    """
    How far below the horizontal the gripper turns about the bar before it pulls again,
    in radians.
    """

    second_pull: float = 0.071
    """
    How far the gripper pulls the bar at :attr:`second_tilt`, in metres.
    """

    third_pull: float = 0.015
    """
    How far the arm pulls the bar once the gripper comes from straight above, in metres.
    """

    final_overshoot: float = 0.01
    """
    How far beyond where the rack is fully out the base pulls the bar, in metres.
    """

    pulling_speed: float = 0.05
    """
    How fast the tool frame pulls the bar while the arm moves, in m/s.
    """

    base_pulling_speed: float = 0.03
    """
    How fast the tool frame pulls the bar while the base alone moves, in m/s.
    """

    wipe_out: float = 0.025
    """
    How far outwards the hand wipes off the bar once a finger opened, in metres.
    """

    wipe_up: float = 0.025
    """
    How far up the hand wipes off the bar once a finger opened, in metres.
    """

    wiping_speed: float = 0.02
    """
    How fast the hand wipes off the bar, in m/s.
    """

    lift_height: float = 0.1
    """
    How far the arm lifts the open hand off the bar before the robot backs away, in
    metres.
    """

    retreat_distance: float = 0.3
    """
    How far the robot backs away from the oven in the end, in metres.
    """

    fully_out_slack: float = 0.005
    """
    How short of its upper limit the rack may stop and still count as fully out, in
    metres.
    """

    pulls: int = 2
    """
    How often the robot at most takes hold of the bar and pulls, as long as the rack is
    not fully out.
    """

    def create_temporary_collision_rules(self) -> list[CollisionRule]:
        """
        :return: An allowance for the gripper to touch the rack it grips throughout,
            between the steps too.
        """
        return [
            AllowCollisionBetweenGroups(
                body_group_a=list(self.arm.end_effector.bodies_with_collision),
                body_group_b=[self.rack.body],
            )
        ]

    def create_steps(self) -> list[StatechartNode]:
        handling = RackHandling(
            arm=self.arm,
            rack=self.rack,
            grasp_point=self.rack.grasp_point(
                corner_inset=self.corner_inset, nearer_to=self.robot.root
            ),
            surroundings_buffer_zone_distance=self.surroundings_buffer_zone_distance,
            touch_tolerance=self.touch_tolerance,
        )
        return [
            *(
                Deferred(
                    name=f"pull the rack out, try {number}",
                    task=UnlessTheRackIsOutAction(
                        handling=handling,
                        slack=self.fully_out_slack,
                        steps=self.pulling_steps(handling=handling),
                    ),
                )
                for number in range(1, self.pulls + 1)
            ),
            TouchingAllowedAction(
                handling=handling,
                gripper_may_touch=[self.rack.body],
                steps=[
                    self.until_it_stalls(
                        name="open the free finger",
                        step=OpenTheFreeFingerAction(handling=handling),
                    ),
                    self.until_it_stalls(
                        name="wipe off the bar",
                        step=WipeOffTheRackBarAction(
                            handling=handling,
                            outwards=self.wipe_out,
                            up=self.wipe_up,
                            speed=self.wiping_speed,
                        ),
                    ),
                    self.until_it_stalls(
                        name="open the hand",
                        step=OpenTheHandOffTheRackBarAction(handling=handling),
                    ),
                    DeferredGivenUpOnAStall(
                        name="lift the hand",
                        task=LiftTheHandOffTheRackAction(
                            handling=handling, height=self.lift_height
                        ),
                    ),
                    DeferredGivenUpOnAStall(
                        name="back away",
                        task=BackAwayFromTheOvenAction(
                            handling=handling,
                            distance=self.retreat_distance,
                            speed=self.pulling_speed,
                        ),
                    ),
                ],
            ),
        ]

    def pulling_steps(self, *, handling: RackHandling) -> list[StatechartNode]:
        """
        :param handling: What the steps share.
        :return: New steps taking hold of the bar and pulling the rack out: at
            :attr:`first_tilt`, turning to :attr:`second_tilt` and pulling, turning
            until the gripper comes from straight above and pulling, and the rest with
            the base, the gripper touching the door and the arm brushing the
            temperature knob meanwhile. A pull that stops short counts as done.
        """
        from_above = np.pi / 2
        pulls = [
            self.until_it_stalls(
                name="pull at the first tilt",
                step=PullTheRackBarAction(
                    handling=handling,
                    tilt=self.first_tilt,
                    distance=self.first_pull,
                    speed=self.pulling_speed,
                ),
            )
        ]
        for tilt, distance in (
            (self.second_tilt, self.second_pull),
            (from_above, self.third_pull),
        ):
            pulls.append(
                self.until_it_stalls(
                    name=f"turn about the bar to {np.degrees(tilt):.0f} degrees",
                    step=PullTheRackBarAction(
                        handling=handling,
                        tilt=tilt,
                        distance=0.0,
                        speed=self.pulling_speed,
                        hold_base=True,
                    ),
                )
            )
            if distance == 0.0:
                continue
            pulls.append(
                self.until_it_stalls(
                    name=f"pull at {np.degrees(tilt):.0f} degrees",
                    step=PullTheRackBarAction(
                        handling=handling,
                        tilt=tilt,
                        distance=distance,
                        speed=self.pulling_speed,
                    ),
                )
            )
        pulls.append(
            self.until_it_stalls(
                name="pull the rest with the base",
                step=PullTheRestWithTheBaseAction(
                    handling=handling,
                    overshoot=self.final_overshoot,
                    speed=self.base_pulling_speed,
                ),
            )
        )
        return [
            DeferredGivenUpOnAStall(
                name="take hold of the bar",
                task=TakeHoldOfTheRackBarAction(
                    handling=handling,
                    tilt=self.first_tilt,
                    torso_height=self.torso_height,
                    reach_distance=self.reach_distance,
                    squeeze=self.squeeze,
                ),
            ),
            TouchingAllowedAction(
                handling=handling,
                gripper_may_touch=[self.rack.body, self.rack.door],
                arm_may_touch=self.rack.temperature_knob_bodies(),
                steps=pulls,
            ),
        ]

    @staticmethod
    def until_it_stalls(*, name: str, step: StatechartNode) -> Deferred:
        """
        :param name: What the step does.
        :param step: A step that moves the bar or the hand along it.
        :return: A new node running the step once its turn comes, done once it reached
            its goal or stopped approaching it, having moved the bar or the hand as far
            as they go.
        """
        return Deferred(
            name=name,
            task=Parallel(
                nodes=[step, Stalled(monitored_node=step)], minimum_success=1
            ),
        )

    def failed_step(self) -> str | None:
        """
        :return: The name of the innermost step that failed or was interrupted in the
            last run, if any.
        """
        failed = [
            node.name
            for node in self.descendants
            if isinstance(node, Deferred)
            and node.life_cycle_state
            in (LifeCycleValue.FAILED, LifeCycleValue.INTERRUPTED)
        ]
        return failed[-1] if failed else None
