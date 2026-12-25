"""
Compares the engine with plain Python over the entries of the chained test, written as
rules by a program.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from chained_deciding import ConclusionTree, RulesDecider
from chained_lots import ChainedLot, KnowledgeSize
from comparing import Comparison
from failures import Failure, Plan
from form_writers import RulesWriter
from plain_rules import PlainRule, PlainRules
from chain_checker import HeldSaying


@dataclass(kw_only=True)
class ComparedTree(ConclusionTree):
    """
    A tree that reads its rules in plain Python as well.
    """

    comparison: Comparison
    """
    What gets the answers.
    """

    plain: PlainRules = field(init=False)
    """
    The rules in plain Python.
    """

    def __post_init__(self) -> None:
        """
        Read the rules of the tree in plain Python as well.
        """
        self.plain = PlainRules(
            rules=[
                PlainRule.from_text(
                    condition=rule.condition,
                    conclusion=rule.value,
                    exceptions=[
                        PlainRule.from_text(condition=one, conclusion=False)
                        for one in rule.exceptions
                    ],
                )
                for rule in self.rules
            ]
        )

    def ask(self, *, failure: Failure) -> bool | Plan | None:
        """
        Compares as well, see :meth:`ConclusionTree.ask`.
        """
        found = super().ask(failure=failure)
        deciding = self.plain.find_counting(case=failure)
        self.comparison.compare(
            engine=found.name if isinstance(found, Plan) else found,
            plain=None if deciding is None else deciding.conclusion,
            question=f"{self.subject}, {self.rules}",
        )
        return found


@dataclass(kw_only=True)
class ComparedDecider(RulesDecider):
    """
    Decides with trees that read their rules in plain Python as well.
    """

    comparison: Comparison
    """
    What gets the answers.
    """

    def grow(self, *, subject: str, held: list[HeldSaying]) -> Iterator[ConclusionTree]:
        """
        Yields trees that compare, see :meth:`RulesDecider.grow`.
        """
        for tree in super().grow(subject=subject, held=held):
            yield ComparedTree(
                subject=tree.subject, rules=tree.rules, comparison=self.comparison
            )


@dataclass(kw_only=True)
class ChainedRules:
    """
    The entries of one lot of the chained test.
    """

    lot_number: int
    """
    Which lot it is.
    """

    size: KnowledgeSize
    """
    How large the knowledge is.
    """

    def compare_all(self) -> list[Comparison]:
        """
        :return: The answers of every tree, and what is decided about every failure.
        """
        lot = ChainedLot.load(lot_number=self.lot_number)
        truth = lot.make_truth(size=self.size)
        trees = Comparison(about="chained test: answers of single trees")
        decided = Comparison(about="chained test: decisions, against the truth program")
        decider = ComparedDecider(
            text=RulesWriter().write(statements=truth.said.by_number), comparison=trees
        )
        for number, case in enumerate(lot.drawn.cases):
            asked = {"station": case.found.station, "failure": case.found.failure}
            decided.compare(
                engine=decider.decide(**asked),
                plain=truth.decide(**asked).answer,
                question=f"lot {self.lot_number}, {self.size}, failure {number}",
            )
        return [trees, decided]
