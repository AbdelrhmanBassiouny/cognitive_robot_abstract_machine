"""
The form in which a difference between two plans is stated, and in which the cases of the
experiment say what they expect to be stated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from cramph.node import StatechartNode

# %% the kinds of change


class ChangeKind(StrEnum):
    """
    What can differ in meaning between two plans.
    """

    PARAMETER_CHANGED = "parameter changed"
    """
    A step is carried out with another value.
    """

    STEP_ADDED = "step added"
    """
    The robot does something it did not do before.
    """

    STEP_REMOVED = "step removed"
    """
    The robot no longer does something.
    """

    STEP_MOVED = "step moved"
    """
    The robot does the same, in another order.
    """

    STEPS_ENCLOSED = "steps enclosed"
    """
    Steps the plan already had are now carried out under the control of another step,
    such as one that tries them again or runs them at the same time.
    """

    STEPS_RELEASED = "steps released"
    """
    Steps are no longer carried out under the control of another step.
    """

    CONDITION_CHANGED = "condition changed"
    """
    A choice the plan leaves open is restricted by another condition.
    """


class OrderConsequence(StrEnum):
    """
    Whether the order of two steps matters to what the robot does to the world.
    """

    NONE = "the order makes no difference"
    """
    Neither step changes anything the other one reads or changes.
    """

    POSSIBLE = "the order can make a difference"
    """
    One step changes something the other one reads or changes, or may do so.
    """


# %% a difference, as stated and as expected


@dataclass(frozen=True, kw_only=True)
class ChangedPlace:
    """
    A place in a plan at which a change shows.
    """

    step_type: type[StatechartNode]
    """
    The kind of step that differs.
    """

    parameter: str | None = None
    """
    The parameter of the step that differs, or ``None`` if the step as a whole does.
    """


@dataclass(kw_only=True)
class StatedChange:
    """
    One statement about what the robot does differently.
    """

    kind: ChangeKind
    """
    What differs.
    """

    places: list[ChangedPlace]
    """
    Every place in the plan at which this one change shows.
    """

    sentence: str
    """
    The change in words.
    """


@dataclass(kw_only=True)
class ExpectedChange:
    """
    One statement a report has to contain to have the right meaning.
    """

    kind: ChangeKind
    """
    What differs.
    """

    place: ChangedPlace
    """
    One place at which the change shows.
    """

    words: list[str] = field(default_factory=list)
    """
    What the sentence has to contain, whatever the case of its letters.
    """

    def is_stated_by(self, *, stated_change: StatedChange) -> bool:
        """
        :param stated_change: A statement of a report.
        :return: Whether the statement says what is expected.
        """
        sentence = stated_change.sentence.lower()
        return (
            stated_change.kind is self.kind
            and self.place in stated_change.places
            and all(word.lower() in sentence for word in self.words)
        )


# %% a report


@dataclass(kw_only=True)
class PlanReport:
    """
    Everything that is stated about the difference between two plans.
    """

    changes: list[StatedChange]
    """
    The statements, none if the plans mean the same.
    """

    @property
    def text(self) -> str:
        """
        The report as a reader sees it, one statement on each line.
        """
        return "\n".join(change.sentence for change in self.changes)

    def states_exactly(self, *, expected_changes: list[ExpectedChange]) -> bool:
        """
        :param expected_changes: What the difference between the plans means.
        :return: Whether the report states all of it and nothing else.
        """
        return (
            len(self.changes) == len(expected_changes)
            and all(
                any(
                    expected.is_stated_by(stated_change=change)
                    for change in self.changes
                )
                for expected in expected_changes
            )
            and all(
                any(
                    expected.is_stated_by(stated_change=change)
                    for expected in expected_changes
                )
                for change in self.changes
            )
        )
