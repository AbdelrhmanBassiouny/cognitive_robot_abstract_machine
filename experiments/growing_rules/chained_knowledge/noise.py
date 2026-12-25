"""
How much the measurements of the simulation are off.
"""

from __future__ import annotations

from enum import Enum


class SensorNoise(Enum):
    """
    The size of the noise with the measurements that have it, in the unit of the
    measurement.
    """

    CAMERAS = (2.3, ("cameras_apart",))
    """
    The fixed camera, about 2 millimetres, and the one on the wrist, about 1.2, together.
    """

    FIXED_CAMERA = (2.0, ("handle_moved", "seen_at_x", "seen_at_y", "seen_at_z"))
    """
    The fixed camera, in millimetres.
    """

    TOUCH = (
        1.0,
        (
            "fingers_off",
            "hand_moved",
            "height_on_place",
            "height_when_put_down",
            "height_when_touched",
            "moved_when_pulled",
            "moved_when_pushed",
            "way_left_when_touched",
        ),
    )
    """
    Everything that is measured by touching, in millimetres.
    """

    FORCE = (
        0.4,
        ("arm_shaking", "load_after_lift", "load_in_small_lift", "shaking_after_swing"),
    )
    """
    The force sensor in the wrist, in newtons.
    """

    FINGERS = (
        0.4,
        (
            "opening_after_closing",
            "opening_after_moving",
            "opening_change_in_small_lift",
        ),
    )
    """
    The opening of the fingers, in millimetres.
    """


def find_noise(*, attribute_name: str) -> float:
    """
    :param attribute_name: The name of a measurement.
    :return: The size of its noise.
    """
    [noise] = [one.value[0] for one in SensorNoise if attribute_name in one.value[1]]
    return noise
