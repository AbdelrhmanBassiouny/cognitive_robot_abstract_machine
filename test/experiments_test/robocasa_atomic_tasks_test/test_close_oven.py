"""
RoboCasa's CloseOven task performed by the PandaOmron in MuJoCo.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel

# %% swinging the oven door shut


@pytest.mark.parametrize("seed", [0, 3])
def test_the_panda_omron_swings_the_oven_door_shut_in_physics(seed: int):
    task = CloseOven(robot=RobotModel.PANDA_OMRON, physics=True, seed=seed)

    assert task.run()


# %% a rack in the door's way


def bodies_the_shut_door_touches(*, rack_share: float) -> tuple[str, set[str]]:
    """
    :param rack_share: How far the oven's rack is out, 0 all the way in and 1 fully out.
    :return: The rack's name, and the names of the bodies the shut door touches in the physics.
    """
    task = CloseOven(robot=RobotModel.PANDA_OMRON, physics=True)
    episode = task.compose()
    joints = episode.joints
    [door] = task.doors(episode)
    door.root.parent_connection.position = joints.world_position_at_share(
        door.root.parent_connection.name.name, 0.0
    )
    rack_joint_name = joints.rack_joint_name(episode.environment.fxtr, level=0)
    rack_joint = joints.connection(rack_joint_name)
    rack_joint.position = joints.world_position_at_share(rack_joint_name, rack_share)
    with episode.executed(physics=True):
        element_names = episode.simulation.synchronizer.element_names
        episode.let_physics_run(duration=timedelta(milliseconds=2))
        touched = episode.simulation.simulator.get_contact_bodies(
            body_name=element_names.element_name(entity=door.root)
        ).result
        return element_names.element_name(entity=rack_joint.child), touched


@pytest.mark.parametrize(
    "rack_share, stopped", [(0.0, False), (0.5, True), (1.0, True)]
)
def test_a_rack_that_sticks_out_is_in_the_way_of_the_oven_door(
    rack_share: float, stopped: bool
):
    rack, touched = bodies_the_shut_door_touches(rack_share=rack_share)

    assert (rack in touched) == stopped
