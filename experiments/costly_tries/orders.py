"""
Orders of tries that are tuned on the tuning cases, for all cases or for a group of them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from actions import Action, Report
from case_set import CaseSet
from case_tree import CaseTree
from cases import Task

# %% what counts


@dataclass(kw_only=True, frozen=True)
class Budget:
    """
    The time for one case after its first failure, and what a wrong try costs of it.
    """

    cost_of_wrong_try: float
    """
    The seconds a wrong try costs on top of the time it takes itself.
    """

    seconds: float = 600.0
    """
    The time there is.
    """

    most_tries: int = 6
    """
    How many tries there are at most, however cheap they are.
    """


@dataclass(kw_only=True, frozen=True)
class Outcome:
    """
    How one case ended for one method.
    """

    solved: bool
    """
    Whether the task was done within the budget.
    """

    damaged: bool
    """
    Whether something was broken or spilled by an action begun within the budget.
    """

    seconds: float
    """
    The robot time used, without the cost of wrong tries.
    """

    tries: int
    """
    The tries begun within the budget.
    """

    tests: int
    """
    The tests begun within the budget.
    """

    @classmethod
    def from_reports(cls, *, reports: list[Report], budget: Budget) -> Outcome:
        """
        :param reports: The reports of a method's actions after the first failure.
        :param budget: The budget.
        :return: Where it stood when it was done or the budget was spent.
        """
        spent = seconds = 0.0
        tries = tests = 0
        for report in reports:
            is_try = report.symptom is not None
            if spent >= budget.seconds or (is_try and tries == budget.most_tries):
                break
            tries += is_try
            tests += not is_try
            spent += report.seconds
            seconds += report.seconds
            if report.damaged or report.solved:
                return cls(
                    solved=report.solved and spent <= budget.seconds,
                    damaged=report.damaged,
                    seconds=seconds,
                    tries=tries,
                    tests=tests,
                )
            if is_try:
                spent += budget.cost_of_wrong_try
        return cls(
            solved=False, damaged=False, seconds=seconds, tries=tries, tests=tests
        )


# %% a tuned order


@dataclass(kw_only=True, frozen=True)
class Aim:
    """
    What an order is tuned for.
    """

    budget: Budget
    """
    The budget it has to work within.
    """

    price_of_damage: float = 0.0
    """
    How many solved tasks one broken object is worth.
    """

    def value(self, *, outcomes: list[Outcome]) -> tuple[float, float, float]:
        """
        :param outcomes: How the cases ended.
        :return: What to maximise: solved minus priced damage, then less damage, then less
            time.
        """
        solved = sum(outcome.solved for outcome in outcomes)
        damaged = sum(outcome.damaged for outcome in outcomes)
        return (
            solved - self.price_of_damage * damaged,
            -damaged,
            -round(sum(outcome.seconds for outcome in outcomes), 3),
        )


@dataclass(kw_only=True)
class OrderTuner:
    """
    Searches the best order of tries for a group of cases, keeping only the most promising
    beginnings at each length.
    """

    cases: CaseSet
    """
    The tuning cases of one task.
    """

    task: Task
    """
    The task.
    """

    processes: int = 4
    """
    How many processes to simulate with.
    """

    kept: int = 3
    """
    How many beginnings of each length are kept, for each of the two aims.
    """

    longest: int = 4
    """
    The largest number of tries in an order.
    """

    later_choices: int = 9
    """
    How many of the best first tries are considered for the later places of an order, besides
    the plain repetition and each single repair.
    """

    tried: dict[str, list[tuple[str, ...]]] = field(default_factory=dict)
    """
    By the name of a group, all orders that were simulated on it.
    """

    def simulate_first_tries(self) -> None:
        """
        Simulates every possible try right after the first failure of every case.
        """
        labels = [action.label for action in Action.all_tries(task=self.task)]
        self.cases.simulate(
            sequences={
                tree.case.identifier: [tree.first + (label,) for label in labels]
                for tree in self.cases.trees
            },
            processes=self.processes,
        )

    def search(self, *, group: str, trees: list[CaseTree]) -> None:
        """
        Simulates promising orders on a group and notes them in :attr:`tried`.

        :param group: The name of the group.
        :param trees: Its cases.
        """
        free = Budget(cost_of_wrong_try=0.0)
        aims = [Aim(budget=free), Aim(budget=free, price_of_damage=1.0)]
        labels = [action.label for action in Action.all_tries(task=self.task)]
        orders = [(label,) for label in labels]
        tried = [()] + orders
        ranked = self.rank(orders=orders, trees=trees, aim=aims[0])
        simple = [label for label in labels if label.count("+") == 0]
        later = list(
            dict.fromkeys([order[0] for order in ranked[: self.later_choices]] + simple)
        )
        for _ in range(self.longest - 1):
            beginnings = []
            for aim in aims:
                beginnings += self.rank(orders=orders, trees=trees, aim=aim)[
                    : self.kept
                ]
            orders = [
                order + (label,)
                for order in dict.fromkeys(beginnings)
                for label in later
            ]
            self.simulate(orders=orders, trees=trees)
            tried += orders
        self.tried[group] = tried

    def simulate(self, *, orders: list[tuple[str, ...]], trees: list[CaseTree]) -> None:
        """
        Makes sure orders are simulated on cases, as far as the cases go on that long.

        :param orders: The orders.
        :param trees: The cases.
        """
        sequences = {}
        for tree in trees:
            wanted = []
            for order in orders:
                before = tree.reports[tree.first]
                for length in range(1, len(order) + 1):
                    if before.solved or before.damaged:
                        break
                    sequence = tree.first + order[:length]
                    if sequence not in tree.reports:
                        wanted.append(sequence)
                        break
                    before = tree.reports[sequence]
            sequences[tree.case.identifier] = dict.fromkeys(wanted)
        self.cases.simulate(sequences=sequences, processes=self.processes)

    def rank(
        self, *, orders: list[tuple[str, ...]], trees: list[CaseTree], aim: Aim
    ) -> list[tuple[str, ...]]:
        """
        :param orders: Simulated orders.
        :param trees: The cases to judge them on.
        :param aim: What to judge them by.
        :return: The orders, the best first.
        """
        return sorted(
            orders,
            key=lambda order: aim.value(
                outcomes=[
                    Outcome.from_reports(
                        reports=follow_order(tree=tree, order=order), budget=aim.budget
                    )
                    for tree in trees
                ]
            ),
            reverse=True,
        )


def follow_order(*, tree: CaseTree, order: tuple[str, ...]) -> list[Report]:
    """
    :param tree: A case.
    :param order: The labels of the tries, in order.
    :return: Their reports up to the one that ended the case.
    """
    reports = []
    sequence = tree.first
    for label in order:
        sequence += (label,)
        reports.append(tree.look_up(sequence=sequence))
        if reports[-1].solved or reports[-1].damaged:
            break
    return reports
