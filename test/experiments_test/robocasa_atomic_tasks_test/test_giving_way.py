"""
Tests for an arm that feels through its joints how hard its hand presses, and gives way.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta

import numpy as np
import pytest

from cramph.context import StatechartContext
from cramph.executor import StatechartExecutor
from experiments.robocasa_atomic_tasks.giving_way import (
    ArmGivingWay,
    HandPress,
    JointTorqueSense,
)
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron, PandaOmronGripper
from semantic_digital_twin.adapters.multi_sim import MujocoSim
from semantic_digital_twin.datastructures.definitions import StaticJointState
from semantic_digital_twin.robots.robot_parts import Arm

from ...pytest_environment import runs_in_continuous_integration

# %% a robot pushed at its hand


@dataclass(kw_only=True)
class PushedHand:
    """
    A robot alone in a physical simulation, its arm parked, whose hand can be pushed.
    """

    arm: Arm
    """
    The arm of the hand.
    """

    simulation: MujocoSim
    """
    The physical simulation of the robot.
    """

    def push(self, *, force: np.ndarray) -> None:
        """
        Push the hand at its tool frame from now on, and let the arm come to rest.

        :param force: The force, in newtons, in the world's root frame.
        """
        data = self.simulation.simulator._mj_data
        name = self.simulation.synchronizer.element_names.element_name(
            entity=self.arm.end_effector.tool_frame
        )
        tool = data.body(name)
        data.xfrc_applied[tool.id] = np.concatenate(
            [force, np.cross(tool.xpos - tool.xipos, force)]
        )
        self.simulation.step_simulation(duration=timedelta(seconds=2))


@pytest.fixture
def pushed_hand() -> Iterator[PushedHand]:
    robot = PandaOmron.from_description()
    arm = robot.mobile_base.torso.arm
    world = robot._world
    arm.get_joint_state_by_type(state_type=StaticJointState.PARK).apply_to(world=world)
    simulation = MujocoSim(world=world, headless=True, step_size=0.002)
    simulation.start_stepped_simulation()
    simulation.step_simulation(duration=timedelta(milliseconds=2))
    yield PushedHand(arm=arm, simulation=simulation)
    simulation.stop_simulation()


# %% feeling


def test_two_opposing_contacts_press_at_least_their_moment_over_the_hand():
    press = HandPress(
        force=np.zeros(3), moment=np.array([0.0, 3.0, 4.0]), hand_length=0.1
    )

    assert press.strength == pytest.approx(50.0)


@pytest.mark.skipif(
    not runs_in_continuous_integration(), reason="MuJoCo tests only run in CI"
)
@pytest.mark.parametrize("direction", np.eye(3).tolist())
def test_the_hand_feels_what_it_presses_back_with(
    pushed_hand: PushedHand, direction: list[float]
):
    push = 30.0 * np.array(direction)
    sense = JointTorqueSense(arm=pushed_hand.arm, simulation=pushed_hand.simulation)

    pushed_hand.push(force=push)

    press = sense.felt_press()
    assert press.force == pytest.approx(-push, abs=1.0)
    assert press.moment == pytest.approx(np.zeros(3), abs=0.1)


# %% giving way


def test_the_hand_may_press_as_hard_as_a_finger(pushed_hand: PushedHand):
    giving_way = ArmGivingWay.from_grip(
        arm=pushed_hand.arm, simulation=pushed_hand.simulation
    )

    assert giving_way.largest_press == PandaOmronGripper.grasping_force


@pytest.mark.skipif(
    not runs_in_continuous_integration(), reason="MuJoCo tests only run in CI"
)
@pytest.mark.parametrize(
    "share_of_largest_press, gives_way", [(0.5, False), (1.5, True)]
)
def test_the_arm_gives_way_only_to_a_press_above_the_largest(
    pushed_hand: PushedHand, share_of_largest_press: float, gives_way: bool
):
    giving_way = ArmGivingWay.from_grip(
        arm=pushed_hand.arm, simulation=pushed_hand.simulation
    )
    executor = StatechartExecutor(
        context=StatechartContext(world=pushed_hand.arm._world)
    )
    pushed_hand.push(
        force=np.array([0.0, 0.0, share_of_largest_press * giving_way.largest_press])
    )
    tool_frame = pushed_hand.arm.end_effector.tool_frame
    height = tool_frame.global_pose.to_np()[2, 3]

    for _ in range(10):
        giving_way.before_tick(executor=executor)
        pushed_hand.simulation.step_simulation(duration=timedelta(milliseconds=20))

    risen = tool_frame.global_pose.to_np()[2, 3] - height
    assert (giving_way.eased_ticks > 0) == gives_way
    assert (risen > 0.01) == gives_way
