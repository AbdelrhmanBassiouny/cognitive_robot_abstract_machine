"""
Tunes every method on the tuning cases and saves what it found.

    python tune.py cup
    python tune.py drawer

The simulated tuning cases are saved first and read again when they exist, so that a second run
only fits.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from actions import Action, Probe
from case_set import CaseSet, Composition
from case_tree import CaseTree
from cases import Source, Task
from methods import (
    CarefulMethod,
    FixedOrderMethod,
    GivenSourceMethod,
    Method,
    RepeatMethod,
    SourceRepairs,
    SymptomOrderMethod,
    TestingMethod,
    TestThresholds,
    fit_threshold,
    judge,
)
from orders import Aim, Budget, OrderTuner

# %% where things are saved


def results_folder() -> Path:
    """
    :return: The folder of all results.
    """
    return Path(__file__).parent / "results"


# %% the settings the study reports on


def reported_aims() -> list[Aim]:
    """
    :return: Every cost of a wrong try, in seconds of a budget of 600, once counting solved
        tasks only and once with a broken object weighing as much as a solved task.
    """
    return [
        Aim(budget=Budget(cost_of_wrong_try=cost), price_of_damage=price)
        for price in (0.0, 1.0)
        for cost in (0.0, 30.0, 60.0, 120.0, 180.0, 240.0, 300.0, 450.0, 600.0)
    ]


def aim_name(*, aim: Aim) -> str:
    """
    :param aim: An aim.
    :return: Its name in the saved files.
    """
    return f"cost{aim.budget.cost_of_wrong_try:.0f}_price{aim.price_of_damage:.0f}"


# %% what tuning gives


@dataclass(kw_only=True)
class TunedOrders:
    """
    The orders for one aim.
    """

    fixed: tuple[str, ...]
    """
    The one order for all cases.
    """

    by_symptom: dict[str, tuple[str, ...]]
    """
    The order for each way the first try can end.
    """

    by_source: dict[str, tuple[str, ...]]
    """
    The order for each source, the untold ones included.
    """

    tests_all_first: bool
    """
    Whether testing does all tests before the first try.
    """


@dataclass(kw_only=True)
class TunedTask:
    """
    Everything tuned for one task.
    """

    task: Task
    """
    The task.
    """

    orders: dict[str, TunedOrders]
    """
    The orders by the name of the aim.
    """

    thresholds: TestThresholds
    """
    How to read the tests.
    """

    test_orders: dict[str, tuple[str, ...]]
    """
    The order of the tests for each way the first try can end.
    """

    def make_methods(self, *, aim: Aim) -> dict[str, Method]:
        """
        :param aim: What the methods are to be tuned for.
        :return: All methods but the language model, by name.
        """
        tuned = self.orders[aim_name(aim=aim)]
        repairs = SourceRepairs(
            orders={Source(name): order for name, order in tuned.by_source.items()}
        )
        by_symptom = SymptomOrderMethod(orders=tuned.by_symptom, fallback=tuned.fixed)
        return {
            "repeat": RepeatMethod(),
            "careful first": CarefulMethod(task=self.task),
            "fixed order": FixedOrderMethod(order=tuned.fixed),
            "order by symptom": by_symptom,
            "tests, then repair": self.make_testing(
                tuned=tuned, tests_all_first=tuned.tests_all_first
            ),
            "source given": GivenSourceMethod(repairs=repairs, fallback=by_symptom),
        }

    def make_testing(
        self, *, tuned: TunedOrders, tests_all_first: bool
    ) -> TestingMethod:
        """
        :param tuned: The orders to use.
        :param tests_all_first: Whether to do all tests before the first try.
        :return: The method that looks for the source with tests.
        """
        told = Source.told(task=self.task)
        return TestingMethod(
            task=self.task,
            repairs=SourceRepairs(
                orders={source: tuned.by_source[source] for source in told}
            ),
            fallback=SymptomOrderMethod(orders=tuned.by_symptom, fallback=tuned.fixed),
            thresholds=self.thresholds,
            test_orders=self.test_orders,
            tests_all_first=tests_all_first,
        )

    # %% saving

    @staticmethod
    def path(*, task: Task) -> Path:
        """
        :param task: The task.
        :return: Where its tuning is saved.
        """
        return results_folder() / f"tuned_{task}.json"

    def save(self) -> None:
        """
        Writes the tuning.
        """
        self.path(task=self.task).write_text(json.dumps(asdict(self), indent=1))

    @classmethod
    def load(cls, *, task: Task) -> TunedTask:
        """
        :param task: The task.
        :return: Its saved tuning.
        """
        data = json.loads(cls.path(task=task).read_text())

        def tuples(orders: dict[str, list[str]]) -> dict[str, tuple[str, ...]]:
            return {name: tuple(order) for name, order in orders.items()}

        return cls(
            task=task,
            orders={
                name: TunedOrders(
                    fixed=tuple(item["fixed"]),
                    by_symptom=tuples(item["by_symptom"]),
                    by_source=tuples(item["by_source"]),
                    tests_all_first=item["tests_all_first"],
                )
                for name, item in data["orders"].items()
            },
            thresholds=TestThresholds(**data["thresholds"]),
            test_orders=tuples(data["test_orders"]),
        )


# %% tuning


@dataclass(kw_only=True)
class Tuning:
    """
    The tuning of one task.
    """

    task: Task
    """
    The task.
    """

    smallest_group: int = 6
    """
    Below how many cases a symptom gets the fixed order instead of one of its own.
    """

    pushed_as_far_as_asked_mm: float = 11.5
    """
    From which way in a drawer was open already, so that the push says nothing.
    """

    @property
    def cases_path(self) -> Path:
        """
        :return: Where the tuning cases every method may learn from are saved.
        """
        return results_folder() / f"tuning_{self.task}.json.gz"

    @property
    def untold_path(self) -> Path:
        """
        :return: Where the tuning cases with untold sources are saved.
        """
        return results_folder() / f"tuning_untold_{self.task}.json.gz"

    def draw(self) -> tuple[CaseSet, CaseSet]:
        """
        :return: The tuning cases every method may learn from, and the ones with untold
            sources, from which only the given source learns its repair.
        """
        if self.cases_path.exists() and self.untold_path.exists():
            return (
                CaseSet.load(path=self.cases_path),
                CaseSet.load(path=self.untold_path),
            )
        told = Composition(per_told_source=12, per_pair=2, per_untold_source=0)
        untold = Composition(per_told_source=0, per_pair=0, per_untold_source=8)
        return (
            CaseSet.draw(
                task=self.task, seed=1001, prefix="t", composition=told, processes=4
            ),
            CaseSet.draw(
                task=self.task, seed=1002, prefix="n", composition=untold, processes=4
            ),
        )

    def tune(self) -> None:
        """
        Draws, simulates, chooses and saves.
        """
        cases, untold = self.draw()
        print(self.task, cases.left_out, untold.left_out, flush=True)
        tuner = OrderTuner(cases=cases, task=self.task)
        untold_tuner = OrderTuner(cases=untold, task=self.task)
        tuner.simulate_first_tries()
        untold_tuner.simulate_first_tries()
        print("first tries done", flush=True)
        symptoms = Counter(
            tree.reports[tree.first].symptom.name for tree in cases.trees
        )
        tuner.search(group="all", trees=cases.trees)
        for symptom, count in symptoms.items():
            if count >= self.smallest_group:
                tuner.search(group=symptom, trees=self.with_symptom(cases, symptom))
        for source in Source.told(task=self.task):
            tuner.search(group=source, trees=self.with_source(cases, source))
        for source in Source.untold(task=self.task):
            untold_tuner.search(group=source, trees=self.with_source(untold, source))
        print("orders done", flush=True)
        self.simulate_tests(cases=cases)
        cases.save(path=self.cases_path)
        untold.save(path=self.untold_path)
        tuned = TunedTask(
            task=self.task,
            orders={},
            thresholds=self.fit_thresholds(cases=cases),
            test_orders=self.order_tests(cases=cases),
        )
        for aim in reported_aims():
            tuned.orders[aim_name(aim=aim)] = self.choose(
                aim=aim, tuner=tuner, untold_tuner=untold_tuner, tuned=tuned
            )
        tuned.save()
        cases.save(path=self.cases_path)
        print("tuned", flush=True)

    @staticmethod
    def with_symptom(cases: CaseSet, symptom: str) -> list[CaseTree]:
        """
        :param cases: Cases.
        :param symptom: The name of a symptom.
        :return: Those whose first try ended with it.
        """
        return [
            tree
            for tree in cases.trees
            if tree.reports[tree.first].symptom.name == symptom
        ]

    @staticmethod
    def with_source(cases: CaseSet, source: Source) -> list[CaseTree]:
        """
        :param cases: Cases.
        :param source: A source.
        :return: Those with this source alone.
        """
        return [tree for tree in cases.trees if tree.case.sources == (source,)]

    def simulate_tests(self, *, cases: CaseSet) -> None:
        """
        Simulates every test right after the first failure of every case.

        :param cases: The tuning cases.
        """
        labels = [Action(test=test).label for test in Probe.available(task=self.task)]
        cases.simulate(
            sequences={
                tree.case.identifier: [tree.first + (label,) for label in labels]
                for tree in cases.trees
            },
            processes=4,
        )

    def fit_thresholds(self, *, cases: CaseSet) -> TestThresholds:
        """
        :param cases: The tuning cases with their tests.
        :return: The thresholds that separate them best.
        """
        nothing = float("inf")
        fitted = {
            "cameras_apart_mm": nothing,
            "fingers_off_mm": nothing,
            "wrist_shaking_after_swing_n": nothing,
            "height_on_place_1_mm": nothing,
            "moved_in_mm": nothing,
            "play_mm": nothing,
        }
        plain = {
            "cameras_apart_mm": (Probe.COMPARE_CAMERAS, Source.CAMERA_OFF),
            "fingers_off_mm": (Probe.TOUCH_POST, Source.HAND_OFF),
            "wrist_shaking_after_swing_n": (Probe.SHAKE_ARM, Source.WOBBLY),
            "height_on_place_1_mm": (Probe.LOOK_AT_PLACE, Source.PLACE_NOT_FLAT),
            "moved_in_mm": (Probe.WIGGLE, Source.LATCHED),
        }
        for name, (test, source) in plain.items():
            if test not in Probe.available(task=self.task):
                continue
            measured = self.measurements(cases=cases.trees, test=test, name=name)
            if test is Probe.WIGGLE:
                measured = [
                    (tree, value)
                    for tree, value in measured
                    if value < self.pushed_as_far_as_asked_mm
                ]
            fitted[name] = fit_threshold(
                absent=[
                    value for tree, value in measured if source not in tree.case.sources
                ],
                present=[
                    value for tree, value in measured if source in tree.case.sources
                ],
            )
        if self.task is Task.DRAWER:
            fitted["play_mm"] = fit_threshold(
                absent=[
                    value
                    for _, value in self.measurements(
                        cases=self.with_source(cases, Source.STUCK),
                        test=Probe.WIGGLE,
                        name="moved_out_mm",
                    )
                ],
                present=[
                    value
                    for _, value in self.measurements(
                        cases=self.with_source(cases, Source.LOCKED),
                        test=Probe.WIGGLE,
                        name="moved_out_mm",
                    )
                ],
            )
        return TestThresholds(
            pushed_as_far_as_asked_mm=self.pushed_as_far_as_asked_mm, **fitted
        )

    @staticmethod
    def measurements(
        *, cases: list[CaseTree], test: Probe, name: str
    ) -> list[tuple[CaseTree, float]]:
        """
        :param cases: Cases with their tests.
        :param test: A test.
        :param name: The name of something it measures.
        :return: What it measured, for the cases where it did.
        """
        label = Action(test=test).label
        return [
            (tree, tree.reports[tree.first + (label,)].measurements[name])
            for tree in cases
            if name in tree.reports[tree.first + (label,)].measurements
        ]

    def order_tests(self, *, cases: CaseSet) -> dict[str, tuple[str, ...]]:
        """
        :param cases: The tuning cases with their tests.
        :return: For each symptom, the tests by how often what they look for is there, per
            second of their time.
        """
        looks_for = {
            Probe.COMPARE_CAMERAS: {Source.CAMERA_OFF},
            Probe.TOUCH_POST: {Source.HAND_OFF},
            Probe.SMALL_LIFT: {Source.SLIPPERY},
            Probe.SHAKE_ARM: {Source.WOBBLY},
            Probe.LOOK_AT_PLACE: {Source.PLACE_NOT_FLAT},
            Probe.WIGGLE: {
                Source.LATCHED,
                Source.LOCKED,
                Source.STUCK,
                Source.SLIPPERY,
            },
        }
        orders = {}
        for symptom in {tree.reports[tree.first].symptom.name for tree in cases.trees}:
            group = self.with_symptom(cases, symptom)

            def promise(test: Probe) -> float:
                label = Action(test=test).label
                hits = sum(
                    bool(looks_for[test] & set(tree.case.sources)) for tree in group
                )
                seconds = sum(
                    tree.reports[tree.first + (label,)].seconds for tree in group
                )
                return hits / seconds

            ranked = sorted(Probe.available(task=self.task), key=promise, reverse=True)
            orders[symptom] = tuple(Action(test=test).label for test in ranked)
        return orders

    def choose(
        self,
        *,
        aim: Aim,
        tuner: OrderTuner,
        untold_tuner: OrderTuner,
        tuned: TunedTask,
    ) -> TunedOrders:
        """
        :param aim: What to choose for.
        :param tuner: The simulated orders on the tuning cases.
        :param untold_tuner: The simulated orders on the cases with untold sources.
        :param tuned: What was tuned besides the orders.
        :return: The best of them.
        """
        cases = tuner.cases

        def best(
            *, search: OrderTuner, group: str, trees: list[CaseTree]
        ) -> tuple[str, ...]:
            return search.rank(orders=search.tried[group], trees=trees, aim=aim)[0]

        chosen = TunedOrders(
            fixed=best(search=tuner, group="all", trees=cases.trees),
            by_symptom={
                symptom: best(
                    search=tuner, group=symptom, trees=self.with_symptom(cases, symptom)
                )
                for symptom in tuned.test_orders
                if symptom in tuner.tried
            },
            by_source={
                source: best(
                    search=search,
                    group=source,
                    trees=self.with_source(search.cases, source),
                )
                for search in (tuner, untold_tuner)
                for source in search.tried
                if source in tuple(Source)
            },
            tests_all_first=False,
        )
        values = {}
        for all_first in (False, True):
            method = tuned.make_testing(tuned=chosen, tests_all_first=all_first)
            outcomes = [
                judge(tree=tree, labels=method.work(tree=tree), budget=aim.budget)
                for tree in cases.trees
            ]
            values[all_first] = aim.value(outcomes=outcomes)
        chosen.tests_all_first = values[True] > values[False]
        return chosen


if __name__ == "__main__":
    Tuning(task=Task(sys.argv[1])).tune()
