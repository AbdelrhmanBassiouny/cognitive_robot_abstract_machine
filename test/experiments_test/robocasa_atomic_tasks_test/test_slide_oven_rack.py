"""
RoboCasa's SlideOvenRack task performed by the PandaOmron in MuJoCo.
"""

from __future__ import annotations

import pytest

pytest.importorskip("robosuite", reason="robosuite is not installed")

from cramph.data_types import ObservationStateValue
from experiments.robocasa_atomic_tasks.exceptions import RackNotLeftIn
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut, SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.oven_rack_push import (
    PushStage,
    PushTheOvenRackInAction,
    RackStandsOut,
)
from experiments.robocasa_atomic_tasks.robots import RobotModel

# %% pulling the rack out


def test_the_panda_omron_pulls_the_oven_rack_out_in_physics():
    task = SlideOvenRack(robot=RobotModel.PANDA_OMRON, physics=True)

    assert task.run()


@pytest.mark.parametrize(
    "seed", [pytest.param(90, id="room behind"), pytest.param(60, id="little room")]
)
def test_the_panda_omron_pulls_the_rack_with_a_tray_on_it_out_from_fully_in(seed: int):
    pull = PullOvenRackOut()
    kitchen = OvenKitchen(
        robot=RobotModel.PANDA_OMRON,
        physics=True,
        seed=seed,
        jobs=[pull],
        start=OvenState(rack_share=0.0),
    )

    kitchen.run()

    assert kitchen.judge_job(job=pull).accomplished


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


# %% keeping the rack in


def push_with_the_rack_at(
    *, share: float
) -> tuple[OvenKitchen, PushTheOvenRackInAction]:
    """
    :param share: How far out the rack starts, as a share of its travel.
    :return: A kitchen composed that way, and the push of its rack.
    """
    kitchen = OvenKitchen(
        robot=RobotModel.PANDA_OMRON,
        seed=101,
        physics=True,
        start=OvenState(rack_share=share),
    )
    return kitchen, SlideOvenRack().rack_push(episode=kitchen.compose())


def test_the_rack_stands_out_once_it_is_further_out_than_the_slack():
    _, push = push_with_the_rack_at(share=0.0)
    fully_in = push.rack.joint.position
    rack_stands_out = RackStandsOut(rack=push.rack, slack=push.fully_in_slack)
    observations = []

    for distance in (0.5 * push.fully_in_slack, 2 * push.fully_in_slack):
        push.rack.joint.position = fully_in + distance
        observations.append(rack_stands_out.on_tick())

    assert observations == [ObservationStateValue.FALSE, ObservationStateValue.TRUE]


def test_a_push_that_leaves_the_rack_out_fails():
    kitchen, push = push_with_the_rack_at(share=1.0)
    push.pushes = 1
    push.stages = [PushStage(tilt=push.stages[0].tilt, way_left=0.2)]

    with kitchen.episode.executed(kitchen.collision_avoidance, kitchen.physics):
        with pytest.raises(RackNotLeftIn) as failure:
            kitchen.episode.run([push]).raise_if_failed()

    assert failure.value.distance == pytest.approx(0.2, abs=0.03)
