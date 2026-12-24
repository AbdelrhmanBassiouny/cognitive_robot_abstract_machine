"""What the robot knows about a failure, what it can do next, and what comes of
it."""

from __future__ import annotations

from dataclasses import dataclass, fields
from enum import Enum, StrEnum

from typing_extensions import Any, Self

from actions import Action, Repair, Report
from cases import Task

# %% what can be seen of an object


class ObjectKind(Enum):
    """What stands before the robot."""

    CUP = "cup"
    """A cup with a drink, which belongs on a tray."""

    DRAWER = "drawer"
    """A drawer, which is to be opened at its handle."""


class Colour(Enum):
    """The colour of the cup or of the handle, which tells the deliveries
    apart."""

    WHITE = "white"
    """White."""

    BLACK = "black"
    """Black."""

    RED = "red"
    """Red."""

    GREEN = "green"
    """Green."""

    BLUE = "blue"
    """Blue."""

    YELLOW = "yellow"
    """Yellow."""

    ORANGE = "orange"
    """Orange."""

    GREY = "grey"
    """Grey."""


class Ending(Enum):
    """How the failed try looked to the robot."""

    TOUCHED_ON_THE_WAY = "touched something on the way to the object"
    """The wrist felt a push while the open hand went to the object."""

    CLOSED_ON_NOTHING = "the fingers closed on nothing"
    """The fingers met each other and nothing else."""

    SLID_OUT = "the object slid out of the fingers"
    """The object was between the fingers and slid out."""

    DID_NOT_MOVE = "the drawer did not move at the allowed force"
    """The robot held the handle and pulled, and the drawer stayed shut."""

    STOPPED_HALFWAY = "the drawer moved and then stopped at the allowed force"
    """The drawer opened a little and then held against the pull."""

    SEEMED_FINE = "everything seemed to go as planned"
    """The robot noticed nothing, but afterwards the task was not done."""


# %% one failure


@dataclass(kw_only=True)
class Failure:
    """What the robot measured in its failed first try and in the small tests
    after it."""

    number: int
    """How many failures came before this one; it grows with time."""

    kind: ObjectKind
    """What stands before the robot."""

    colour: Colour
    """The colour of the cup or of the handle."""

    ending: Ending
    """How the failed try looked to the robot."""

    seen_at_x: float
    """Where the fixed camera saw the object, in millimetres away from the
    arm."""

    seen_at_y: float
    """Where the fixed camera saw the object, in millimetres to the left of the
    arm."""

    seen_at_z: float
    """Where the fixed camera saw the object, in millimetres above the worktop."""

    arm_shaking: float | None = None
    """How much the wrist still shook above the cup before the hand went down,
    in newtons; missing for a drawer."""

    height_when_touched: float | None = None
    """How high the hand was when it touched something on the way to a cup, in
    millimetres; missing otherwise."""

    way_left_when_touched: float | None = None
    """How far the hand still had to go when it touched something on the way to
    a handle, in millimetres; missing otherwise."""

    opening_after_closing: float | None = None
    """How far the fingers were apart after closing, in millimetres; a cup is
    68 wide, a handle 16; missing when they were never closed."""

    load_after_lift: float | None = None
    """The weight felt after lifting a cup, in newtons; missing when none was
    lifted."""

    opening_after_moving: float | None = None
    """How far the fingers were apart after lifting the cup or pulling the
    handle, in millimetres; missing when neither was done."""

    height_when_put_down: float | None = None
    """How high the fingertips were when the cup was put down, in millimetres;
    missing when no cup was carried to the tray."""

    hand_moved: float | None = None
    """How far the hand moved while pulling the handle, in millimetres; missing
    when it did not pull."""

    handle_moved: float | None = None
    """How far the fixed camera saw the handle move in the whole try, in
    millimetres; missing for a cup."""

    cameras_apart: float
    """Test: how far apart the fixed camera and the wrist camera see the
    object, in millimetres."""

    fingers_off: float
    """Test: how far the fingers are from where they should be when they touch
    a reference post, in millimetres."""

    shaking_after_swing: float | None = None
    """Test: how much the wrist still shakes after a fast swing of the empty
    arm, in newtons; not done for a drawer."""

    height_on_place: float | None = None
    """Test: how high something on the usual place of the tray is, in
    millimetres; not done for a drawer."""

    load_in_small_lift: float | None = None
    """Test: the weight felt while lifting the cup by one centimetre, in
    newtons; missing when no cup was between the fingers."""

    opening_change_in_small_lift: float | None = None
    """Test: how much the fingers closed further during the small lift, in
    millimetres; missing when no cup was between the fingers."""

    moved_when_pushed: float | None = None
    """Test: how far the handle went in at a push of 30 newtons, in
    millimetres; missing when no handle was between the fingers."""

    moved_when_pulled: float | None = None
    """Test: how far the handle then came out at a pull of 30 newtons, in
    millimetres; missing when no handle was between the fingers."""

    plan: Plan | None = None
    """What to do next."""

    @classmethod
    def from_measurements(
        cls,
        *,
        number: int,
        task: Task,
        colour: Colour,
        symptom: str,
        measurements: dict[str, float],
    ) -> Self:
        """
        :param number: How many failures came before.
        :param task: The task.
        :param colour: The colour of the object.
        :param symptom: How the try ended, in the words of the simulation.
        :param measurements: All readings of the try and of the tests, by their names
            in the simulation.
        :return: The failure, with readings rounded to a tenth.
        """
        found = {
            attribute.name: round(float(measurements[reading.value]), 1) + 0.0
            for attribute in fields(cls)
            for reading in Reading
            if reading.name.lower().removesuffix("_of_handle") == attribute.name
            and reading.value in measurements
        }
        return cls(
            number=number,
            kind=ObjectKind(task.value),
            colour=colour,
            ending=Ending(symptom),
            **found,
        )

    @property
    def known(self) -> dict[str, Any]:
        """
        Every measurement that is not missing, by name, without the plan.
        """
        return {
            name: value.name if isinstance(value, Enum) else value
            for name, value in vars(self).items()
            if name != "plan" and value is not None
        }


class Reading(StrEnum):
    """What the simulation calls the reading behind each attribute."""

    SEEN_AT_X = "fixed_camera_x_mm"
    """For ``seen_at_x``."""

    SEEN_AT_Y = "fixed_camera_y_mm"
    """For ``seen_at_y``."""

    SEEN_AT_Z = "fixed_camera_z_mm"
    """For ``seen_at_z``."""

    ARM_SHAKING = "wrist_shaking_n"
    """For ``arm_shaking``."""

    HEIGHT_WHEN_TOUCHED = "height_when_touched_mm"
    """For ``height_when_touched``."""

    WAY_LEFT_WHEN_TOUCHED = "way_left_when_touched_mm"
    """For ``way_left_when_touched``."""

    OPENING_AFTER_CLOSING = "opening_after_closing_mm"
    """For ``opening_after_closing``."""

    LOAD_AFTER_LIFT = "load_after_lift_n"
    """For ``load_after_lift``."""

    OPENING_AFTER_MOVING = "opening_after_lift_mm"
    """For ``opening_after_moving`` of a cup."""

    OPENING_AFTER_MOVING_OF_HANDLE = "opening_after_pulling_mm"
    """For ``opening_after_moving`` of a handle."""

    HEIGHT_WHEN_PUT_DOWN = "height_when_put_down_mm"
    """For ``height_when_put_down``."""

    HAND_MOVED = "hand_moved_mm"
    """For ``hand_moved``."""

    HANDLE_MOVED = "handle_moved_mm"
    """For ``handle_moved``."""

    CAMERAS_APART = "cameras_apart_mm"
    """For ``cameras_apart``."""

    FINGERS_OFF = "fingers_off_mm"
    """For ``fingers_off``."""

    SHAKING_AFTER_SWING = "wrist_shaking_after_swing_n"
    """For ``shaking_after_swing``."""

    HEIGHT_ON_PLACE = "height_on_place_1_mm"
    """For ``height_on_place``."""

    LOAD_IN_SMALL_LIFT = "load_n"
    """For ``load_in_small_lift``."""

    OPENING_CHANGE_IN_SMALL_LIFT = "opening_change_mm"
    """For ``opening_change_in_small_lift``."""

    MOVED_WHEN_PUSHED = "moved_in_mm"
    """For ``moved_when_pushed``."""

    MOVED_WHEN_PULLED = "moved_out_mm"
    """For ``moved_when_pulled``."""


# %% what to do next


class Plan(Enum):
    """What the robot does next: try once more with at most two changes, or
    call a person."""

    CALL_A_PERSON = "stop"
    """Do not try again."""

    SAME_AGAIN = "try:"
    """The same try once more."""

    LOOK_CLOSER = "try:look_closer"
    """Look with the camera on the wrist from close by, instead of the fixed
    camera."""

    RECALIBRATE = "try:recalibrate_hand"
    """Touch a reference post first and correct where the fingers are."""

    SQUEEZE = "try:squeeze_harder"
    """Hold with three times the usual force."""

    SLOW = "try:move_slowly"
    """Cups only: move at a fifth of the usual speed."""

    CHECK_PLACE = "try:check_place"
    """Cups only: look at the tray from above first and choose a clear place."""

    PUSH_FIRST = "try:push_first"
    """Drawers only: push the drawer in before pulling."""

    PULL_HARDER = "try:pull_harder"
    """Drawers only: hold with three times the usual force and pull almost four times as hard."""

    LOOK_CLOSER_AND_RECALIBRATE = "try:look_closer+recalibrate_hand"
    """Both changes."""

    LOOK_CLOSER_AND_SQUEEZE = "try:look_closer+squeeze_harder"
    """Both changes."""

    RECALIBRATE_AND_SQUEEZE = "try:recalibrate_hand+squeeze_harder"
    """Both changes."""

    LOOK_CLOSER_AND_SLOW = "try:look_closer+move_slowly"
    """Both changes."""

    RECALIBRATE_AND_SLOW = "try:move_slowly+recalibrate_hand"
    """Both changes."""

    SQUEEZE_AND_SLOW = "try:move_slowly+squeeze_harder"
    """Both changes."""

    LOOK_CLOSER_AND_CHECK_PLACE = "try:check_place+look_closer"
    """Both changes."""

    RECALIBRATE_AND_CHECK_PLACE = "try:check_place+recalibrate_hand"
    """Both changes."""

    SQUEEZE_AND_CHECK_PLACE = "try:check_place+squeeze_harder"
    """Both changes."""

    SLOW_AND_CHECK_PLACE = "try:check_place+move_slowly"
    """Both changes."""

    LOOK_CLOSER_AND_PUSH_FIRST = "try:look_closer+push_first"
    """Both changes."""

    RECALIBRATE_AND_PUSH_FIRST = "try:push_first+recalibrate_hand"
    """Both changes."""

    SQUEEZE_AND_PUSH_FIRST = "try:push_first+squeeze_harder"
    """Both changes."""

    LOOK_CLOSER_AND_PULL_HARDER = "try:look_closer+pull_harder"
    """Both changes."""

    RECALIBRATE_AND_PULL_HARDER = "try:pull_harder+recalibrate_hand"
    """Both changes."""

    PUSH_FIRST_AND_PULL_HARDER = "try:pull_harder+push_first"
    """Both changes."""

    @classmethod
    def available(cls, *, task: Task) -> list[Self]:
        """
        :param task: A task.
        :return: Every plan that makes sense there. Pulling harder already squeezes
            harder, so that pair is left out.
        """
        repairs = set(Repair.available(task=task))
        return [
            plan
            for plan in cls
            if plan is cls.CALL_A_PERSON
            or Action.from_label(label=plan.value).repairs <= repairs
        ]


class Outcome(Enum):
    """What came of a plan, with what it counts."""

    SOLVED = 1.0
    """The task is done."""

    CALLED = 0.0
    """A person was called."""

    NOT_SOLVED = -0.25
    """Nothing broke, but the task is not done and time was lost."""

    BROKEN = -1.0
    """The cup or the handle is broken, or the drink is spilled."""

    @property
    def words(self) -> str:
        """The outcome as a language model reads it."""
        return self.name.lower().replace("_", " ")

    @classmethod
    def from_report(cls, *, report: Report) -> Self:
        """
        :param report: What the simulation reports of a try.
        :return: What came of it.
        """
        if report.damaged:
            return cls.BROKEN
        return cls.SOLVED if report.solved else cls.NOT_SOLVED
