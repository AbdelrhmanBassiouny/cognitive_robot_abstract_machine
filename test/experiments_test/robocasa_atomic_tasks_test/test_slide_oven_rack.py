"""
RoboCasa's SlideOvenRack task performed by the PandaOmron in MuJoCo.
"""

from __future__ import annotations

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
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
