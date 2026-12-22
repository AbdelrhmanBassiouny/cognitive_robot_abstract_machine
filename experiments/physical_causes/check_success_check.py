"""
Shows the success check states that are not a success, and one that is.

Usage: python check_success_check.py
"""

from __future__ import annotations

import mujoco
import numpy as np

from faults import RunSetting
from real_world import RealWorld
from robot import Run

# %% states


def put_can(*, world: RealWorld, position: tuple[float, float, float]) -> None:
    """
    Puts the can upright and still at ``position``.
    """
    body = world.model.body("Can_main")
    address = world.model.jnt_qposadr[body.jntadr[0]]
    velocity = world.model.jnt_dofadr[body.jntadr[0]]
    world.data.qpos[address : address + 7] = [*position, 1, 0, 0, 0]
    world.data.qvel[velocity : velocity + 6] = 0
    mujoco.mj_forward(world.model, world.data)


if __name__ == "__main__":
    run = Run(setting=RunSetting(identifier="check", seed=1, faults=()))
    run.robot.go_to_ready_pose()
    for expected, name, position in (
        (True, "in its compartment", (0.20, 0.40, 0.862)),
        (False, "in the compartment beside it", (0.00, 0.40, 0.862)),
        (False, "still in the first bin", (0.10, -0.25, 0.862)),
        (False, "falling above its compartment", (0.20, 0.40, 2.2)),
    ):
        put_can(world=run.world, position=position)
        if name.startswith("falling"):
            earlier = run.world.true_position(label="Can")
            judged = run.world.judge_success(earlier_position=np.array(position))
        else:
            judged = run.wait_and_judge()
        print(f"{name}: judged {judged}, expected {expected}")
