"""
A PR2 performs RoboCasa's oven tasks (``kitchen_oven.py``): it turns the oven's
temperature knob and slides its rack, in layout 2, since layout 1 has no oven.
"""

from __future__ import annotations

from dataclasses import dataclass

from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven_rack import (
    OvenRack,
    PullTheOvenRackOutAction,
)
from experiments.robocasa_atomic_tasks.oven_rack_push import PushTheOvenRackInAction
from experiments.robocasa_atomic_tasks.robocasa_names import FixtureJointRole
from experiments.robocasa_atomic_tasks.tasks import (
    DoorShareTask,
    JointGoal,
    JointGoalTask,
)
from krrood.patterns.classproperty import classproperty
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.adapters.robocasa_dataset.mujoco_compat import (
    robocasa_version_assertions_relaxed,
)

with robocasa_version_assertions_relaxed():
    from robocasa.models.scenes.scene_registry import LayoutType

# %% the oven's tasks


@dataclass
class PreheatOven(JointGoalTask):
    """
    Turn the oven's temperature knob up.
    """

    layout: LayoutType = LayoutType.LAYOUT002

    temperature_share: float = 0.5
    """
    How far the temperature knob is turned, as a share of its range: RoboCasa counts the
    oven preheating from 0.25.
    """

    def joint_goals(self, episode: RoboCasaEpisode) -> list[JointGoal]:
        name = episode.environment.oven._joint_names[FixtureJointRole.TEMPERATURE]
        return [
            JointGoal(
                name,
                episode.joints.world_position_along_range(name, self.temperature_share),
            )
        ]


@dataclass
class SlideOvenRack(DoorShareTask):
    """
    Pull the oven's rack fully out, or push it fully in, as RoboCasa asks.
    """

    layout: LayoutType = LayoutType.LAYOUT002

    def joint_names(self, episode: RoboCasaEpisode) -> list[str]:
        environment = episode.environment
        return [
            episode.joints.rack_joint_name(environment.oven, environment.rack_level)
        ]

    def target_share(self, episode: RoboCasaEpisode) -> float:
        return 1.0 if episode.environment.should_pull else 0.0

    def solve(self, episode: RoboCasaEpisode) -> None:
        """
        Differs from :meth:`DoorShareTask.solve` in moving the rack by the gripper
        holding its front bar when the episode is simulated physically: by
        :class:`~experiments.robocasa_atomic_tasks.oven_rack.PullTheOvenRackOutAction`
        out and by :class:`~experiments.robocasa_atomic_tasks.oven_rack_push.
        PushTheOvenRackInAction` in.
        """
        if not episode.physically_simulated:
            super().solve(episode)
            return
        step = (
            self.rack_pull(episode=episode)
            if episode.environment.should_pull
            else self.rack_push(episode=episode)
        )
        episode.run([step]).raise_if_failed()

    def rack(self, *, episode: RoboCasaEpisode) -> OvenRack:
        """
        :param episode: The episode the task is performed in.
        :return: The rack RoboCasa refers to.
        """
        joint_names = episode.environment.oven._joint_names
        (rack_joint_name,) = self.joint_names(episode)
        return OvenRack(
            joint=episode.joints.connection(rack_joint_name),
            door=episode.joints.connection(joint_names[FixtureJointRole.DOOR]).child,
            temperature_knob=episode.joints.connection(
                joint_names[FixtureJointRole.TEMPERATURE]
            ).child,
        )

    def rack_pull(self, *, episode: RoboCasaEpisode) -> PullTheOvenRackOutAction:
        """
        :param episode: The episode the task is performed in.
        :return: A new action pulling the oven's rack fully out in the episode, from the
            stand nearest to an end of its front bar where the robot, with its torso as
            high as the pull has it, leaves the rack's way free.
        """
        rack = self.rack(episode=episode)
        [torso_joint] = episode.robot.mobile_base.torso.active_connections
        with episode.world.reset_state_context():
            torso_joint.position = PullTheOvenRackOutAction.torso_height
            stand = episode.stands.nearest_stand_beside_the_way(
                moving_body=rack.body,
                direction=rack.pull_direction(),
                points=rack.grasp_points(
                    corner_inset=PullTheOvenRackOutAction.corner_inset
                ),
            )
        return PullTheOvenRackOutAction(
            arm=episode.arm, rack=rack, stand=Pose2Dimensional.from_pose(pose=stand)
        )

    def rack_push(self, *, episode: RoboCasaEpisode) -> PushTheOvenRackInAction:
        """
        :param episode: The episode the task is performed in.
        :return: A new action pushing the oven's rack fully in in the episode, from the
            best stand facing its front bar where the robot keeps clear of the kitchen
            with its torso as low as the push has it.
        """
        rack = self.rack(episode=episode)
        world_T_rack = rack.body.global_pose.to_np()
        front_bar = (world_T_rack @ rack.front_bar().origin.to_np())[:3, 3]
        [torso_joint] = episode.robot.mobile_base.torso.active_connections
        with episode.world.reset_state_context():
            torso_joint.position = PushTheOvenRackInAction.torso_height
            [stand, *_] = episode.stands.stands_facing(front_bar)
        return PushTheOvenRackInAction(
            arm=episode.arm, rack=rack, stand=Pose2Dimensional.from_pose(pose=stand)
        )


@dataclass
class PullOvenRackOut(SlideOvenRack):
    """
    Pull the oven's rack fully out, whatever RoboCasa sampled for the episode.
    """

    @classproperty
    def robocasa_task_name(cls) -> str:
        """
        The name of the RoboCasa task that also asks for the rack to be pushed in.
        """
        return SlideOvenRack.robocasa_task_name
