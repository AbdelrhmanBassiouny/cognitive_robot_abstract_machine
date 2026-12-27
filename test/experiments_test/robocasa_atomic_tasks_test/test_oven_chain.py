"""
Tests of the report of oven jobs done one after another: what each job came to, also
when its plan raises.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven import PreheatOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenState
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood.patterns.classproperty import classproperty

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
        (OvenJob.FOOD_ONTO_THE_TRAY, OvenState(door_share=1.0, rack_share=1.0)),
        (OvenJob.RACK_IN, OvenState(door_share=1.0, rack_share=1.0)),
        (OvenJob.DOOR_SHUT, OvenState(door_share=1.0, rack_share=0.0)),
        (OvenJob.OVEN_ON, OvenState(door_share=0.0, rack_share=0.0)),
    ],
)
def test_a_chain_starts_where_the_jobs_before_its_first_one_end(job, state):
    assert OvenChain(chain=[job]).start == state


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
