"""
Trials of the PandaOmron pulling the oven's rack of RoboCasa's SlideOvenRack fully out in
MuJoCo, to learn where it grips the front bar, how far it pulls at each slant and how
close it comes to the kitchen for the pull to succeed.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from dataclasses import dataclass, field, replace

import numpy as np
from typing_extensions import Iterator

from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood.bounds import Bounds
from krrood.entity_query_language.factories import ConditionType
from krrood.entity_query_language.query.match import Match
from krrood.ormatic.data_access_objects.dao import DataAccessObject
from krrood.parametrization.trials.campaigns import TrialPerformer, TrialSetup
from krrood.parametrization.trials.database import DatabaseTrialStore
from krrood.parametrization.trials.parameter_spaces import ParameterSpace
from krrood.parametrization.trials.records import (
    Trial,
    TrialMeasurements,
    TrialParameters,
)
from semantic_digital_twin.adapters.multi_sim import MujocoSimulationSnapshot

logger = logging.getLogger(__name__)

# %% what a trial varies by


@dataclass(kw_only=True)
class OvenRackParameters(TrialParameters):
    """
    Everything a trial of pulling the rack out varies by, each the field of
    :class:`~experiments.robocasa_atomic_tasks.oven_rack.PullTheOvenRackOutAction` of the same name.
    """

    corner_inset: float
    """
    How far in from the end of the front bar nearer the robot the gripper grips it, in
    metres.
    """

    torso_height: float
    """
    The position the torso moves to before the gripper reaches for the bar, in metres.
    """

    surroundings_buffer_zone_distance: float
    """
    How close to everything else the robot may come throughout, in metres.
    """

    touch_tolerance: float
    """
    How deep the robot may brush everything else before a motion counts as colliding,
    in metres.
    """

    first_tilt: float
    """
    How far below the horizontal the gripper comes onto the bar and pulls first, in
    radians.
    """

    lift_height: float
    """
    How far the open hand lifts off the bar before the robot backs away, in metres.
    """


@dataclass(kw_only=True)
class OvenRackSpace(ParameterSpace[OvenRackParameters]):
    """
    The trials of pulling the rack out.
    """

    corner_inset: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.025, upper=0.035)
    )
    """
    The values of :attr:`OvenRackParameters.corner_inset`.
    """

    torso_height: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.0, upper=0.05)
    )
    """
    The values of :attr:`OvenRackParameters.torso_height`.
    """

    surroundings_buffer_zone_distance: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.005, upper=0.012)
    )
    """
    The values of :attr:`OvenRackParameters.surroundings_buffer_zone_distance`.
    """

    touch_tolerance: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.003, upper=0.005)
    )
    """
    The values of :attr:`OvenRackParameters.touch_tolerance`.
    """

    first_tilt: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=np.radians(33), upper=np.radians(36))
    )
    """
    The values of :attr:`OvenRackParameters.first_tilt`.
    """

    lift_height: Bounds[float] = field(
        default_factory=lambda: Bounds(lower=0.075, upper=0.115)
    )
    """
    The values of :attr:`OvenRackParameters.lift_height`.
    """

    def conditions(
        self, *, parameters: Match[OvenRackParameters]
    ) -> list[ConditionType]:
        return [
            *self.conditions_within(
                value=parameters.corner_inset, bounds=self.corner_inset
            ),
            *self.conditions_within(
                value=parameters.torso_height, bounds=self.torso_height
            ),
            *self.conditions_within(
                value=parameters.surroundings_buffer_zone_distance,
                bounds=self.surroundings_buffer_zone_distance,
            ),
            *self.conditions_within(
                value=parameters.touch_tolerance, bounds=self.touch_tolerance
            ),
            *self.conditions_within(
                value=parameters.first_tilt, bounds=self.first_tilt
            ),
            *self.conditions_within(
                value=parameters.lift_height, bounds=self.lift_height
            ),
        ]


# %% what a trial measures


@dataclass(kw_only=True)
class OvenRackMeasurements(TrialMeasurements):
    """
    What is measured once the rack was pulled out, or a step of the pull failed.
    """

    seed: int
    """
    The seed RoboCasa sampled the episode with.
    """

    rack_share: float
    """
    How far the rack ended up out, as a share of its travel.
    """

    failed_step: str | None = None
    """
    The name of the step of :class:`~experiments.robocasa_atomic_tasks.oven_rack.PullTheOvenRackOutAction` the pull failed in, if any.
    """

    failure: str | None = None
    """
    The name of the failure the pull ended with, if any.
    """

    failure_message: str | None = None
    """
    The first two lines of the failure's message, naming the motion that failed and,
    for a violated collision, the bodies, if any.
    """


@dataclass(kw_only=True)
class OvenRackTrial(Trial[OvenRackParameters, OvenRackMeasurements]):
    """
    One try of pulling the rack fully out and letting go of it, succeeded when RoboCasa
    judges the task accomplished and the action ended without a failure.
    """


# %% pulling the rack out


@dataclass(kw_only=True)
class OvenRackPerformer(TrialPerformer[OvenRackParameters, OvenRackTrial]):
    """
    Pulls the rack out in a physically simulated episode, each time from the same moment
    of the simulation.
    """

    episode: RoboCasaEpisode
    """
    The episode, physically simulated.
    """

    task: SlideOvenRack
    """
    The task the episode was composed for.
    """

    seed: int
    """
    The seed RoboCasa sampled the episode with.
    """

    starting_moment: MujocoSimulationSnapshot
    """
    The moment of the simulation every trial starts from.
    """

    def perform(self, *, parameters: OvenRackParameters) -> OvenRackTrial:
        episode = self.episode
        episode.simulation.restore_snapshot(snapshot=self.starting_moment)
        episode.robot.mobile_base.full_body_controlled = True
        action = replace(
            self.task.rack_pull(episode=episode),
            corner_inset=parameters.corner_inset,
            torso_height=parameters.torso_height,
            surroundings_buffer_zone_distance=parameters.surroundings_buffer_zone_distance,
            touch_tolerance=parameters.touch_tolerance,
            first_tilt=parameters.first_tilt,
            lift_height=parameters.lift_height,
        )
        outcome = episode.run([action])
        episode.let_physics_run()
        episode.judge.mirror.synchronize()
        rack_joint = action.rack.joint
        measurements = OvenRackMeasurements(
            seed=self.seed,
            rack_share=float(
                rack_joint.position / rack_joint.dof.limits.upper.position
            ),
        )
        if outcome.failure is not None:
            measurements.failed_step = action.failed_step()
            measurements.failure = type(outcome.failure).__name__
            measurements.failure_message = " ".join(
                str(outcome.failure).splitlines()[:2]
            )
        trial = OvenRackTrial(
            parameters=parameters,
            measurements=measurements,
            succeeded=outcome.succeeded and episode.judge.pass_judgement().accomplished,
        )
        logger.info("Trial %s", trial)
        return trial


# %% the campaign's setup


@dataclass(kw_only=True)
class OvenRackTrialsInADatabase(DatabaseTrialStore[OvenRackTrial]):
    """
    Keeps trials of pulling the rack out in a database of the experiments' ORM
    interface.
    """

    @property
    def data_access_object_class(self) -> type[DataAccessObject]:
        from experiments.orm.ormatic_interface import OvenRackTrialDAO

        return OvenRackTrialDAO


@dataclass(kw_only=True)
class OvenRackSetup(TrialSetup[OvenRackParameters, OvenRackTrial]):
    """
    The PandaOmron in a RoboCasa SlideOvenRack episode that asks for the rack to come
    out, physically simulated in MuJoCo.
    """

    database_url: str
    """
    Where the trials are kept.
    """

    seed: int = 0
    """
    The seed RoboCasa samples the episode with.
    """

    @contextmanager
    def performing(self) -> Iterator[OvenRackPerformer]:
        task = SlideOvenRack(robot=RobotModel.PANDA_OMRON, physics=True, seed=self.seed)
        episode = task.compose()
        with episode.executed(collision_avoidance=True, physics=True):
            episode.let_physics_run()
            yield OvenRackPerformer(
                episode=episode,
                task=task,
                seed=self.seed,
                starting_moment=episode.simulation.take_snapshot(),
            )

    def create_store(self) -> OvenRackTrialsInADatabase:
        return OvenRackTrialsInADatabase(database_url=self.database_url)
