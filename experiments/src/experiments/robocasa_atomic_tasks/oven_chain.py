"""
RoboCasa's oven jobs done one after another in one kitchen, with a report of each job:

whether its own check finds it done, how the robot's plan ended, what was damaged, what
else moved and how long it took.
"""

from __future__ import annotations

import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import StrEnum

from typing_extensions import Iterator

from experiments.robocasa_atomic_tasks.giving_way import ArmGivingWay
from experiments.robocasa_atomic_tasks.body_loads import BodyLoad, BodyLoadWatch
from experiments.robocasa_atomic_tasks.damage import Damage, DamageCheck
from experiments.robocasa_atomic_tasks.doors import CloseOven, OpenOven
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven import (
    PreheatOven,
    PullOvenRackOut,
    SlideOvenRack,
)
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.oven_trace import OvenTrace, OvenTraceRecorder
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName
from experiments.robocasa_atomic_tasks.tasks import RoboCasaAtomicTask
from giskardpy.motion_statechart.tasks.joint_tasks import JointPositionList
from semantic_digital_twin.datastructures.joint_state import JointState
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF

# %% the jobs


class OvenJob(StrEnum):
    """
    The jobs with the oven, in the order they follow each other.
    """

    DOOR_OPEN = "door open"
    """
    Let the shut door down.
    """

    RACK_OUT = "rack out"
    """
    Pull the rack out.
    """

    FOOD_ONTO_THE_TRAY = "food onto the tray"
    """
    Move the food from its plate onto the tray on the rack.
    """

    RACK_IN = "rack in"
    """
    Push the rack in.
    """

    DOOR_SHUT = "door shut"
    """
    Swing the door shut.
    """

    OVEN_ON = "oven on"
    """
    Turn the temperature knob up.
    """

    def create_task(self) -> RoboCasaAtomicTask:
        """
        :return: The RoboCasa task of the job.
        """
        return {
            OvenJob.DOOR_OPEN: OpenOven,
            OvenJob.RACK_OUT: PullOvenRackOut,
            OvenJob.FOOD_ONTO_THE_TRAY: PickPlaceCounterToOven,
            OvenJob.RACK_IN: SlideOvenRack,
            OvenJob.DOOR_SHUT: CloseOven,
            OvenJob.OVEN_ON: PreheatOven,
        }[self]()

    def state_before(self) -> OvenState:
        """
        :return: The state the jobs before this one leave the oven in.
        """
        jobs = list(OvenJob)
        position = jobs.index(self)
        return OvenState(
            door_share=float(
                jobs.index(OvenJob.DOOR_OPEN)
                < position
                <= jobs.index(OvenJob.DOOR_SHUT)
            ),
            rack_share=float(
                jobs.index(OvenJob.RACK_OUT) < position <= jobs.index(OvenJob.RACK_IN)
            ),
        )

    @classmethod
    def jobs_from_the_food_on(cls) -> list[OvenJob]:
        """
        :return: The jobs from an oven that stands open with its rack out, in order.
        """
        jobs = list(cls)
        return jobs[jobs.index(cls.FOOD_ONTO_THE_TRAY) :]


# %% the reports


@dataclass(kw_only=True)
class JobReport:
    """
    What one job came to.
    """

    job: OvenJob
    """
    The job.
    """

    accomplished: bool
    """
    Whether the check of the job's own RoboCasa task found it done right afterwards.
    """

    plan_failure: str | None
    """
    What ended the robot's plan early, if anything did.
    """

    damages: list[Damage]
    """
    The damage to loose things by the end of the job: what they went through during the
    job, and how they lie since the first job.
    """

    loads: dict[str, BodyLoad]
    """
    What each loose thing went through during the job, by its name.
    """

    fixture_presses: dict[str, BodyLoad]
    """
    How hard the oven's door and rack were pressed during the job, by their names; other
    parts of the oven press on them too.
    """

    trace: OvenTrace
    """
    How the oven and the robot moved during the job.
    """

    moved_joints: dict[str, float]
    """
    By how much of its travel each joint of the kitchen moved that moved noticeably, by
    its name.
    """

    simulated_seconds: float
    """
    How much time passed in the simulation.
    """

    computing_seconds: float
    """
    How much time the job took to compute.
    """


@dataclass(kw_only=True)
class OvenChainReport:
    """
    What the jobs of one run came to.
    """

    seed: int
    """
    The seed of the kitchen.
    """

    jobs: list[JobReport]
    """
    The jobs begun, in the order they were done.
    """

    accomplished_at_the_end: dict[str, bool]
    """
    Whether each job was still found done at the end of the run, by the job.
    """


# %% the chain


@dataclass(kw_only=True)
class OvenChain(OvenKitchen):
    """
    Do oven jobs one after another and report each; the kitchen starts in the state the
    first job needs.

    A job whose plan raises ends the chain.
    """

    physics: bool = True

    chain: list[OvenJob] = field(default_factory=OvenJob.jobs_from_the_food_on)
    """
    The jobs, in the order they are done; :attr:`jobs` and :attr:`start` follow from it.
    """

    parks_the_arm_between_jobs: bool = False
    """
    Whether the robot folds its arm before each job but the first, as it stands at the
    start of every single RoboCasa task.

    The folding counts as part of the job it precedes.
    """

    returns_to_the_start_posture_between_jobs: bool = False
    """
    Whether the robot brings its arm, torso and gripper back to where they were at the
    start of the run before each job but the first, after folding its arm.

    This counts as part of the job it precedes.
    """

    arm_gives_way: bool = False
    """
    Whether the arm gives way once its hand presses harder than one of its fingers can,
    see :class:`~experiments.robocasa_atomic_tasks.giving_way.ArmGivingWay`.
    """

    noticeable_share: float = 0.02
    """
    From which share of its travel on a joint of the kitchen counts as moved.
    """

    reports: list[JobReport] = field(init=False, default_factory=list, repr=False)
    """
    The reports of the jobs begun.
    """

    damage_check: DamageCheck | None = field(init=False, default=None, repr=False)
    """
    Compares the loose things with how they lay before the first job.
    """

    def __post_init__(self) -> None:
        self.jobs = [job.create_task() for job in self.chain]
        self.start = self.chain[0].state_before()

    def solve(self, episode: RoboCasaEpisode) -> None:
        # springs and loose things come to rest first, so no job is blamed for them
        episode.let_physics_run()
        if self.arm_gives_way:
            episode.executor_extensions.append(
                ArmGivingWay.from_grip(arm=episode.arm, simulation=episode.simulation)
            )
        self.damage_check = DamageCheck(
            bodies=BodyLoadWatch.find_loose_bodies(
                world=episode.world, robot=episode.robot
            ),
            upright_bodies=[
                episode.object_body(name)
                for name in (
                    RoboCasaObjectName.OBJECT_CONTAINER,
                    RoboCasaObjectName.OVEN_TRAY,
                )
            ],
        )
        start_posture = self.current_posture()
        for name, job in zip(self.chain, self.jobs):
            with self.reported(name=name, job=job):
                if job is not self.jobs[0]:
                    self.prepare_the_robot(start_posture=start_posture)
                self.ask_for(job=job)
                job.solve(episode)

    def prepare_the_robot(self, *, start_posture: JointState) -> None:
        """
        Bring the robot into the posture the next job is begun in.

        :param start_posture: The posture the robot was in at the start of the run.
        """
        steps = []
        if (
            self.parks_the_arm_between_jobs
            or self.returns_to_the_start_posture_between_jobs
        ):
            steps.append(self.episode.create_parking_step())
        if self.returns_to_the_start_posture_between_jobs:
            steps.append(JointPositionList(goal_state=start_posture))
        if steps:
            self.episode.run(steps).raise_if_failed()

    def current_posture(self) -> JointState:
        """
        :return: Where the joints of the robot's arm, torso and gripper are now.
        """
        robot_bodies = set(self.episode.robot.bodies)
        joints = [
            joint
            for joint in self.episode.world.connections
            if isinstance(joint, ActiveConnection1DOF) and joint.child in robot_bodies
        ]
        return JointState(
            connections=joints, target_values=[joint.position for joint in joints]
        )

    @contextmanager
    def reported(self, *, name: OvenJob, job: RoboCasaAtomicTask) -> Iterator[None]:
        """
        Add a report of the job done within the context to :attr:`reports`, also when it
        raises.

        :param name: Which job it is.
        :param job: The RoboCasa task of the job.
        """
        episode = self.episode
        watch = BodyLoadWatch(
            simulation=episode.simulation, bodies=self.damage_check.bodies
        )
        [door_joint] = CloseOven().joint_names(episode)
        [rack_joint] = SlideOvenRack().joint_names(episode)
        recorder = OvenTraceRecorder(
            simulation=episode.simulation,
            door_joint=episode.joints.connection(door_joint),
            rack_joint=episode.joints.connection(rack_joint),
            robot=episode.robot,
            arm=episode.arm,
        )
        fixture_watch = BodyLoadWatch(
            simulation=episode.simulation,
            bodies=[recorder.door_joint.child, recorder.rack_joint.child],
        )
        joints = self.kitchen_joints()
        before = [joint.position for joint in joints]
        simulator = episode.simulation.simulator
        simulated_before = simulator.current_simulation_time
        computing_since = time.time()
        try:
            with (
                watch.watching(),
                fixture_watch.watching(),
                recorder.watching(),
            ):
                yield
                episode.let_physics_run()
        finally:
            failure = sys.exception()
            moved = {
                joint.name.name: (joint.position - position)
                / episode.joints.travel_of(joint)
                for joint, position in zip(joints, before)
            }
            self.reports.append(
                JobReport(
                    job=name,
                    accomplished=self.judge_job(job=job).accomplished,
                    plan_failure=(
                        None
                        if failure is None
                        else f"{type(failure).__name__}: {failure}"
                    ),
                    damages=self.damage_check.find_damages(loads=watch.loads),
                    loads=watch.loads,
                    fixture_presses=fixture_watch.loads,
                    trace=recorder.trace,
                    moved_joints={
                        joint_name: share
                        for joint_name, share in moved.items()
                        if abs(share) >= self.noticeable_share
                    },
                    simulated_seconds=simulator.current_simulation_time
                    - simulated_before,
                    computing_seconds=time.time() - computing_since,
                )
            )

    def kitchen_joints(self) -> list[ActiveConnection1DOF]:
        """
        :return: The joints of the kitchen's fixtures, without the robot's.
        """
        robot_bodies = set(self.episode.robot.bodies)
        return [
            joint
            for joint in self.episode.world.connections
            if isinstance(joint, ActiveConnection1DOF)
            and joint.child not in robot_bodies
        ]

    def create_report(self) -> OvenChainReport:
        """
        :return: The report of the run, judging every job of :attr:`chain` once more as
            the kitchen stands now.
        """
        return OvenChainReport(
            seed=self.seed,
            jobs=self.reports,
            accomplished_at_the_end={
                name.value: self.judge_job(job=job).accomplished
                for name, job in zip(self.chain, self.jobs)
            },
        )
