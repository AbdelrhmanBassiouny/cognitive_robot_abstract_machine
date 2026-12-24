"""The failed grasps the question step is tried on.

They come from the simulation in ``experiments/costly_tries`` on the
branch ``experiment/costly-tries``: a robot arm failed to put a cup on a
tray, then did five small tests, and every single repair was tried from
the same state.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from typing_extensions import Any, Self

# %% what a robot can know and do


class Ending(Enum):
    """How the failed try looked to the robot."""

    TOUCHED_ON_THE_WAY = "touched something on the way to the object"
    """The wrist felt a push while the open hand went down to the cup."""

    CLOSED_ON_NOTHING = "the fingers closed on nothing"
    """The fingers met each other and no cup."""

    SLID_OUT = "the object slid out of the fingers"
    """The cup was between the fingers and slid out while it was lifted or
    carried."""

    SEEMED_FINE = "everything seemed to go as planned"
    """The robot noticed nothing, but the cup did not stand on the tray
    afterwards."""


class Repair(Enum):
    """The one change that makes the next try work."""

    NONE = ""
    """The same try works when it is simply done again."""

    LOOK_CLOSER = "look_closer"
    """Look with the camera on the wrist from close by, instead of the fixed
    camera."""

    RECALIBRATE_HAND = "recalibrate_hand"
    """Touch a reference post first and correct where the fingers are."""

    SQUEEZE_HARDER = "squeeze_harder"
    """Hold with three times the usual force."""

    MOVE_SLOWLY = "move_slowly"
    """Move at a fifth of the usual speed."""

    CHECK_PLACE = "check_place"
    """Look at the tray from above first and put the cup on a clear place."""


# %% a case


@dataclass(kw_only=True)
class FailedGrasp:
    """What the robot measured in a failed try and in the small tests after
    it."""

    ending: Ending
    """How the failed try looked to the robot."""

    cup_seen_at_x: float
    """Where the fixed camera saw the cup, in millimetres away from the arm."""

    cup_seen_at_y: float
    """Where the fixed camera saw the cup, in millimetres to the left of the
    arm."""

    arm_shaking: float
    """How much the wrist still shook above the cup before the hand went down,
    in newtons."""

    height_when_touched: float | None = None
    """How high the hand was when it touched something on the way, in
    millimetres; missing when it touched nothing."""

    opening_after_closing: float | None = None
    """How far the fingers were apart after closing, in millimetres; the cup is
    68 wide; missing when the hand touched something on the way."""

    load_after_lift: float | None = None
    """The weight felt after lifting, in newtons; missing when nothing was
    lifted."""

    opening_after_lift: float | None = None
    """How far the fingers were apart after lifting, in millimetres; missing
    when nothing was lifted."""

    height_when_put_down: float | None = None
    """How high the fingertips were when the cup was put down, in millimetres;
    missing when the cup was not carried to the tray."""

    cameras_apart: float
    """Test: how far apart the fixed camera and the wrist camera see the cup,
    in millimetres."""

    fingers_off: float
    """Test: how far the fingers are from where they should be when they touch
    a reference post, in millimetres."""

    shaking_after_swing: float
    """Test: how much the wrist still shakes after a fast swing of the empty
    arm, in newtons."""

    height_on_place: float
    """Test: how high something on the usual place of the tray is, in
    millimetres."""

    load_in_small_lift: float | None = None
    """Test: the weight felt while lifting the cup by one centimetre, in
    newtons; missing when the cup was not between the fingers."""

    opening_change_in_small_lift: float | None = None
    """Test: how much the fingers closed further during the small lift, in
    millimetres; missing when the cup was not between the fingers."""

    repair: Repair | None = None
    """The one change that makes the next try work."""

    @classmethod
    def from_json(cls, *, data: dict[str, Any]) -> Self:
        """
        :param data: What was stored about a case.
        :return: The case, without its repair.
        """
        measured, tests = data["measurements"], data["tests"]
        values = {
            "cup_seen_at_x": measured["fixed_camera_x_mm"],
            "cup_seen_at_y": measured["fixed_camera_y_mm"],
            "arm_shaking": measured["wrist_shaking_n"],
            "height_when_touched": measured.get("height_when_touched_mm"),
            "opening_after_closing": measured.get("opening_after_closing_mm"),
            "load_after_lift": measured.get("load_after_lift_n"),
            "opening_after_lift": measured.get("opening_after_lift_mm"),
            "height_when_put_down": measured.get("height_when_put_down_mm"),
            "cameras_apart": tests["compare_cameras"]["cameras_apart_mm"],
            "fingers_off": tests["touch_post"]["fingers_off_mm"],
            "shaking_after_swing": tests["shake_arm"]["wrist_shaking_after_swing_n"],
            "height_on_place": tests["look_at_place"]["height_on_place_1_mm"],
            "load_in_small_lift": tests["small_lift"].get("load_n"),
            "opening_change_in_small_lift": tests["small_lift"].get(
                "opening_change_mm"
            ),
        }
        return cls(
            ending=Ending(data["symptom"]),
            **{
                attribute_name: None if value is None else round(value, 1)
                for attribute_name, value in values.items()
            },
        )


# %% all cases


@dataclass(kw_only=True)
class PracticeCase:
    """A case and the repair that is taken as its right conclusion."""

    case: FailedGrasp
    """What the robot measured."""

    repair: Repair | None
    """The one repair that works, or the first of several that do; ``None``
    when no single one does."""

    @classmethod
    def load_all(cls) -> list[Self]:
        """
        :return: Every stored case, in the stored order.
        """
        path = Path(__file__).parent / "results" / "practice_cases.json.gz"
        return [
            cls(
                case=FailedGrasp.from_json(data=data),
                repair=next(
                    (
                        repair
                        for repair in Repair
                        if repair.value in data["solving_repairs"]
                    ),
                    None,
                ),
            )
            for data in json.loads(gzip.decompress(path.read_bytes()))
        ]
