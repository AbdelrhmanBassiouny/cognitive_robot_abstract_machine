"""
The plans of the experiment, and why their steps are there according to the people who
wrote the demos they are retold from.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from math import cos, pi, sin

from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import ParkArmsAction
from cramph.composites import Sequence
from cramph.node import StatechartNode
from cramph.world_modification_nodes import MoveBranch
from experiments.plan_intent.purposes import (
    BringsToPlace,
    KeepsClear,
    KeepsUpright,
    MakesPossible,
    Purpose,
)
from experiments.plan_intent.scene import IntentScene, PlacedBox, Surrounding
from giskardpy.motion_statechart.tasks.align_planes import KeepHeldBodyUpright
from giskardpy.motion_statechart.tasks.cartesian_tasks import CartesianPose
from giskardpy.motion_statechart.tasks.gripper import MoveGripper

from krrood_spatial_math.spatial_types import Pose3Dimensional
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.robots.robot_parts import Arm
from semantic_digital_twin.world_description.geometry import Scale
from semantic_digital_twin.world_description.kinematic_chain import KinematicChain

# %% what is expected


@dataclass(frozen=True, kw_only=True)
class ExpectedReason:
    """
    Why a step is there according to a person, written before the program was run.
    """

    purpose_type: type[Purpose]
    """
    The kind of purpose the step has.
    """

    later_position: int | None = None
    """
    The later step it is there for, if the purpose is about one.
    """

    named_bodies: frozenset[str] = frozenset()
    """
    The names of the bodies of which the purpose has to name one as what is touched; any
    will do if empty.
    """

    on_the_way: bool = False
    """
    Whether the reason lies in what happens between the steps' ends.
    """


@dataclass(kw_only=True)
class PlanCase(ABC):
    """
    A plan in a scene, with the reasons for its steps.
    """

    set_aside: bool = False
    """
    Whether the program is run on this plan only once it is finished.
    """

    @property
    def name(self) -> str:
        """
        What the plan is called in the results.
        """
        return type(self).__name__

    @property
    @abstractmethod
    def expected_reasons(self) -> list[ExpectedReason | None]:
        """
        The reason for each step in order, None for a step without a purpose.
        """

    @property
    def positions_about_the_way(self) -> frozenset[int]:
        """
        The steps whose reason lies on the way, and the steps that would have such a
        reason in another world.
        """
        return frozenset(
            position
            for position, reason in enumerate(self.expected_reasons)
            if reason is not None and reason.on_the_way
        )

    @abstractmethod
    def create_scene(self) -> IntentScene:
        """
        :return: A new scene the plan can start in.
        """

    @abstractmethod
    def create_steps(self, *, scene: IntentScene) -> list[StatechartNode]:
        """
        :param scene: The scene the steps are for.
        :return: The steps of the plan, in order.
        """

    def build_plan(self, *, scene: IntentScene, left_out: int | None) -> Sequence:
        """
        :param scene: The scene the plan is for.
        :param left_out: The position of the step to leave out, None for the full plan.
        :return: The plan.
        """
        steps = self.create_steps(scene=scene)
        return Sequence(
            nodes=[step for position, step in enumerate(steps) if position != left_out]
        )


# %% while building: arms stretched out near a pillar


@dataclass(kw_only=True)
class PastAPillar(PlanCase):
    """
    Drive past a pillar to a counter and carry the milk from there to a table.
    """

    pillar_stands: bool = True
    """
    Whether the pillar is there.
    """

    @property
    def expected_reasons(self) -> list[ExpectedReason | None]:
        return [
            ExpectedReason(
                purpose_type=KeepsClear,
                later_position=1,
                named_bodies=frozenset({"pillar"}),
                on_the_way=True,
            )
            if self.pillar_stands
            else None,
            ExpectedReason(purpose_type=MakesPossible, later_position=2),
            ExpectedReason(purpose_type=MakesPossible, later_position=4),
            ExpectedReason(purpose_type=MakesPossible, later_position=4),
            ExpectedReason(purpose_type=BringsToPlace),
            None,
        ]

    @property
    def positions_about_the_way(self) -> frozenset[int]:
        """
        Differs from :meth:`PlanCase.positions_about_the_way` in holding the parking
        without the pillar too.
        """
        return frozenset({0})

    def create_scene(self) -> IntentScene:
        pillar = Surrounding(
            name="pillar",
            boxes=(
                PlacedBox(scale=Scale(x=0.06, y=0.06, z=1.6), x=-1.15, y=1.05, z=0.8),
            ),
        )
        return IntentScene.create(
            milk=PlacedBox(scale=Scale(x=0.06, y=0.06, z=0.2), x=0.7, y=0.2, z=0.9),
            surroundings=[pillar] if self.pillar_stands else [],
            start_x=-1.6,
            start_y=0.2,
            start_yaw=pi / 2,
            arms_parked=False,
        )

    def create_steps(self, *, scene: IntentScene) -> list[StatechartNode]:
        root = scene.world.root
        robot = scene.robot
        table_pose = Pose3Dimensional.from_xyz_rpy(
            x=2.0, y=1.0, z=0.8, reference_frame=root
        )
        return [
            ParkArmsAction(arms=robot.all_arms),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=-0.05, y=0.2, yaw=0.0, reference_frame=root
                )
            ),
            PickUpAction(
                grasp_candidate=GraspCandidate.from_body_origin(graspable=scene.milk),
                arm=robot.left_arm,
            ),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=1.25, y=1.0, yaw=0.0, reference_frame=root
                )
            ),
            PlaceAction(arm=robot.left_arm, graspable=scene.milk, goal_pose=table_pose),
            ParkArmsAction(arms=robot.all_arms),
        ]


# %% while building: a held-out hand next to a taller stack


@dataclass(kw_only=True)
class BetweenStacks(PlanCase):
    """
    Take the milk from one stack and carry it past the taller stack next to it to the
    other side, turning on the spot first.
    """

    neighbour_stands: bool = True
    """
    Whether the taller stack is there.
    """

    @property
    def expected_reasons(self) -> list[ExpectedReason | None]:
        return [
            ExpectedReason(purpose_type=MakesPossible, later_position=3),
            ExpectedReason(
                purpose_type=KeepsClear,
                later_position=2,
                named_bodies=frozenset({"neighbour"}),
                on_the_way=True,
            )
            if self.neighbour_stands
            else None,
            ExpectedReason(purpose_type=MakesPossible, later_position=3),
            ExpectedReason(purpose_type=BringsToPlace),
            None,
        ]

    @property
    def positions_about_the_way(self) -> frozenset[int]:
        """
        Differs from :meth:`PlanCase.positions_about_the_way` in holding the turn
        without the taller stack too.
        """
        return frozenset({1})

    def create_scene(self) -> IntentScene:
        neighbour = Surrounding(
            name="neighbour",
            boxes=(PlacedBox(scale=Scale(x=0.4, y=0.4, z=1.2), x=0.75, y=-0.7, z=0.6),),
        )
        source = Surrounding(
            name="source",
            boxes=(
                PlacedBox(scale=Scale(x=0.3, y=0.4, z=0.79), x=0.75, y=0.2, z=0.395),
            ),
        )
        return IntentScene.create(
            milk=PlacedBox(scale=Scale(x=0.06, y=0.06, z=0.2), x=0.7, y=0.2, z=0.9),
            surroundings=[source, neighbour] if self.neighbour_stands else [source],
            start_x=-0.05,
            start_y=0.2,
        )

    def create_steps(self, *, scene: IntentScene) -> list[StatechartNode]:
        root = scene.world.root
        robot = scene.robot
        turn = -2.97
        standing_x, standing_y, reach = -0.05, -1.6, 0.75
        return [
            PickUpAction(
                grasp_candidate=GraspCandidate.from_body_origin(graspable=scene.milk),
                arm=robot.left_arm,
            ),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    yaw=turn, reference_frame=robot.root
                )
            ),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=standing_x, y=standing_y, yaw=turn, reference_frame=root
                )
            ),
            PlaceAction(
                arm=robot.left_arm,
                graspable=scene.milk,
                goal_pose=Pose3Dimensional.from_xyz_rpy(
                    x=standing_x + reach * cos(turn),
                    y=standing_y + reach * sin(turn),
                    z=0.8,
                    yaw=turn,
                    reference_frame=root,
                ),
            ),
            ParkArmsAction(arms=robot.all_arms),
        ]


# %% set aside: into a tray with walls


@dataclass(kw_only=True)
class IntoATray(PlanCase):
    """
    Put the milk into a tray with walls, from above, with the base standing still.
    """

    set_aside: bool = True
    """
    Set aside, since only the arm moves and what is held or let go would be hit.
    """

    @property
    def expected_reasons(self) -> list[ExpectedReason | None]:
        return [
            ExpectedReason(purpose_type=BringsToPlace),
            ExpectedReason(
                purpose_type=KeepsClear,
                later_position=2,
                named_bodies=frozenset({"tray"}),
                on_the_way=True,
            ),
            ExpectedReason(purpose_type=BringsToPlace),
            ExpectedReason(purpose_type=BringsToPlace),
            ExpectedReason(
                purpose_type=KeepsClear,
                later_position=5,
                named_bodies=frozenset({"milk", "tray"}),
                on_the_way=True,
            ),
            None,
        ]

    def create_scene(self) -> IntentScene:
        x, y, bottom, side, height, thickness = 0.6, -0.05, 0.7, 0.3, 0.12, 0.02
        wall_z = bottom + height / 2
        wall_offset = (side - thickness) / 2
        tray = Surrounding(
            name="tray",
            boxes=(
                PlacedBox(
                    scale=Scale(x=side, y=side, z=thickness),
                    x=x,
                    y=y,
                    z=bottom - thickness / 2,
                ),
                *(
                    PlacedBox(
                        scale=Scale(x=side, y=thickness, z=height),
                        x=x,
                        y=y + sign * wall_offset,
                        z=wall_z,
                    )
                    for sign in (-1, 1)
                ),
                *(
                    PlacedBox(
                        scale=Scale(x=thickness, y=side, z=height),
                        x=x + sign * wall_offset,
                        y=y,
                        z=wall_z,
                    )
                    for sign in (-1, 1)
                ),
            ),
        )
        return IntentScene.create(
            milk=PlacedBox(scale=Scale(x=0.06, y=0.06, z=0.2), x=0.6, y=0.35, z=0.85),
            surroundings=[tray],
        )

    def create_steps(self, *, scene: IntentScene) -> list[StatechartNode]:
        arm = scene.robot.left_arm
        pick_up = PickUpAction.from_above(graspable=scene.milk, arm=arm)
        in_the_tray = 0.82
        return [
            pick_up,
            self._bring_milk(scene=scene, pick_up=pick_up, z=in_the_tray + 0.25),
            self._bring_milk(scene=scene, pick_up=pick_up, z=in_the_tray),
            self._let_go(scene=scene, arm=arm),
            self._bring_milk(scene=scene, pick_up=pick_up, z=in_the_tray + 0.15),
            ParkArmsAction(arms=scene.robot.all_arms),
        ]

    @staticmethod
    def _bring_milk(
        *, scene: IntentScene, pick_up: PickUpAction, z: float
    ) -> CartesianPose:
        """
        :param scene: The scene the milk is in.
        :param pick_up: The pick-up the milk is held by.
        :param z: How high the middle of the milk goes above the tray, in meters.
        :return: The goal bringing the hand to where it holds the milk there.
        """
        end_effector = pick_up.arm.end_effector
        milk_goal = Pose3Dimensional.from_xyz_rpy(
            x=0.6, y=-0.05, z=z, reference_frame=scene.world.root
        )
        return CartesianPose(
            kinematic_chain=KinematicChain(
                root=scene.robot.root, tip=end_effector.tool_frame
            ),
            goal_pose=end_effector.tool_frame_goal_for_grasp(
                grasp_pose=pick_up.grasp_candidate.moved_to(
                    reference_T_object=milk_goal
                )
            ),
        )

    @staticmethod
    def _let_go(*, scene: IntentScene, arm: Arm) -> Sequence:
        """
        :param scene: The scene the milk is in.
        :param arm: The arm holding the milk.
        :return: The step opening the hand and leaving the milk where it is.
        """
        return Sequence(
            nodes=[
                MoveGripper.create_gripper_goal(
                    configuration=arm.end_effector.default_configuration(
                        state_type=GripperState.OPEN
                    )
                ),
                MoveBranch(branch_root=scene.milk.root, new_parent=scene.world.root),
            ]
        )


# %% set aside: carrying upright


@dataclass(kw_only=True)
class CarriedUpright(PlanCase):
    """
    Grasp the milk from above, fold the arm, turn the milk upright again and carry it to
    a table, with nothing in the way.
    """

    set_aside: bool = True
    """
    Set aside, since nothing is touched and something tilts.
    """

    @property
    def expected_reasons(self) -> list[ExpectedReason | None]:
        return [
            ExpectedReason(purpose_type=MakesPossible, later_position=4),
            None,
            ExpectedReason(
                purpose_type=KeepsUpright, later_position=3, on_the_way=True
            ),
            ExpectedReason(purpose_type=MakesPossible, later_position=4),
            ExpectedReason(purpose_type=BringsToPlace),
        ]

    def create_scene(self) -> IntentScene:
        return IntentScene.create(
            milk=PlacedBox(scale=Scale(x=0.06, y=0.06, z=0.2), x=0.6, y=0.25, z=0.85),
            surroundings=[],
        )

    def create_steps(self, *, scene: IntentScene) -> list[StatechartNode]:
        root = scene.world.root
        robot = scene.robot
        arm = robot.left_arm
        return [
            PickUpAction.from_above(graspable=scene.milk, arm=arm),
            ParkArmsAction(arms=robot.all_arms),
            KeepHeldBodyUpright(end_effector=arm.end_effector, root_link=robot.root),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=1.0, y=1.0, yaw=0.0, reference_frame=root
                )
            ),
            PlaceAction(
                arm=arm,
                graspable=scene.milk,
                goal_pose=Pose3Dimensional.from_xyz_rpy(
                    x=1.6, y=1.25, z=0.85, reference_frame=root
                ),
            ),
        ]


# %% all of them


@dataclass(kw_only=True)
class CaseCollection:
    """
    Every plan of the experiment.
    """

    cases: list[PlanCase] = field(
        default_factory=lambda: [
            PastAPillar(),
            BetweenStacks(),
            IntoATray(),
            CarriedUpright(),
            PastAPillar(pillar_stands=False, set_aside=True),
            BetweenStacks(neighbour_stands=False, set_aside=True),
        ]
    )
    """
    The plans, those used while building first.
    """
