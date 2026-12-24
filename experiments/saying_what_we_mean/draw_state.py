"""
Draws one saved end state as a picture, from its joint positions alone.

python draw_state.py <states.json> <name of the end state> <picture.png>
"""

from __future__ import annotations

import sys
from pathlib import Path

import mujoco
import numpy
from PIL import Image

from kitchen import Kitchen
from situation import TaskStates

# %% drawing


def draw(
    *,
    states: TaskStates,
    name: str,
    width: int = 960,
    height: int = 720,
    away: float = 1.6,
) -> Image.Image:
    """
    :param states: The task with its end states.
    :param name: The end state to draw.
    :param width: The picture's width in pixels.
    :param height: Its height.
    :param away: How far the camera stands from the middle of the things, in metres.
    :return: The kitchen seen from above and beside the robot.
    """
    kitchen = Kitchen(task=states.task, seed=states.seed)
    [end_state] = [state for state in states.end_states if state.name == name]
    simulation = kitchen.environment.sim
    simulation.data.qpos[:] = end_state.simulator_positions
    simulation.forward()
    model, data = simulation.model._model, simulation.data._data
    model.vis.global_.offwidth, model.vis.global_.offheight = width, height
    things = numpy.array(
        [kitchen.pose(thing)[0] for thing in kitchen.environment.objects]
    )
    robot = data.body("mobilebase0_base").xpos
    camera = mujoco.MjvCamera()
    camera.lookat[:] = things.mean(axis=0)
    towards = things.mean(axis=0)[:2] - robot[:2]
    camera.azimuth = numpy.degrees(numpy.arctan2(towards[1], towards[0])) + 50
    camera.elevation, camera.distance = -45, away
    options = mujoco.MjvOption()
    options.geomgroup[0] = 0
    with mujoco.Renderer(model, height=height, width=width) as renderer:
        renderer.update_scene(data, camera=camera, scene_option=options)
        return Image.fromarray(renderer.render())


if __name__ == "__main__":
    draw(states=TaskStates.load(Path(sys.argv[1])), name=sys.argv[2]).save(sys.argv[3])
