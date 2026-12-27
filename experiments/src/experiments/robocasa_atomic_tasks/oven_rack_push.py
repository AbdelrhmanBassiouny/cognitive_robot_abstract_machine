"""
Pushing the oven's rack fully in with the PandaOmron in a physical simulation: the
gripper comes down over the edge of the let down door onto the rack's front bar at a
slant, grips it near the corner nearer the robot, pushes it straight in while it turns
flatter, opens, and the base draws the hand straight back.

Where the hand draws the rack out again, it is lifted off the bar and the rack is pushed
in once more.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from coraplex.robot_plans.actions.base import SequentialAction
from coraplex.robot_plans.actions.core.robot_body import SetGripperAction
from cramph.composites import Deferred, Parallel
from cramph.data_types import ObservationStateValue
from cramph.node import EndedByOwner, StatechartNode, SucceedsOnObservingTrue
from experiments.robocasa_atomic_tasks.exceptions import RackNotLeftIn
from experiments.robocasa_atomic_tasks.oven_rack import (
    BackAwayFromTheOvenAction,
    DeferredGivenUpOnAStall,
    HandlesTheOvenRack,
    LiftTheHandOffTheRackAction,
    OvenRack,
    PullTheOvenRackOutAction,
    RackHandling,
    TakeHoldOfTheRackBarAction,
    TouchingAllowedAction,
    UnlessTheRackIsInAction,
)
from experiments.robocasa_atomic_tasks.skills import (
    MoveTheToolInAStraightLineAction,
    StandAction,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.collision_checking.collision_matrix import CollisionRule
from semantic_digital_twin.collision_checking.collision_rules import (
    AllowCollisionBetweenGroups,
)
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.robots.robot_parts import Arm

# %% the steps


@dataclass(kw_only=True, frozen=True)
class PushStage:
    """
    One part of the rack's way in, pushed at one slant of the gripper.
    """

    tilt: float
    """
    How far below the horizontal the gripper holds the bar, in radians.
    """

    way_left: float
    """
    How far the rack still has to go in when the stage ends, in metres.
    """


@dataclass(eq=False, repr=False, kw_only=True)
class PushTheRackBarAction(HandlesTheOvenRack):
    """
    Moves the gripper holding the bar straight to where the rack has :attr:`way_left` to
    go; without one, turns the gripper about the bar where it is.
    """

    tilt: float
    """
    How far below the horizontal the gripper holds the bar, in radians.
    """

    way_left: float | None = None
    """
    How far the rack still has to go in afterwards, in metres; less than 0 aims beyond
    where the rack is fully in.
    """

    speed: float
    """
    How fast the tool frame moves, in m/s.
    """

    def create_steps(self) -> list[StatechartNode]:
        rack = self.handling.rack
        way = (
            0.0
            if self.way_left is None
            else rack.joint.position
            - rack.joint.dof.limits.lower.position
            - self.way_left
        )
        return [
            MoveTheToolInAStraightLineAction(
                arm=self.handling.arm,
                target_pose=self.tool_goal(
                    position=self.grasp_position() - way * rack.pull_direction(),
                    tilt=self.tilt,
                ),
                cruise_linear_velocity=self.speed,
                hold_base=self.way_left is None,
            )
        ]


# %% keeping the rack in


@dataclass(eq=False, repr=False, kw_only=True)
class RackStandsOut(EndedByOwner, StatechartNode):
    """
    Observes whether the physics has the rack more than :attr:`slack` out.
    """

    rack: OvenRack
    """
    The rack that is watched.
    """

    slack: float
    """
    How far from fully in the rack may stand, in metres.
    """

    def on_tick(self) -> ObservationStateValue:
        if self.rack.distance_from_fully_in() > self.slack:
            return ObservationStateValue.TRUE
        return ObservationStateValue.FALSE


@dataclass(eq=False, repr=False, kw_only=True)
class RackLeftInCheck(SucceedsOnObservingTrue, StatechartNode):
    """
    Succeeds if the rack is fully in, and otherwise fails the plan with
    :class:`~experiments.robocasa_atomic_tasks.exceptions.RackNotLeftIn`.
    """

    rack: OvenRack
    """
    The rack that was pushed in.
    """

    slack: float
    """
    How far from fully in the rack may stand, in metres.
    """

    pushes: int
    """
    How often the rack was pushed at most.
    """

    def on_tick(self) -> ObservationStateValue:
        """
        :raises RackNotLeftIn: If the rack stands more than :attr:`slack` out.
        """
        distance = self.rack.distance_from_fully_in()
        if distance > self.slack:
            raise RackNotLeftIn(distance=distance, pushes=self.pushes)
        return ObservationStateValue.TRUE


# %% pushing the rack in


@dataclass(eq=False, repr=False, kw_only=True)
class PushTheOvenRackInAction(SequentialAction):
    """
    Drives to a stand, pushes the oven's rack fully in by its front bar and lets go of
    it, up to :attr:`pushes` times while the hand draws it out again.

    The defaults are those of the PandaOmron.
    """

    arm: Arm
    """
    The arm whose gripper grips the bar.
    """

    rack: OvenRack
    """
    The rack that is pushed in.
    """

    stand: Pose2Dimensional
    """
    Where the robot stands before it reaches for the bar.
    """

    corner_inset: float = 0.03
    """
    See :attr:`PullTheOvenRackOutAction.corner_inset`.
    """

    torso_height: float = 0.02
    """
    See :attr:`PullTheOvenRackOutAction.torso_height`.
    """

    reach_distance: float = 0.2
    """
    See :attr:`PullTheOvenRackOutAction.reach_distance`.
    """

    squeeze: float = 0.001
    """
    See :attr:`PullTheOvenRackOutAction.squeeze`.
    """

    surroundings_buffer_zone_distance: float = 0.008
    """
    See :attr:`PullTheOvenRackOutAction.surroundings_buffer_zone_distance`.
    """

    touch_tolerance: float = 0.004
    """
    See :attr:`PullTheOvenRackOutAction.touch_tolerance`.
    """

    stages: list[PushStage] = field(
        default_factory=lambda: [
            PushStage(tilt=np.radians(66.5), way_left=0.1),
            PushStage(tilt=np.radians(50), way_left=0.05),
            PushStage(tilt=np.radians(34), way_left=-0.02),
        ]
    )
    """
    The parts of the way in, first to last: steep while the let down door is below the
    bar, flatter the further the bar goes under the oven's front.
    """

    speed: float = 0.05
    """
    How fast the tool frame moves while it pushes and draws back, in m/s.
    """

    withdrawal_distance: float = 0.2
    """
    How far the base first draws the open hand straight back off the bar, in metres.
    """

    lift_height: float = 0.2
    """
    How far the hand then rises, above the edge of the let down door, in metres.
    """

    retreat_distance: float = 0.3
    """
    See :attr:`PullTheOvenRackOutAction.retreat_distance`.
    """

    pushes: int = 2
    """
    How often the robot at most takes hold of the bar and pushes the rack in.
    """

    fully_in_slack: float = 0.01
    """
    How far out the rack may stand and still count as fully in, in metres; a hand that
    draws it out further while it leaves stops.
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
            StandAction(planar_goal_pose=self.stand),
            *(
                Deferred(
                    name=f"push the rack in, try {number}",
                    task=UnlessTheRackIsInAction(
                        handling=handling,
                        slack=self.fully_in_slack,
                        steps=self.push_and_leave_steps(
                            handling=handling, stages=stages
                        ),
                    ),
                )
                for number, stages in enumerate(
                    [self.stages, *[self.stages[-1:]] * (self.pushes - 1)], start=1
                )
            ),
            RackLeftInCheck(
                rack=self.rack, slack=self.fully_in_slack, pushes=self.pushes
            ),
        ]

    def push_and_leave_steps(
        self, *, handling: RackHandling, stages: list[PushStage]
    ) -> list[StatechartNode]:
        """
        :param handling: What the steps share.
        :param stages: The parts of the way in that are pushed.
        :return: New steps taking hold of the bar, pushing the rack in and leaving it.
            Once the rack stands out again, the hand draws back no further, is opened
            and lifted off the bar, and the robot does not back away.
        """
        return [
            DeferredGivenUpOnAStall(
                name="take hold of the bar",
                task=TakeHoldOfTheRackBarAction(
                    handling=handling,
                    tilt=stages[0].tilt,
                    torso_height=self.torso_height,
                    reach_distance=self.reach_distance,
                    squeeze=self.squeeze,
                ),
            ),
            TouchingAllowedAction(
                handling=handling,
                gripper_may_touch=[self.rack.body, self.rack.door],
                arm_may_touch=self.rack.temperature_knob_bodies(),
                steps=[
                    *self.pushing_steps(handling=handling, stages=stages),
                    self.open_the_hand(),
                    self.while_the_rack_stays_in(
                        name="draw the hand off the bar",
                        step=BackAwayFromTheOvenAction(
                            handling=handling,
                            distance=self.withdrawal_distance,
                            speed=self.speed,
                        ),
                    ),
                    self.open_the_hand(),
                    DeferredGivenUpOnAStall(
                        name="lift the hand above the door",
                        task=LiftTheHandOffTheRackAction(
                            handling=handling, height=self.lift_height
                        ),
                    ),
                    self.while_the_rack_stays_in(
                        name="back away",
                        step=BackAwayFromTheOvenAction(
                            handling=handling,
                            distance=self.retreat_distance,
                            speed=self.speed,
                        ),
                    ),
                ],
            ),
        ]

    def open_the_hand(self) -> SetGripperAction:
        """
        :return: A new action opening the gripper.
        """
        return SetGripperAction(
            gripper_configuration=self.arm.end_effector.default_configuration(
                state_type=GripperState.OPEN
            )
        )

    def while_the_rack_stays_in(
        self, *, name: str, step: StatechartNode
    ) -> DeferredGivenUpOnAStall:
        """
        :param name: What the step does.
        :param step: A step that moves the hand away from the rack.
        :return: A new node running the step, done once the step is or once the rack
            stands out, and failing once the step stalls.
        """
        return DeferredGivenUpOnAStall(
            name=name,
            task=Parallel(
                nodes=[
                    step,
                    RackStandsOut(rack=self.rack, slack=self.fully_in_slack),
                ],
                minimum_success=1,
            ),
        )

    def pushing_steps(
        self, *, handling: RackHandling, stages: list[PushStage]
    ) -> list[StatechartNode]:
        """
        :param handling: What the steps share.
        :param stages: The parts of the way in that are pushed.
        :return: New steps turning the gripper about the bar to each stage's slant and
            pushing the rack on. A push that stops short counts as done.
        """
        return [
            PullTheOvenRackOutAction.until_it_stalls(
                name=f"{name} at {np.degrees(stage.tilt):.0f} degrees",
                step=PushTheRackBarAction(
                    handling=handling,
                    tilt=stage.tilt,
                    way_left=way_left,
                    speed=self.speed,
                ),
            )
            for stage in stages
            for name, way_left in (("turn", None), ("push", stage.way_left))
        ]
