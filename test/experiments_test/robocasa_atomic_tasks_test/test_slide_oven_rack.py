"""
RoboCasa's SlideOvenRack task performed by the PandaOmron in MuJoCo.
"""

from __future__ import annotations

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen
from experiments.robocasa_atomic_tasks.oven_rack_push import PushTheOvenRackInAction
from experiments.robocasa_atomic_tasks.robots import RobotModel

# %% pulling the rack out


def test_the_panda_omron_pulls_the_oven_rack_out_in_physics():
    task = SlideOvenRack(robot=RobotModel.PANDA_OMRON, physics=True)

    assert task.run()


# %% pushing the rack in


def test_the_panda_omron_pushes_the_oven_rack_in_in_physics():
    task = SlideOvenRack(robot=RobotModel.PANDA_OMRON, physics=True, seed=101)

    accomplished = task.run()

    assert not task.episode.environment.should_pull
    assert accomplished


def test_a_raised_torso_does_not_change_where_the_robot_stands_to_push():
    kitchen = OvenKitchen(robot=RobotModel.PANDA_OMRON, seed=42)
    episode = kitchen.compose()
    [torso_joint] = episode.robot.mobile_base.torso.active_connections
    stands = []

    for torso_height in (PushTheOvenRackInAction.torso_height, 0.3):
        torso_joint.position = torso_height
        stands.append(SlideOvenRack().rack_push(episode=episode).stand)

    lowered, raised = [
        [float(stand.x), float(stand.y), float(stand.yaw)] for stand in stands
    ]
    assert raised == pytest.approx(lowered)
    assert torso_joint.position == pytest.approx(0.3)
