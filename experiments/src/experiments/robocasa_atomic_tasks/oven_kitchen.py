"""
One kitchen in which a robot does several of RoboCasa's oven jobs one after another,
from a start state set on purpose, each judged by the check of its own RoboCasa task.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from experiments.robocasa_atomic_tasks.door_handles import RoboCasaDoorHandleSplitter
from experiments.robocasa_atomic_tasks.doors import CloseOven, OpenOven
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.judge import Judgement
from experiments.robocasa_atomic_tasks.oven import (
    PreheatOven,
    PullOvenRackOut,
    SlideOvenRack,
)
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName
from experiments.robocasa_atomic_tasks.tasks import RoboCasaAtomicTask
from krrood.patterns.classproperty import classproperty
from semantic_digital_twin.adapters.robocasa_dataset.mujoco_compat import (
    robocasa_version_assertions_relaxed,
)

with robocasa_version_assertions_relaxed():
    from robocasa.models.scenes.scene_registry import LayoutType

# %% the state the oven starts in


class DoorBehavior(StrEnum):
    """
    What RoboCasa's door tasks ask for, as RoboCasa spells it.
    """

    OPEN = "open"
    """
    The door is to be let down.
    """

    CLOSE = "close"
    """
    The door is to be shut.
    """


@dataclass(kw_only=True)
class OvenState:
    """
    How far the oven's door and rack stand open.
    """

    door_share: float = 1.0
    """
    The share of its travel the door stands at: 0 shut, 1 fully let down.
    """

    rack_share: float = 1.0
    """
    The share of its travel the rack stands at: 0 pushed in, 1 fully pulled out.
    """


# %% the jobs


@dataclass(kw_only=True)
class OvenKitchen(RoboCasaAtomicTask):
    """
    Do oven jobs one after another in the kitchen of RoboCasa's counter to oven task,
    which holds food on the counter and a tray on the oven's rack.
    """

    layout: LayoutType = LayoutType.LAYOUT002

    start: OvenState = field(default_factory=OvenState)
    """
    The state the oven starts in.
    """

    jobs: list[RoboCasaAtomicTask] = field(
        default_factory=lambda: [
            PickPlaceCounterToOven(),
            SlideOvenRack(),
            CloseOven(),
            PreheatOven(),
        ]
    )
    """
    The jobs, in the order they are done; only how they are solved is taken from them.
    """

    @classproperty
    def robocasa_task_name(cls) -> str:
        """
        The name of the RoboCasa task whose kitchen the jobs are done in.
        """
        return PickPlaceCounterToOven.robocasa_task_name

    def compose(self) -> RoboCasaEpisode:
        """
        Differs from :meth:`RoboCasaAtomicTask.compose` in setting up what RoboCasa's
        other oven tasks refer to, in splitting the handle off the oven's door when the
        episode is simulated physically, and in putting the oven into :attr:`start`.
        """
        episode = super().compose()
        environment = episode.environment
        environment.fxtr = environment.oven
        if self.physics:
            for door in CloseOven().doors(episode):
                RoboCasaDoorHandleSplitter().split_handle_off(door=door)
        self.put_the_oven_into_its_start_state(episode=episode)
        return episode

    def put_the_oven_into_its_start_state(self, *, episode: RoboCasaEpisode) -> None:
        """
        Move the oven's door and rack to where :attr:`start` has them, the tray staying
        where it lies on the rack.

        :param episode: The episode the oven is part of.
        """
        for joint_name in CloseOven().joint_names(episode):
            episode.joints.connection(
                joint_name
            ).position = episode.joints.world_position_at_share(
                joint_name, self.start.door_share
            )
        [rack_joint_name] = SlideOvenRack().joint_names(episode)
        rack_joint = episode.joints.connection(rack_joint_name)
        tray = episode.object_body(RoboCasaObjectName.OVEN_TRAY)
        rack_T_tray = episode.world.compute_forward_kinematics(
            root=rack_joint.child, tip=tray
        )
        rack_joint.position = episode.joints.world_position_at_share(
            rack_joint_name, self.start.rack_share
        )
        tray.parent_connection.origin = rack_T_tray

    def solve(self, episode: RoboCasaEpisode) -> None:
        for job in self.jobs:
            self.ask_for(job=job)
            job.solve(episode)
            episode.let_physics_run()

    def ask_for(self, *, job: RoboCasaAtomicTask) -> None:
        """
        Have RoboCasa's environment ask for a job: which way its door and its rack are
        to be moved, where one RoboCasa task asks for either.

        :param job: One of the oven jobs.
        """
        environment = self.episode.environment
        environment.behavior = (
            DoorBehavior.OPEN if isinstance(job, OpenOven) else DoorBehavior.CLOSE
        )
        environment.should_pull = isinstance(job, PullOvenRackOut)

    def judge_job(self, *, job: RoboCasaAtomicTask) -> Judgement:
        """
        :param job: One of the oven jobs.
        :return: What the check of the job's own RoboCasa task finds in the kitchen as
            it stands.
        """
        self.ask_for(job=job)
        return self.episode.judge.pass_judgement(
            robocasa_task_name=job.robocasa_task_name
        )
