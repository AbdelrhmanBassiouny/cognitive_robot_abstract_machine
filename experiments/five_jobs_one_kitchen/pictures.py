"""
Draws the shared kitchen: from above, and close to the things of one job.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy
from PIL import Image

from names import SharedName
from room import Room

# %% cameras


def draw(
    *,
    room: Room,
    middle: numpy.ndarray,
    away: float,
    azimuth: float,
    elevation: float,
    file: Path,
    width: int = 800,
    height: int = 600,
) -> None:
    """
    :param room: The kitchen as it is now.
    :param middle: What the camera looks at.
    :param away: How far it is from there, in metres.
    :param azimuth: From which side it looks, in degrees.
    :param elevation: How far down it looks, in degrees below zero.
    :param file: Where to write the picture.
    :param width: The picture's width in pixels.
    :param height: Its height.
    """
    room.model.vis.global_.offwidth = width
    room.model.vis.global_.offheight = height
    camera = mujoco.MjvCamera()
    camera.lookat[:] = middle
    camera.distance, camera.azimuth, camera.elevation = away, azimuth, elevation
    options = mujoco.MjvOption()
    options.geomgroup[0] = 0
    with mujoco.Renderer(room.model, height=height, width=width) as renderer:
        renderer.update_scene(room.data, camera=camera, scene_option=options)
        Image.fromarray(renderer.render()).save(file, quality=85)


def draw_room(*, room: Room, file: Path) -> None:
    """
    :param room: The kitchen as it is now.
    :param file: Where to write the picture from above.
    """
    things = numpy.array([pose[0] for pose in room.start_poses.values()])
    low, high = things.min(axis=0), things.max(axis=0)
    away = 1.4 * float(numpy.linalg.norm(high - low)) + 1.0
    draw(
        room=room,
        middle=(low + high) / 2,
        away=away,
        azimuth=90,
        elevation=-89,
        file=file,
    )


@dataclass(kw_only=True, frozen=True)
class JobCamera:
    """
    A fixed camera that looks at the things of one job.
    """

    middle: numpy.ndarray
    """
    What it looks at.
    """

    away: float
    """
    How far it is from there, in metres.
    """

    azimuth: float
    """
    From which side it looks, in degrees.
    """

    elevation: float
    """
    How far down it looks, in degrees below zero.
    """

    @classmethod
    def from_job(cls, *, room: Room, job: str) -> JobCamera:
        """
        :param room: The kitchen.
        :param job: The job.
        :return: The camera from which most of the job's things are in sight, as they were
            at the start.
        """
        things = numpy.array(
            [
                pose[0] + numpy.array([0, 0, 0.08])
                for name, pose in room.start_poses.items()
                if SharedName(name).job == job
            ]
        )
        middle = (things.min(axis=0) + things.max(axis=0)) / 2
        away = 1.3 + float(numpy.linalg.norm(numpy.ptp(things, axis=0)))
        cameras = [
            cls(middle=middle, away=away * far, azimuth=azimuth, elevation=elevation)
            for far in (1.0, 0.7)
            for elevation in (-40.0, -25.0, -60.0)
            for azimuth in range(0, 360, 30)
        ]
        return max(
            cameras, key=lambda camera: camera.measure_sight(room=room, points=things)
        )

    def measure_sight(self, *, room: Room, points: numpy.ndarray) -> float:
        """
        :param room: The kitchen.
        :param points: Some points.
        :return: The shares of the ways to them that no wall and no furniture blocks,
            added up.
        """
        azimuth, elevation = numpy.radians([self.azimuth, self.elevation])
        flat = numpy.cos(elevation)
        towards = numpy.array(
            [flat * numpy.cos(azimuth), flat * numpy.sin(azimuth), numpy.sin(elevation)]
        )
        eye = self.middle - self.away * towards
        return sum(room.share_in_sight(point=point, eye=eye) for point in points)

    def draw(self, *, room: Room, file: Path) -> None:
        """
        :param room: The kitchen as it is now.
        :param file: Where to write the picture.
        """
        draw(
            room=room,
            middle=self.middle,
            away=self.away,
            azimuth=self.azimuth,
            elevation=self.elevation,
            file=file,
        )
