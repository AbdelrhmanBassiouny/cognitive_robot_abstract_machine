"""
Run ``run_task.py`` unchanged, and save which kitchen the run was given.

The first argument is the file the kitchen is written to; all others are passed on::

    python run_saving_the_kitchen.py kitchen.json OpenOven --robot panda_omron --physics --seed 0
"""

from __future__ import annotations

import json
import runpy
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from typing_extensions import Any, Self

from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.tasks import RoboCasaAtomicTask

# %% the kitchen of a run


@dataclass(kw_only=True)
class PlacedThing:
    """
    A fixture or an object, and where it stood when the kitchen was composed.
    """

    name: str
    """
    The name RoboCasa gives it.
    """

    model: str
    """
    The class of a fixture, or the model file of an object.
    """

    position: list[float]
    """
    Its position in the world frame, in metres.
    """


@dataclass(kw_only=True)
class ComposedKitchen:
    """
    What identifies the kitchen a run was given.
    """

    episode_description: dict[str, Any]
    """
    RoboCasa's own description of the episode: layout, style, instruction and drawn task
    settings.
    """

    fixtures: list[PlacedThing]
    """
    Every fixture of the kitchen.
    """

    objects: list[PlacedThing]
    """
    Every loose object of the task.
    """

    joint_positions: dict[str, float]
    """
    The position of every joint of the fixtures that did not start at 0.
    """

    robot_start: list[list[float]]
    """
    The pose of the robot's base before its first motion, as a matrix.
    """

    @classmethod
    def from_episode(cls, *, episode: RoboCasaEpisode) -> Self:
        """
        :param episode: An episode no motion was performed in yet.
        :return: Its kitchen.
        """
        environment = episode.environment
        model, data = environment.sim.model, environment.sim.data
        return cls(
            episode_description=environment.get_ep_meta(),
            fixtures=[
                PlacedThing(
                    name=name,
                    model=fixture.__class__.__name__,
                    position=[float(value) for value in fixture.pos],
                )
                for name, fixture in environment.fixtures.items()
            ],
            objects=[
                PlacedThing(
                    name=name,
                    model=str(placed.mjcf_path).split("/assets/")[-1],
                    position=data.body_xpos[environment.obj_body_id[name]].tolist(),
                )
                for name, placed in environment.objects.items()
            ],
            joint_positions={
                connection.name.name: float(connection.position)
                for connection in episode.judge.mirror.fixture_joints
                if not connection.name.name.startswith("robot0_")
                and abs(connection.position) > 1e-6
            },
            robot_start=episode.robot.root.global_pose.to_np().tolist(),
        )


# %% running the task

if __name__ == "__main__":
    kitchen_file = Path(sys.argv.pop(1))
    compose = RoboCasaAtomicTask.compose

    def compose_and_save(task: RoboCasaAtomicTask) -> RoboCasaEpisode:
        """
        :param task: The task to compose an episode of.
        :return: The episode, its kitchen saved.
        """
        episode = compose(task)
        kitchen = ComposedKitchen.from_episode(episode=episode)
        kitchen_file.write_text(json.dumps(asdict(kitchen), indent=1, default=str))
        return episode

    RoboCasaAtomicTask.compose = compose_and_save
    script = (
        Path(__file__).parents[1] / "scripts" / "robocasa_atomic_tasks" / "run_task.py"
    )
    sys.argv[0] = str(script)
    runpy.run_path(str(script), run_name="__main__")
