"""
What a robot can do after a failure: try again in some way, test something, or stop.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from itertools import combinations

from cases import Task

# %% repairs


class Repair(StrEnum):
    """
    A change to how the next try is done.

    Any set of them can be used in one try; the empty set repeats the try as it was.
    """

    LOOK_CLOSER = "look_closer"
    RECALIBRATE_HAND = "recalibrate_hand"
    SQUEEZE_HARDER = "squeeze_harder"
    MOVE_SLOWLY = "move_slowly"
    CHECK_PLACE = "check_place"
    PUSH_FIRST = "push_first"
    PULL_HARDER = "pull_harder"

    @classmethod
    def available(cls, *, task: Task) -> tuple[Repair, ...]:
        """
        :param task: The task.
        :return: The repairs that make sense there.
        """
        shared = (cls.LOOK_CLOSER, cls.RECALIBRATE_HAND, cls.SQUEEZE_HARDER)
        return (
            shared
            + {
                Task.CUP: (cls.MOVE_SLOWLY, cls.CHECK_PLACE),
                Task.DRAWER: (cls.PUSH_FIRST, cls.PULL_HARDER),
            }[task]
        )

    @property
    def meaning(self) -> str:
        """
        :return: What it does, in words.
        """
        return {
            Repair.LOOK_CLOSER: "look with the camera on the wrist from close by, instead of trusting the fixed camera",
            Repair.RECALIBRATE_HAND: "touch a reference post first and correct where the fingers are",
            Repair.SQUEEZE_HARDER: "hold with three times the usual force",
            Repair.MOVE_SLOWLY: "move at a fifth of the usual speed",
            Repair.CHECK_PLACE: "look at the tray from above first and put the cup on a clear place",
            Repair.PUSH_FIRST: "push the drawer in with 40 N before pulling",
            Repair.PULL_HARDER: "squeeze hard and pull with up to 110 N instead of 30 N",
        }[self]


# %% tests


class Probe(StrEnum):
    """
    A small action done only to find out what is wrong.
    """

    COMPARE_CAMERAS = "compare_cameras"
    TOUCH_POST = "touch_post"
    SMALL_LIFT = "small_lift"
    SHAKE_ARM = "shake_arm"
    LOOK_AT_PLACE = "look_at_place"
    WIGGLE = "wiggle"

    @classmethod
    def available(cls, *, task: Task) -> tuple[Probe, ...]:
        """
        :param task: The task.
        :return: The tests that make sense there.
        """
        return (cls.COMPARE_CAMERAS, cls.TOUCH_POST) + {
            Task.CUP: (cls.SMALL_LIFT, cls.SHAKE_ARM, cls.LOOK_AT_PLACE),
            Task.DRAWER: (cls.WIGGLE,),
        }[task]

    @property
    def meaning(self) -> str:
        """
        :return: What it does and measures, in words.
        """
        return {
            Probe.COMPARE_CAMERAS: "move near the object and measure how far apart the fixed and the wrist camera see it",
            Probe.TOUCH_POST: "touch a reference post and measure how far the fingers are from where they should be",
            Probe.SMALL_LIFT: "look closer, grasp the cup with the usual force, lift it 1 cm for a second and put it back; measures whether it slides",
            Probe.SHAKE_ARM: "swing the empty arm fast, stop, and measure how much the wrist still shakes",
            Probe.LOOK_AT_PLACE: "look at the place on the tray from above and measure how high something on it is",
            Probe.WIGGLE: "look closer, grasp the handle, push with 30 N and pull with 30 N; measures how far the hand moves each way",
        }[self]


# %% one decision


@dataclass(kw_only=True, frozen=True)
class Action:
    """
    One thing the robot does next: exactly one of a try, a test, or stopping.
    """

    repairs: frozenset[Repair] | None = None
    """
    The repairs of a try, None if this is no try.
    """

    test: Probe | None = None
    """
    The test, None if this is no test.
    """

    @property
    def is_stop(self) -> bool:
        """
        :return: Whether the robot stops here and calls a person.
        """
        return self.repairs is None and self.test is None

    @property
    def label(self) -> str:
        """
        :return: A short name that is the same for the same action.
        """
        if self.test is not None:
            return f"test:{self.test}"
        if self.repairs is None:
            return "stop"
        return "try:" + "+".join(sorted(self.repairs))

    @classmethod
    def from_label(cls, *, label: str) -> Action:
        """
        :param label: A :attr:`label`.
        :return: The action with that label.
        """
        kind, _, content = label.partition(":")
        if kind == "test":
            return cls(test=Probe(content))
        if kind == "stop":
            return cls()
        return cls(
            repairs=frozenset(Repair(item) for item in content.split("+") if item)
        )

    @classmethod
    def all_tries(cls, *, task: Task) -> list[Action]:
        """
        :param task: The task.
        :return: A try with every possible set of repairs.
        """
        repairs = Repair.available(task=task)
        return [
            cls(repairs=frozenset(chosen))
            for size in range(len(repairs) + 1)
            for chosen in combinations(repairs, size)
        ]


# %% what the robot perceives of an action


class Symptom(StrEnum):
    """
    How a try ended, as far as the robot itself can tell.
    """

    TOUCHED_ON_THE_WAY = "touched something on the way to the object"
    CLOSED_ON_NOTHING = "the fingers closed on nothing"
    LOST_GRIP = "the object slid out of the fingers"
    DID_NOT_MOVE = "the drawer did not move at the allowed force"
    STOPPED_HALFWAY = "the drawer moved and then stopped at the allowed force"
    PUT_DOWN = "everything seemed to go as planned"


@dataclass(kw_only=True)
class Report:
    """
    What the robot perceives of one action.
    """

    action: str
    """
    The label of the action.
    """

    symptom: Symptom | None = None
    """
    How a try ended; None for a test.
    """

    measurements: dict[str, float] = field(default_factory=dict)
    """
    What was measured, by a name that carries the unit.
    """

    seconds: float = 0.0
    """
    The robot time it took.
    """

    solved: bool = False
    """
    Whether the task is now done; a person or the fixed camera would tell the robot.
    """

    damaged: bool = False
    """
    Whether something was broken or spilled, which ends the case.
    """
