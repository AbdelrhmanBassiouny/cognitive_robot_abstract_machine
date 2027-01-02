"""
Tests of the report of oven jobs done one after another: what each job came to, also
when its plan raises.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    SetGripperAction,
)
from experiments.robocasa_atomic_tasks.counter_to_oven import (
    MoveFromTheCounterOntoTheOvenTray,
)
from experiments.robocasa_atomic_tasks.doors import OpenOven
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven import PreheatOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenState
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood.patterns.classproperty import classproperty
from semantic_digital_twin.datastructures.definitions import GripperState, TorsoState

# %% jobs that need no robot


class KnobStuck(Exception):
    """
    Raised by a job that gives up.
    """


@dataclass
class KnobThatTurnsByItself(PreheatOven):
    """
    Turns the knob without the robot.
    """

    @classproperty
    def robocasa_task_name(cls) -> str:
        """
        The name of the RoboCasa task mimicked.
        """
        return PreheatOven.robocasa_task_name

    def solve(self, episode: RoboCasaEpisode) -> None:
        [goal] = self.joint_goals(episode)
        episode.simulation.simulator.set_joint_value(
            joint_name=goal.joint_name, value=goal.world_position
        )


@dataclass
class KnobThatLeavesTheTorsoRaised(KnobThatTurnsByItself):
    """
    Turns the knob without the robot, and leaves the robot's torso raised and its
    gripper open.
    """

    def solve(self, episode: RoboCasaEpisode) -> None:
        super().solve(episode)
        episode.run(
            [
                MoveTorsoAction(torso_state=TorsoState.MID),
                SetGripperAction(
                    gripper_configuration=episode.arm.end_effector.default_configuration(
                        state_type=GripperState.OPEN
                    ),
                ),
            ]
        ).raise_if_failed()


@dataclass(kw_only=True)
class PostureNoted(KnobThatTurnsByItself):
    """
    Turns the knob without the robot, and notes the posture the robot begins in.
    """

    chain: OvenChain
    """
    The chain the job is part of.
    """

    posture: list[float] = field(init=False, default_factory=list)
    """
    Where the joints of the robot's arm, torso and gripper were at the start of the job.
    """

    def solve(self, episode: RoboCasaEpisode) -> None:
        self.posture = self.chain.current_posture().target_values
        super().solve(episode)


@dataclass(kw_only=True)
class OvenThatOpensByItself(OpenOven):
    """
    Lets the oven's door down without the robot.
    """

    @classproperty
    def robocasa_task_name(cls) -> str:
        """
        The name of the RoboCasa task mimicked.
        """
        return OpenOven.robocasa_task_name

    def solve(self, episode: RoboCasaEpisode) -> None:
        for goal in self.joint_goals(episode):
            episode.simulation.simulator.set_joint_value(
                joint_name=goal.joint_name, value=goal.world_position
            )


@dataclass
class KnobThatGetsStuck(KnobThatTurnsByItself):
    """
    Turns the knob without the robot, and raises.
    """

    def solve(self, episode: RoboCasaEpisode) -> None:
        super().solve(episode)
        raise KnobStuck


# %% the start


@pytest.mark.parametrize(
    "job, state",
    [
        (OvenJob.DOOR_OPEN, OvenState(door_share=0.0, rack_share=0.0)),
        (OvenJob.RACK_OUT, OvenState(door_share=1.0, rack_share=0.0)),
        (OvenJob.FOOD_ONTO_THE_TRAY, OvenState(door_share=1.0, rack_share=1.0)),
        (OvenJob.RACK_IN, OvenState(door_share=1.0, rack_share=1.0)),
        (OvenJob.DOOR_SHUT, OvenState(door_share=1.0, rack_share=0.0)),
        (OvenJob.OVEN_ON, OvenState(door_share=0.0, rack_share=0.0)),
    ],
)
def test_a_chain_starts_where_the_jobs_before_its_first_one_end(job, state):
    assert OvenChain(chain=[job]).start == state


def test_a_chain_begins_with_the_food_unless_told_otherwise():
    assert OvenChain().chain == [
        OvenJob.FOOD_ONTO_THE_TRAY,
        OvenJob.RACK_IN,
        OvenJob.DOOR_SHUT,
        OvenJob.OVEN_ON,
    ]


# %% the reports


@pytest.fixture
def chain() -> OvenChain:
    return OvenChain(chain=[OvenJob.OVEN_ON], robot=RobotModel.PANDA_OMRON)


def test_the_report_of_a_job_says_which_joint_it_moved(chain):
    chain.jobs = [KnobThatTurnsByItself()]

    chain.run()

    [report] = chain.reports
    assert report.accomplished
    assert report.plan_failure is None
    assert report.damages == []
    [share] = report.moved_joints.values()
    assert abs(share) == pytest.approx(chain.jobs[0].temperature_share, abs=0.01)


def test_a_job_that_raises_is_reported_and_ends_the_chain(chain):
    chain.jobs = [KnobThatGetsStuck(), KnobThatTurnsByItself()]
    chain.chain = [OvenJob.OVEN_ON, OvenJob.OVEN_ON]

    with pytest.raises(KnobStuck):
        chain.run()

    [report] = chain.reports
    assert report.plan_failure.startswith(KnobStuck.__name__)


# %% the fingers' set points


def test_only_the_set_points_of_the_fingers_are_bounded_while_the_food_is_moved(
    chain, monkeypatch
):
    bounded_servos = []

    def note_the_bounded_servos(move: MoveFromTheCounterOntoTheOvenTray) -> None:
        synchronizer = move.episode.simulation.synchronizer
        bounded_servos.extend(synchronizer.servos_with_bounded_set_points)

    monkeypatch.setattr(
        MoveFromTheCounterOntoTheOvenTray, "perform", note_the_bounded_servos
    )
    chain.jobs = [PickPlaceCounterToOven()]

    chain.run()

    gripper = chain.episode.arm.end_effector
    assert {
        degree_of_freedom.id
        for servo in bounded_servos
        for degree_of_freedom in servo.dofs
    } == {finger.raw_dof.id for finger in gripper.finger_connections}


# %% the posture between jobs


def test_the_robot_returns_to_its_start_posture_between_jobs(chain):
    chain.returns_to_the_start_posture_between_jobs = True
    at_the_start, after_a_job = PostureNoted(chain=chain), PostureNoted(chain=chain)
    chain.jobs = [at_the_start, KnobThatLeavesTheTorsoRaised(), after_a_job]
    chain.chain = [OvenJob.OVEN_ON] * len(chain.jobs)

    chain.run()

    assert after_a_job.posture == pytest.approx(at_the_start.posture, abs=0.02)


def test_the_trace_of_a_job_shows_the_door_come_down():
    chain = OvenChain(chain=[OvenJob.DOOR_OPEN], robot=RobotModel.PANDA_OMRON)
    chain.jobs = [OvenThatOpensByItself()]

    chain.run()

    [report] = chain.reports
    assert report.accomplished
    [goal] = chain.jobs[0].joint_goals(chain.episode)
    assert report.trace.door_positions[-1] == pytest.approx(
        goal.world_position, abs=0.05
    )
    assert report.trace.rack_positions[-1] == pytest.approx(0.0, abs=0.01)


def test_the_kitchen_asks_for_the_rack_to_come_out_and_then_to_go_in():
    chain = OvenChain(
        chain=[OvenJob.RACK_OUT, OvenJob.RACK_IN], robot=RobotModel.PANDA_OMRON
    )
    chain.compose()

    verdicts = [chain.judge_job(job=job).accomplished for job in chain.jobs]

    assert verdicts == [False, True]
