"""
Costly tries in plain words for a visitor: the methods, repairs, tests and causes.
"""

from __future__ import annotations

from enum import StrEnum

from actions import Probe, Repair, Symptom
from cases import Source

# %% methods


class MethodName(StrEnum):
    """
    The methods of costly tries by the name they are saved under.
    """

    SYMPTOM_ORDER = "order by symptom"
    TESTS = "worthwhile tests, then repair"
    ALL_TESTS = "all tests, then repair"
    SOURCE_GIVEN = "source given"
    FIXED_ORDER = "fixed order"
    CAREFUL = "careful first"
    LANGUAGE_MODEL = "language model"

    @property
    def words(self) -> str:
        """
        :return: The name the viewer hears and reads.
        """
        return {
            MethodName.SYMPTOM_ORDER: "Rule robot",
            MethodName.TESTS: "Testing robot",
            MethodName.ALL_TESTS: "Robot that always tests",
            MethodName.SOURCE_GIVEN: "Told robot",
            MethodName.FIXED_ORDER: "One rule for all failures",
            MethodName.CAREFUL: "Careful rule, force last",
            MethodName.LANGUAGE_MODEL: "Language model, no examples",
        }[self]

    @property
    def knowledge(self) -> str:
        """
        :return: What it goes by.
        """
        return {
            MethodName.SYMPTOM_ORDER: "sees only how the first try ended",
            MethodName.TESTS: "runs small tests to find the cause",
            MethodName.ALL_TESTS: "runs every test it has",
            MethodName.SOURCE_GIVEN: "is told the true cause, for free",
            MethodName.FIXED_ORDER: "always does the same",
            MethodName.CAREFUL: "harmless repairs first, force last",
            MethodName.LANGUAGE_MODEL: "decides from the reports",
        }[self]

    @property
    def color(self) -> str:
        """
        :return: Its colour in every picture.
        """
        return {
            MethodName.SYMPTOM_ORDER: "#eb6834",
            MethodName.TESTS: "#4a3aa7",
            MethodName.ALL_TESTS: "#8a909b",
            MethodName.SOURCE_GIVEN: "#2a78d6",
            MethodName.FIXED_ORDER: "#8a909b",
            MethodName.CAREFUL: "#8a909b",
            MethodName.LANGUAGE_MODEL: "#8a909b",
        }[self]


# %% what a robot does and finds


def describe_repair(*, repair: Repair) -> str:
    """
    :param repair: A repair.
    :return: It in a few words.
    """
    return {
        Repair.LOOK_CLOSER: "look closer",
        Repair.RECALIBRATE_HAND: "recalibrate the hand",
        Repair.SQUEEZE_HARDER: "squeeze harder",
        Repair.MOVE_SLOWLY: "move slowly",
        Repair.CHECK_PLACE: "check the tray",
        Repair.PUSH_FIRST: "push first",
        Repair.PULL_HARDER: "pull harder",
    }[repair]


def describe_probe(*, probe: Probe) -> str:
    """
    :param probe: A test.
    :return: What the robot does in it.
    """
    return {
        Probe.COMPARE_CAMERAS: "compares its two cameras",
        Probe.TOUCH_POST: "touches a post with known place",
        Probe.SMALL_LIFT: "lifts the cup a little",
        Probe.SHAKE_ARM: "swings its arm and feels the shaking",
        Probe.LOOK_AT_PLACE: "looks at the tray from above",
        Probe.WIGGLE: "wiggles the drawer",
    }[probe]


def describe_source(*, source: Source) -> str:
    """
    :param source: What a failure comes from.
    :return: It in a few words.
    """
    return {
        Source.CAMERA_OFF: "the fixed camera is shifted",
        Source.HAND_OFF: "the hand is bent",
        Source.SLIPPERY: "the object is slippery",
        Source.WOBBLY: "the robot's stand wobbles",
        Source.PLACE_NOT_FLAT: "a flat thing is on the tray",
        Source.BUMPED: "somebody bumped the cup once",
        Source.LATCHED: "a push latch holds the drawer",
        Source.STUCK: "the drawer runs very hard",
        Source.LOCKED: "the drawer is locked",
        Source.MIRRORED: "a reflection shifts what all cameras see",
        Source.OVERFULL: "the cup is much heavier than usual",
        Source.STOOL_IN_THE_WAY: "a stool stands in the way",
        Source.CLOSES_ITSELF: "a spring closes the drawer again",
    }[source]


def describe_symptom(*, symptom: Symptom) -> str:
    """
    :param symptom: How the first try ended for the robot.
    :return: It in a few words.
    """
    return {
        Symptom.TOUCHED_ON_THE_WAY: "touched something on the way",
        Symptom.CLOSED_ON_NOTHING: "fingers closed on nothing",
        Symptom.LOST_GRIP: "slid out of the fingers",
        Symptom.DID_NOT_MOVE: "drawer did not move",
        Symptom.STOPPED_HALFWAY: "drawer stopped halfway",
        Symptom.PUT_DOWN: "all seemed to go as planned",
    }[symptom]


def join_words(*, words: list[str]) -> str:
    """
    :param words: A few things.
    :return: They as a list in a sentence.
    """
    if len(words) < 2:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"
