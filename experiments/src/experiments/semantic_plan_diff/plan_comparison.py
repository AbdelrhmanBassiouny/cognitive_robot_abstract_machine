"""
States what the robot does differently when one plan takes the place of another.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import cached_property

from cramph.composites import Sequence
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from cramph.world_access import WorldAccess
from coraplex.robot_plans.actions.base import Action
from experiments.semantic_plan_diff.plan_step import PlanStep
from experiments.semantic_plan_diff.scene import PlanScene
from experiments.semantic_plan_diff.stated_change import (
    ChangedPlace,
    ChangeKind,
    OrderConsequence,
    PlanReport,
    StatedChange,
)
from experiments.semantic_plan_diff.value_comparison import (
    ValueComparison,
    ValueDifference,
)
from experiments.semantic_plan_diff.wording import PlanWording

# %% a value that differs


@dataclass(kw_only=True)
class ChangedValue:
    """
    One value that takes the place of another one, at every place where it does.
    """

    difference: ValueDifference
    """
    The two values.
    """

    steps_by_parameter: dict[str, list[PlanStep]]
    """
    The steps whose value differs, by the name of the parameter in words.
    """

    places: list[ChangedPlace]
    """
    The places at which the value differs.
    """


# %% what every comparison of plans does


@dataclass(kw_only=True)
class PlanDifferenceReporter(ABC):
    """
    Reports the difference between two plans built for the same scene.
    """

    before: Sequence
    """
    The plan that is replaced.
    """

    after: Sequence
    """
    The plan that takes its place.
    """

    scene: PlanScene
    """
    What both plans are built for.
    """

    value_comparison: ValueComparison = field(default_factory=ValueComparison)
    """
    Decides which values mean the same.
    """

    _changes: list[StatedChange] = field(init=False, default_factory=list)
    """
    The statements collected so far that are not about values.
    """

    _changed_values: list[ChangedValue] = field(init=False, default_factory=list)
    """
    The differing values collected so far.
    """

    @cached_property
    def wording(self) -> PlanWording:
        """
        Puts the report into words.
        """
        return PlanWording(scene=self.scene)

    def report(self) -> PlanReport:
        """
        :return: The difference between the two plans.
        """
        self._changes, self._changed_values = [], []
        self._collect_changes()
        return PlanReport(
            changes=[
                self._state_changed_value(changed_value=changed_value)
                for changed_value in self._changed_values
            ]
            + self._changes
        )

    @abstractmethod
    def _collect_changes(self) -> None:
        """
        Compare the plans and add everything that differs to the report.
        """

    def _add_step_change(
        self, *, kind: ChangeKind, step: PlanStep, position: str
    ) -> None:
        """
        :param kind: Whether the step was added or removed.
        :param step: The step.
        :param position: Where in the plan the step is.
        """
        self._changes.append(
            StatedChange(
                kind=kind,
                places=[ChangedPlace(step_type=step.step_type)],
                sentence=f"{kind}: {self.wording.step_description(step=step)}, {position}",
            )
        )

    def _add_value_changes(self, *, before: PlanStep, after: PlanStep) -> None:
        """
        :param before: A step.
        :param after: The step of the same kind that takes its place.
        """
        for difference in self._value_differences(before=before, after=after):
            self._add_changed_value(step=after, difference=difference)
        if self.value_comparison.are_equal(
            before=before.conditions, after=after.conditions
        ):
            return
        self._changes.append(
            StatedChange(
                kind=ChangeKind.CONDITION_CHANGED,
                places=[ChangedPlace(step_type=after.step_type)],
                sentence=(
                    f"{self.wording.step_name(step=after)}: "
                    f"{self._describe_conditions(step=after)} instead of "
                    f"{self._describe_conditions(step=before)}"
                ),
            )
        )

    def _describe_conditions(self, *, step: PlanStep) -> str:
        """
        :param step: A step.
        :return: What restricts the values it leaves open.
        """
        return (
            " and ".join(
                self.wording.describe(condition) for condition in step.conditions
            )
            or "no condition"
        )

    def _value_differences(
        self, *, before: PlanStep, after: PlanStep
    ) -> list[ValueDifference]:
        """
        :param before: A step.
        :param after: A step of the same kind.
        :return: The differences between the values stated for them. A value stated for
            only one of them differs from ``None``.
        """
        names = dict.fromkeys([*before.parameters, *after.parameters])
        return [
            ValueDifference(
                path=[name, *difference.path],
                before=difference.before,
                after=difference.after,
            )
            for name in names
            for difference in self.value_comparison.differences(
                before=before.parameters.get(name), after=after.parameters.get(name)
            )
        ]

    def _add_changed_value(
        self, *, step: PlanStep, difference: ValueDifference
    ) -> None:
        """
        Add a differing value, together with the other places at which the same value
        takes the place of the same other value.

        :param step: The step the value is stated for.
        :param difference: The difference.
        """
        places = [
            ChangedPlace(step_type=step.step_type, parameter=name)
            for name in difference.path
        ]
        parameter = self._parameter_name(difference=difference)
        for changed_value in self._changed_values:
            if self._is_the_same_change(
                first=changed_value.difference, second=difference
            ):
                changed_value.places += places
                changed_value.steps_by_parameter.setdefault(parameter, []).append(step)
                return
        self._changed_values.append(
            ChangedValue(
                difference=difference,
                steps_by_parameter={parameter: [step]},
                places=places,
            )
        )

    def _is_the_same_change(
        self, *, first: ValueDifference, second: ValueDifference
    ) -> bool:
        """
        :param first: A difference.
        :param second: Another difference.
        :return: Whether the same value takes the place of the same other value.
        """
        return self.value_comparison.are_equal(
            before=first.before, after=second.before
        ) and self.value_comparison.are_equal(before=first.after, after=second.after)

    @staticmethod
    def _parameter_name(*, difference: ValueDifference) -> str:
        """
        :param difference: A difference between the values of two steps.
        :return: The name of the innermost part that differs, in words.
        """
        named_parts = [part for part in difference.path if not str(part).isdigit()]
        return str(named_parts[-1]).replace("_", " ")

    def _state_changed_value(self, *, changed_value: ChangedValue) -> StatedChange:
        """
        :param changed_value: A value that differs, with all its places.
        :return: The statement about it.
        """
        places_in_words = "; ".join(
            f"{parameter} of "
            + ", ".join(
                dict.fromkeys(self.wording.step_name(step=step) for step in steps)
            )
            for parameter, steps in changed_value.steps_by_parameter.items()
        )
        difference = self.wording.describe_difference(
            before=changed_value.difference.before,
            after=changed_value.difference.after,
        )
        return StatedChange(
            kind=ChangeKind.PARAMETER_CHANGED,
            places=changed_value.places,
            sentence=f"{places_in_words}: {difference}",
        )


# %% the steps of two plans that belong together


@dataclass(kw_only=True)
class StepAlignment:
    """
    Which steps of two lists belong together, by their positions.
    """

    before: list[PlanStep]
    """
    The steps of the first list.
    """

    after: list[PlanStep]
    """
    The steps of the second list.
    """

    in_place: dict[int, int] = field(default_factory=dict)
    """
    The steps that are in both lists in the same order, positions in the first list by
    key and in the second one by value.
    """

    moved: dict[int, int] = field(default_factory=dict)
    """
    The steps that are in both lists, but in another order.
    """

    changed: dict[int, int] = field(default_factory=dict)
    """
    The steps of the same kind whose values differ.
    """

    @property
    def pairs(self) -> dict[int, int]:
        """
        Every step that has a counterpart, by position.
        """
        return self.in_place | self.moved | self.changed

    @property
    def only_before(self) -> list[int]:
        """
        The positions of the steps that are only in the first list.
        """
        return [
            position
            for position in range(len(self.before))
            if position not in self.pairs
        ]

    @property
    def only_after(self) -> list[int]:
        """
        The positions of the steps that are only in the second list.
        """
        matched = set(self.pairs.values())
        return [
            position for position in range(len(self.after)) if position not in matched
        ]

    def anchor_of(self, *, position_before: int) -> int:
        """
        :param position_before: A position in the first list.
        :return: Where the closest step in place in front of it is in the second list,
            -1 if there is none.
        """
        return max(
            (
                after
                for before, after in self.in_place.items()
                if before < position_before
            ),
            default=-1,
        )

    def steps_passed_by(self, *, position_before: int) -> list[int]:
        """
        :param position_before: The position of a moved step in the first list.
        :return: The positions, in the first list, of the steps in place that are on the
            other side of it now.
        """
        position_after = self.moved[position_before]
        return [
            before
            for before, after in (self.in_place | self.changed).items()
            if (before < position_before) != (after < position_after)
        ]


# %% the comparison under test


@dataclass(kw_only=True)
class PlanComparison(PlanDifferenceReporter):
    """
    Compares two plans by what their steps do, whatever the way they are written:

    which steps belong together, which are new, gone or in another order, and which
    values differ in a way that reaches the motions.
    """

    _statechart_before: Statechart | None = field(init=False, default=None)
    """
    The statechart of the plan that is replaced, with its steps expanded.
    """

    def _collect_changes(self) -> None:
        self._statechart_before = Statechart(context=self.scene.context)
        self._statechart_before.add_node(node=self.before)
        Statechart(context=self.scene.context).add_node(node=self.after)
        self._compare_steps(
            before=PlanStep.from_step(step=self.before).ungrouped(),
            after=PlanStep.from_step(step=self.after).ungrouped(),
        )

    def _compare_steps(self, *, before: list[PlanStep], after: list[PlanStep]) -> None:
        """
        Add what differs between two lists of steps to the report.

        :param before: The steps that are replaced.
        :param after: The steps that take their place.
        """
        alignment = self._align(before=before, after=after)
        opened_before = self._open_step(
            steps=before,
            candidates=alignment.only_before,
            counterparts=[after[position] for position in alignment.only_after],
            kind=ChangeKind.STEPS_RELEASED,
        )
        if opened_before is not None:
            self._compare_steps(before=opened_before, after=after)
            return
        opened_after = self._open_step(
            steps=after,
            candidates=alignment.only_after,
            counterparts=[before[position] for position in alignment.only_before],
            kind=ChangeKind.STEPS_ENCLOSED,
        )
        if opened_after is not None:
            self._compare_steps(before=before, after=opened_after)
            return
        self._add_changes_of(alignment=alignment)

    def _add_changes_of(self, *, alignment: StepAlignment) -> None:
        """
        :param alignment: Two lists of steps of which every step that has a counterpart
            is matched with it.
        """
        for position_before, position_after in alignment.changed.items():
            self._add_changes_within(
                before=alignment.before[position_before],
                after=alignment.after[position_after],
            )
        for position in alignment.only_before:
            self._add_step_change(
                kind=ChangeKind.STEP_REMOVED,
                step=alignment.before[position],
                position=self._position_in_words(
                    steps=alignment.before, position=position
                ),
            )
        for position in alignment.only_after:
            self._add_step_change(
                kind=ChangeKind.STEP_ADDED,
                step=alignment.after[position],
                position=self._position_in_words(
                    steps=alignment.after, position=position
                ),
            )
        for position in alignment.moved:
            self._add_move(alignment=alignment, position_before=position)

    def _add_changes_within(self, *, before: PlanStep, after: PlanStep) -> None:
        """
        :param before: A step.
        :param after: The step of the same kind that takes its place.
        """
        self._add_value_changes(before=before, after=after)
        self._compare_steps(
            before=self._ungrouped_steps_of(step=before),
            after=self._ungrouped_steps_of(step=after),
        )

    @staticmethod
    def _ungrouped_steps_of(*, step: PlanStep) -> list[PlanStep]:
        """
        :param step: A step.
        :return: The steps stated for it, without the ones that only group others.
        """
        return [
            ungrouped_step
            for inner_step in step.stated_steps
            for ungrouped_step in inner_step.ungrouped()
        ]

    # %% which steps belong together

    def _align(self, *, before: list[PlanStep], after: list[PlanStep]) -> StepAlignment:
        """
        :param before: The steps that are replaced.
        :param after: The steps that take their place.
        :return: The steps that belong together, preferring to leave as many as possible
            unchanged and in place.
        """
        alignment = StepAlignment(before=before, after=after)
        are_equal = [
            [self._mean_the_same(before=one, after=other) for other in after]
            for one in before
        ]
        alignment.in_place = self._longest_common_steps(are_equal=are_equal)
        for position_before in alignment.only_before:
            for position_after in alignment.only_after:
                if are_equal[position_before][position_after]:
                    alignment.moved[position_before] = position_after
                    break
        for position_before in alignment.only_before:
            step = before[position_before]
            candidates = [
                position_after
                for position_after in alignment.only_after
                if after[position_after].step_type is step.step_type
            ]
            if candidates:
                anchor = alignment.anchor_of(position_before=position_before)
                alignment.changed[position_before] = min(
                    candidates,
                    key=lambda position: (
                        position < anchor,
                        self._count_differences(before=step, after=after[position]),
                    ),
                )
        return alignment

    @staticmethod
    def _longest_common_steps(*, are_equal: list[list[bool]]) -> dict[int, int]:
        """
        :param are_equal: Whether a step of the first list, by row, means the same as
            one of the second list, by column.
        :return: The longest list of equal steps that are in the same order in both.
        """
        rows = len(are_equal)
        columns = len(are_equal[0]) if rows else 0
        lengths = [[0] * (columns + 1) for _ in range(rows + 1)]
        for row in reversed(range(rows)):
            for column in reversed(range(columns)):
                lengths[row][column] = (
                    1 + lengths[row + 1][column + 1]
                    if are_equal[row][column]
                    else max(lengths[row + 1][column], lengths[row][column + 1])
                )
        common: dict[int, int] = {}
        row = column = 0
        while row < rows and column < columns:
            if are_equal[row][column]:
                common[row] = column
                row, column = row + 1, column + 1
            elif lengths[row + 1][column] >= lengths[row][column + 1]:
                row += 1
            else:
                column += 1
        return common

    def _count_differences(self, *, before: PlanStep, after: PlanStep) -> int:
        """
        :param before: A step.
        :param after: A step of the same kind.
        :return: How many of the values stated for them and their steps differ.
        """
        return len(self._value_differences(before=before, after=after)) + sum(
            self._count_differences(before=one, after=other)
            for one, other in zip(before.stated_steps, after.stated_steps)
        )

    # %% steps that mean the same

    def _mean_the_same(self, *, before: PlanStep, after: PlanStep) -> bool:
        """
        :param before: A step.
        :param after: Another step.
        :return: Whether the robot does the same in both.
        """
        if before.step_type is not after.step_type:
            return False
        inner_before = self._ungrouped_steps_of(step=before)
        inner_after = self._ungrouped_steps_of(step=after)
        return (
            not self._value_differences(before=before, after=after)
            and self.value_comparison.are_equal(
                before=before.conditions, after=after.conditions
            )
            and len(inner_before) == len(inner_after)
            and all(
                self._mean_the_same(before=one, after=other)
                for one, other in zip(inner_before, inner_after)
            )
        )

    def _value_differences(
        self, *, before: PlanStep, after: PlanStep
    ) -> list[ValueDifference]:
        """
        Differs from :meth:`PlanDifferenceReporter._value_differences` in leaving out
        the differences that are gone once the steps are expanded into motions, such as
        a default that was written out.
        """
        differences = super()._value_differences(before=before, after=after)
        if differences and self._are_expanded_alike(
            before=before.node, after=after.node
        ):
            return []
        return differences

    def _are_expanded_alike(
        self, *, before: StatechartNode | None, after: StatechartNode | None
    ) -> bool:
        """
        :param before: The node of a step.
        :param after: The node of another step of the same kind.
        :return: Whether both are actions that are expanded into the same motions.
        """
        if not (isinstance(before, Action) and isinstance(after, Action)):
            return False
        nodes_before = PlanStep.from_step(step=before).expanded_nodes
        nodes_after = PlanStep.from_step(step=after).expanded_nodes
        return (
            bool(nodes_before)
            and len(nodes_before) == len(nodes_after)
            and all(
                self._is_the_same_motion(before=one, after=other)
                for one, other in zip(nodes_before, nodes_after)
            )
        )

    def _is_the_same_motion(
        self, *, before: StatechartNode, after: StatechartNode
    ) -> bool:
        """
        :param before: A node an action was expanded into.
        :param after: A node another action was expanded into.
        :return: Whether both do the same.
        """
        if type(before) is not type(after):
            return False
        return self._mean_the_same(
            before=PlanStep.from_step(step=before), after=PlanStep.from_step(step=after)
        )

    # %% steps that contain others

    def _open_step(
        self,
        *,
        steps: list[PlanStep],
        candidates: list[int],
        counterparts: list[PlanStep],
        kind: ChangeKind,
    ) -> list[PlanStep] | None:
        """
        Put the steps inside of a step in its place if they have a counterpart in the
        other plan and the step itself has none.

        :param steps: The steps of one plan.
        :param candidates: The positions of the steps without a counterpart.
        :param counterparts: The steps of the other plan without a counterpart.
        :param kind: What it means that the step is only in this plan, if it does more
            than running the steps inside of it one after another.
        :return: The steps with one of them opened, or ``None`` if none was.
        """
        counterpart_types = {step.step_type for step in counterparts}
        for position in candidates:
            step = steps[position]
            steps_inside = [
                inner_step
                for contained_step in step.steps_inside
                for inner_step in contained_step.ungrouped()
            ]
            if counterpart_types.isdisjoint(
                self._step_types_within(steps=steps_inside)
            ):
                continue
            if not step.runs_its_steps_in_turn:
                self._add_enclosing_change(
                    kind=kind, step=step, steps_inside=steps_inside
                )
            return steps[:position] + steps_inside + steps[position + 1 :]
        return None

    def _step_types_within(self, *, steps: list[PlanStep]) -> set[type[StatechartNode]]:
        """
        :param steps: Some steps.
        :return: The kinds of steps among them and the steps they contain.
        """
        return {step.step_type for step in steps} | {
            step_type
            for step in steps
            if step.stated_steps
            for step_type in self._step_types_within(steps=step.steps_inside)
        }

    def _add_enclosing_change(
        self, *, kind: ChangeKind, step: PlanStep, steps_inside: list[PlanStep]
    ) -> None:
        """
        :param kind: Whether the steps are enclosed now or no longer.
        :param step: The step that encloses the others.
        :param steps_inside: The steps it encloses.
        """
        enclosed = ", ".join(
            self.wording.step_name(step=inner_step) for inner_step in steps_inside
        )
        enclosing = self.wording.step_type_name(step_type=step.step_type)
        adverb = "now" if kind is ChangeKind.STEPS_ENCLOSED else "no longer"
        self._changes.append(
            StatedChange(
                kind=kind,
                places=[ChangedPlace(step_type=step.step_type)],
                sentence=f"{enclosed}: {adverb} inside {enclosing}",
            )
        )

    # %% steps in another order

    def _add_move(self, *, alignment: StepAlignment, position_before: int) -> None:
        """
        :param alignment: The steps that belong together.
        :param position_before: The position of the moved step in the first list.
        """
        step = alignment.before[position_before]
        passed_steps = [
            alignment.before[position]
            for position in alignment.steps_passed_by(position_before=position_before)
        ]
        is_later = any(
            position > position_before
            for position in alignment.steps_passed_by(position_before=position_before)
        )
        self._changes.append(
            StatedChange(
                kind=ChangeKind.STEP_MOVED,
                places=[
                    ChangedPlace(step_type=involved.step_type)
                    for involved in (step, *passed_steps)
                ],
                sentence=(
                    f"{self.wording.step_name(step=step)} now "
                    f"{'after' if is_later else 'before'} "
                    + ", ".join(
                        self.wording.step_name(step=passed_step)
                        for passed_step in passed_steps
                    )
                    + f": {self._order_consequence(step=step, passed_steps=passed_steps)}"
                ),
            )
        )

    def _order_consequence(
        self, *, step: PlanStep, passed_steps: list[PlanStep]
    ) -> OrderConsequence:
        """
        :param step: A step of the first plan that moved.
        :param passed_steps: The steps that are on its other side now.
        :return: Whether the new order can matter.
        """
        if not all(involved.is_fully_decided for involved in (step, *passed_steps)):
            return OrderConsequence.POSSIBLE
        self._statechart_before.compiler.compile()
        access = self._world_access_of(step=step)
        if any(
            self._interfere(first=access, second=self._world_access_of(step=passed))
            for passed in passed_steps
        ):
            return OrderConsequence.POSSIBLE
        return OrderConsequence.NONE

    def _world_access_of(self, *, step: PlanStep) -> WorldAccess:
        """
        :param step: A step of the first plan.
        :return: What it and everything it is expanded into does to the world.
        """
        access = WorldAccess()
        for node in (step.node, *step.node.descendants):
            access = access.union_with(other=node.compute_world_access())
        return access

    @staticmethod
    def _interfere(*, first: WorldAccess, second: WorldAccess) -> bool:
        """
        :param first: What a step does to the world.
        :param second: What another step does to the world.
        :return: Whether one changes something the other one reads or changes.
        """
        return any(
            changing.moved_degrees_of_freedom
            & (other.moved_or_held_degrees_of_freedom | other.read_degrees_of_freedom)
            or changing.reparented_frames
            & (other.reparented_frames | other.read_frames)
            for changing, other in ((first, second), (second, first))
        )

    def _position_in_words(self, *, steps: list[PlanStep], position: int) -> str:
        """
        :param steps: The steps of a plan.
        :param position: The position of one of them.
        :return: Which step it follows.
        """
        if position == 0:
            return "at the start"
        return f"after {self.wording.step_name(step=steps[position - 1])}"
