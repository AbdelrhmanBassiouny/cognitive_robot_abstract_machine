"""
The methods that decide what to do after a failure, except the language model.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np
from actions import Action, Probe, Repair, Report
from case_tree import CaseTree
from cases import Source, Task
from orders import Budget, Outcome

# %% what every method does


@dataclass(kw_only=True)
class Method(ABC):
    """
    Decides the next action from what the robot perceived so far.
    """

    @abstractmethod
    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        """
        :param tree: The case; a method reads only the reports of the actions already done.
        :param labels: The labels of the actions done after the first failure.
        :return: The next action.
        """

    def work(
        self,
        *,
        tree: CaseTree,
        budget: Budget = Budget(cost_of_wrong_try=0.0),
        most_actions: int = 14,
    ) -> list[str]:
        """
        Works on a case until it is solved, something is damaged, the budget is spent, or the
        method stops.

        :param tree: The case.
        :param budget: The budget.
        :param most_actions: After how many actions to end at the latest.
        :return: The labels of the actions done after the first failure.
        """
        labels: list[str] = []
        tries = 0
        spent = 0.0
        while (
            len(labels) < most_actions
            and tries < budget.most_tries
            and spent < budget.seconds
        ):
            action = self.choose_next(tree=tree, labels=labels)
            if action.is_stop:
                break
            labels.append(action.label)
            tries += action.test is None
            report = tree.look_up(sequence=tree.first + tuple(labels))
            if report.solved or report.damaged:
                break
            spent += report.seconds
            spent += budget.cost_of_wrong_try if action.test is None else 0.0
        return labels

    @staticmethod
    def past_reports(*, tree: CaseTree, labels: list[str]) -> list[Report]:
        """
        :param tree: The case.
        :param labels: The labels of the actions done after the first failure.
        :return: Their reports.
        """
        return [
            tree.look_up(sequence=tree.first + tuple(labels[: end + 1]))
            for end in range(len(labels))
        ]


def judge(*, tree: CaseTree, labels: list[str], budget: Budget) -> Outcome:
    """
    :param tree: A case.
    :param labels: What a method did on it after the first failure.
    :param budget: The budget.
    :return: How the case ended for that method.
    """
    return Outcome.from_reports(
        reports=Method.past_reports(tree=tree, labels=labels), budget=budget
    )


# %% rivals that need no source


@dataclass(kw_only=True)
class RepeatMethod(Method):
    """
    Does the same again and again.
    """

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        return Action(repairs=frozenset())


@dataclass(kw_only=True)
class CarefulMethod(Method):
    """
    Uses all harmless repairs at once first, then with more force as well, then stops.
    """

    task: Task
    """
    The task.
    """

    @property
    def order(self) -> tuple[str, ...]:
        """
        :return: The labels of the tries.
        """
        repairs = frozenset(Repair.available(task=self.task))
        forceful = {Repair.SQUEEZE_HARDER, Repair.PULL_HARDER}
        harmless = Action(repairs=repairs - forceful).label
        return (harmless, harmless, Action(repairs=repairs).label)

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        if len(labels) >= len(self.order):
            return Action()
        return Action.from_label(label=self.order[len(labels)])


@dataclass(kw_only=True)
class FixedOrderMethod(Method):
    """
    Follows one tuned order, whatever it perceives, then stops.
    """

    order: tuple[str, ...]
    """
    The labels of the tries.
    """

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        if len(labels) >= len(self.order):
            return Action()
        return Action.from_label(label=self.order[len(labels)])


@dataclass(kw_only=True)
class SymptomOrderMethod(Method):
    """
    Follows an order tuned for how the first try ended.
    """

    orders: dict[str, tuple[str, ...]]
    """
    The labels of the tries by the name of the symptom.
    """

    fallback: tuple[str, ...]
    """
    The order for a symptom that never occurred while tuning.
    """

    def find_order(self, *, tree: CaseTree) -> tuple[str, ...]:
        """
        :param tree: The case.
        :return: The labels of the tries for how its first try ended.
        """
        symptom = tree.reports[tree.first].symptom
        return self.orders.get(symptom.name, self.fallback)

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        order = self.find_order(tree=tree)
        if len(labels) >= len(order):
            return Action()
        return Action.from_label(label=order[len(labels)])


# %% methods that act on a source


@dataclass(kw_only=True)
class SourceRepairs:
    """
    The tuned order of tries for each source.
    """

    orders: dict[Source, tuple[str, ...]]
    """
    The labels of the tries by source; empty where no repair helps.
    """

    def combine(self, *, sources: frozenset[Source]) -> tuple[str, ...]:
        """
        :param sources: Sources that are present together.
        :return: An order whose tries unite the repairs for all of them; empty if one of them
            has no repair.
        """
        orders = [self.orders[source] for source in sorted(sources)]
        if not orders or not all(orders):
            return ()
        combined = []
        for place in range(max(len(order) for order in orders)):
            repairs = frozenset[Repair]().union(
                *(
                    Action.from_label(label=order[min(place, len(order) - 1)]).repairs
                    for order in orders
                )
            )
            combined.append(Action(repairs=repairs).label)
        return tuple(dict.fromkeys(combined))


@dataclass(kw_only=True)
class GivenSourceMethod(Method):
    """
    Is told every true source for free and uses the repairs for them; when these are used up
    it goes on with the order by symptom. It stops at once where no repair helps.
    """

    repairs: SourceRepairs
    """
    The orders by source.
    """

    fallback: SymptomOrderMethod
    """
    The order by symptom.
    """

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        order = self.repairs.combine(sources=frozenset(tree.case.sources))
        if not order:
            return Action()
        order += tuple(
            label for label in self.fallback.find_order(tree=tree) if label not in order
        )
        if len(labels) >= len(order):
            return Action()
        return Action.from_label(label=order[len(labels)])


@dataclass(kw_only=True, frozen=True)
class TestThresholds:
    """
    From which measured value on a test counts as having found something.
    """

    __test__ = False

    cameras_apart_mm: float
    """
    For the fixed camera being out of place.
    """

    fingers_off_mm: float
    """
    For the hand being out of place.
    """

    wrist_shaking_after_swing_n: float
    """
    For the stand wobbling.
    """

    height_on_place_1_mm: float
    """
    For something lying on the place.
    """

    moved_in_mm: float
    """
    For a push latch, which lets the drawer be pushed in.
    """

    play_mm: float
    """
    For a lock, which leaves the drawer some play, against a drawer that runs hard.
    """

    lost_opening_mm: float = 20.0
    """
    How far the fingers have to close further when an object slides out of them.
    """

    moved_freely_mm: float = 20.0
    """
    From which way on a drawer counts as moving freely.
    """

    pushed_as_far_as_asked_mm: float = 11.5
    """
    From which way in a drawer was open already, so that the push says nothing.
    """

    def read(self, *, report: Report) -> Source | None:
        """
        :param report: The report of a test.
        :return: The source it shows, None if it shows none.
        """
        found = report.measurements
        test = Action.from_label(label=report.action).test
        if test is Probe.COMPARE_CAMERAS:
            is_off = found["cameras_apart_mm"] > self.cameras_apart_mm
            return Source.CAMERA_OFF if is_off else None
        if test is Probe.TOUCH_POST:
            is_off = found["fingers_off_mm"] > self.fingers_off_mm
            return Source.HAND_OFF if is_off else None
        if test is Probe.SHAKE_ARM:
            shakes = (
                found["wrist_shaking_after_swing_n"] > self.wrist_shaking_after_swing_n
            )
            return Source.WOBBLY if shakes else None
        if test is Probe.LOOK_AT_PLACE:
            is_high = found["height_on_place_1_mm"] > self.height_on_place_1_mm
            return Source.PLACE_NOT_FLAT if is_high else None
        if test is Probe.SMALL_LIFT:
            slid = -found.get("opening_change_mm", 0.0) > self.lost_opening_mm
            return Source.SLIPPERY if slid else None
        return self.read_wiggle(found=found)

    def read_wiggle(self, *, found: dict[str, float]) -> Source | None:
        """
        :param found: What wiggling the drawer measured.
        :return: The source it shows, None if it shows none.
        """
        if not found["handle_was_between_fingers"]:
            return None
        if not found["handle_still_between_fingers"]:
            return Source.SLIPPERY
        if self.moved_in_mm < found["moved_in_mm"] < self.pushed_as_far_as_asked_mm:
            return Source.LATCHED
        if found["moved_out_mm"] > self.moved_freely_mm:
            return None
        has_play = found["moved_out_mm"] > self.play_mm
        return Source.LOCKED if has_play else Source.STUCK


@dataclass(kw_only=True, frozen=True)
class TestPlan:
    """
    Which tests to do after a first failure.
    """

    __test__ = False

    tests: tuple[str, ...]
    """
    The labels of the tests, in order.
    """

    all_first: bool
    """
    Whether to do all of them before the first try, instead of trying as soon as one test
    found something.
    """

    repeats_when_nothing_found: bool
    """
    Whether a try as before comes first when no test found anything.
    """

    @classmethod
    def alternatives(cls, *, ranked_tests: tuple[str, ...]) -> list[TestPlan]:
        """
        :param ranked_tests: The tests, the most promising first.
        :return: All plans that do the first few of them, the ones with fewer tests first.
        """
        return [
            cls(
                tests=ranked_tests[:count],
                all_first=all_first,
                repeats_when_nothing_found=repeats,
            )
            for count in range(len(ranked_tests) + 1)
            for all_first in ((False, True) if count > 1 else (False,))
            for repeats in ((False, True) if count else (False,))
        ]


@dataclass(kw_only=True)
class TestingMethod(Method):
    """
    Looks for the source with the tests planned for how the first try ended, and uses the
    repairs for what it found.
    """

    __test__ = False

    repairs: SourceRepairs
    """
    The orders by source.
    """

    fallback: SymptomOrderMethod
    """
    The order by symptom, for when nothing is found or the repairs did not help.
    """

    thresholds: TestThresholds
    """
    How to read the tests.
    """

    plans: dict[str, TestPlan]
    """
    The plans by the name of the symptom of the first try; no tests for any other symptom.
    """

    names_found: dict[str, frozenset[Source]] = field(default_factory=dict)
    """
    By the name of a case, the sources it named last.
    """

    def choose_next(self, *, tree: CaseTree, labels: list[str]) -> Action:
        reports = self.past_reports(tree=tree, labels=labels)
        symptom = tree.reports[tree.first].symptom.name
        plan = self.plans.get(
            symptom,
            TestPlan(tests=(), all_first=False, repeats_when_nothing_found=False),
        )
        open_tests = [label for label in plan.tests if label not in labels]
        found = frozenset(
            source
            for report in reports
            if report.symptom is None
            and (source := self.thresholds.read(report=report)) is not None
        )
        if not found and not open_tests and plan.repeats_when_nothing_found:
            found = frozenset({Source.BUMPED})
        self.names_found[tree.case.identifier] = found
        if found and not (open_tests and plan.all_first):
            order = self.repairs.combine(sources=found)
            if not order:
                return Action()
            untried = [label for label in order if label not in labels]
            if untried:
                return Action.from_label(label=untried[0])
        if open_tests:
            return Action.from_label(label=open_tests[0])
        untried = [
            label
            for label in self.fallback.find_order(tree=tree)
            if label not in labels
        ]
        return Action.from_label(label=untried[0]) if untried else Action()


# %% fitting how to read the tests


def fit_threshold(*, absent: list[float], present: list[float]) -> float:
    """
    :param absent: What a test measured where the source was not there.
    :param present: What it measured where the source was there.
    :return: The value that separates them best, counting both kinds equally.
    """
    values = np.sort(np.array(absent + present))
    middles = (values[1:] + values[:-1]) / 2
    scores = [
        np.mean(np.array(absent) <= middle) + np.mean(np.array(present) > middle)
        for middle in middles
    ]
    best = np.flatnonzero(np.isclose(scores, np.max(scores)))
    return float(middles[best[len(best) // 2]])
