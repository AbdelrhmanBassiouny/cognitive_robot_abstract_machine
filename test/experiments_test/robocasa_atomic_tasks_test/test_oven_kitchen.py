"""
Tests of one kitchen that several of RoboCasa's oven jobs are done in: the state it
starts in, and that each job is judged by the check of its own RoboCasa task.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.oven import PreheatOven, SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName
from experiments.robocasa_atomic_tasks.robots import RobotModel

# %% kitchens composed once


@pytest.fixture(scope="module")
def open_kitchen() -> OvenKitchen:
    kitchen = OvenKitchen(robot=RobotModel.PANDA_OMRON, physics=True)
    kitchen.compose()
    return kitchen


@pytest.fixture(scope="module")
def shut_kitchen() -> OvenKitchen:
    kitchen = OvenKitchen(
        robot=RobotModel.PANDA_OMRON,
        physics=True,
        start=OvenState(door_share=0.0, rack_share=0.0),
    )
    kitchen.compose()
    return kitchen


def tray_from_the_rack(episode: RoboCasaEpisode) -> np.ndarray:
    """
    :param episode: An episode of an oven kitchen.
    :return: The position of the tray relative to the rack, in the world's directions.
    """
    [rack_joint_name] = SlideOvenRack().joint_names(episode)
    rack = episode.joints.connection(rack_joint_name).child
    tray = episode.object_body(RoboCasaObjectName.OVEN_TRAY)
    return (tray.global_pose.to_np() - rack.global_pose.to_np())[:3, 3]


# %% the start state


def test_no_job_is_done_where_the_door_is_open_and_the_rack_is_out(open_kitchen):
    verdicts = [
        open_kitchen.judge_job(job=job).accomplished for job in open_kitchen.jobs
    ]

    assert verdicts == [False, False, False, False]


@pytest.mark.parametrize(
    "job, accomplished",
    [
        (PickPlaceCounterToOven(), False),
        (SlideOvenRack(), True),
        (CloseOven(), True),
        (PreheatOven(), False),
    ],
    ids=["food", "rack", "door", "knob"],
)
def test_each_job_is_judged_by_its_own_check(shut_kitchen, job, accomplished):
    assert shut_kitchen.judge_job(job=job).accomplished == accomplished


def test_the_tray_moves_with_the_rack_into_the_start_state(open_kitchen, shut_kitchen):
    np.testing.assert_allclose(
        tray_from_the_rack(shut_kitchen.episode),
        tray_from_the_rack(open_kitchen.episode),
        atol=1e-6,
    )


def test_the_door_has_a_handle_of_its_own_in_physics(open_kitchen):
    [door] = CloseOven().doors(open_kitchen.episode)

    assert door.handle.root is not door.root
