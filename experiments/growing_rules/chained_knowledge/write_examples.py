"""
Writes a page with one readable example of each fault at each depth, from a practice lot
that is never counted.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from answers import FaultKind
from chained_entries import ChainedEntry, StrictWords
from chained_lots import ChainedLot
from failures import Plan
from statements import (
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statements,
    StrengthStatement,
)
from truth import Fault


@dataclass(kw_only=True)
class ExamplePage:
    """
    The page for one lot.
    """

    lot: ChainedLot
    """
    The lot.
    """

    @cached_property
    def by_number(self) -> dict[int, ChainedEntry]:
        """
        Every entry by its number.
        """
        return {entry.number: entry for entry in self.lot.entries}

    @cached_property
    def said(self) -> Statements:
        """
        What the entries say.
        """
        return Statements(by_number=self.lot.drawn.statements)

    def choose(self) -> dict[tuple[FaultKind, int, bool], Fault]:
        """
        :return: One fault of each kind and depth; a contradiction once about what
            objects bear and once about plans.
        """
        chosen: dict[tuple[FaultKind, int, bool], Fault] = {}
        for fault in self.lot.drawn.faults:
            is_about_facts = fault.kind is FaultKind.CONTRADICTION and all(
                isinstance(self.by_number[one].said, StrengthStatement)
                for one in fault.ends
            )
            chosen.setdefault((fault.kind, fault.depth, is_about_facts), fault)
        order = list(FaultKind)
        return dict(
            sorted(
                chosen.items(),
                key=lambda item: (order.index(item[0][0]), not item[0][2], item[0][1]),
            )
        )

    def write(self) -> str:
        """
        :return: The whole page.
        """
        introduction = (Path(__file__).parent / "examples_introduction.md").read_text()
        parts = [introduction.format(lot_number=self.lot.lot_number).strip()]
        title = None
        for (kind, depth, is_about_facts), fault in self.choose().items():
            subject = {True: ": two facts", False: ": two plans"}[is_about_facts]
            now = kind.value.replace("_", " ").capitalize()
            now += subject if kind is FaultKind.CONTRADICTION else ""
            if now != title:
                parts.append(f"## {now}")
                title = now
            parts.append(self.write_example(fault=fault, depth=depth))
        return "\n\n".join(parts) + "\n"

    def write_example(self, *, fault: Fault, depth: int) -> str:
        """
        :param fault: A fault.
        :param depth: How many entries it needs.
        :return: Its entries, and why something is wrong with them.
        """
        quoted = "\n".join(
            f"> {self.by_number[one].text}  " for one in sorted(fault.entries)
        )
        ends = " and ".join(f"entry_{one}" for one in sorted(fault.ends))
        clash = (
            f"The clash is between {ends}"
            if len(fault.ends) > 1
            else f"The entry is {ends}"
        )
        between = max(fault.entries) - min(fault.entries) - 1
        if depth > 1:
            clash += f"; {between} other entries come between the first and the last"
        return f"**Depth {depth}**\n\n{quoted}\n\n*Why:* {self.explain(fault=fault)} {clash}."

    # %% why it is a fault

    def explain(self, *, fault: Fault) -> str:
        """
        :param fault: A fault.
        :return: Why its entries do not fit together.
        """
        steps = [self.explain_links(fault=fault), *self.explain_names(fault=fault)]
        clash = {
            FaultKind.CONTRADICTION: self.explain_contradiction,
            FaultKind.COVERED: self.explain_cover,
            FaultKind.NEVER_APPLIES: self.explain_never,
            FaultKind.FORBIDDEN: self.explain_forbidden,
        }[fault.kind]
        return " ".join([*(step for step in steps if step), clash(fault=fault)])

    def explain_links(self, *, fault: Fault) -> str:
        """
        :param fault: A fault.
        :return: Which station takes over what holds at which other one.
        """
        links = {
            said.station: said.model
            for one in fault.entries
            for said in [self.by_number[one].said]
            if isinstance(said, LinkStatement)
        }
        if not links:
            return ""
        [first] = set(links) - set(links.values())
        path = [first]
        while path[-1] in links:
            path.append(links[path[-1]])
        steps = ", which is built like ".join(f"station {one}" for one in path[1:])
        return (
            f"Station {first} is built like {steps}, so what holds at station {path[-1]} "
            f"holds at station {first} too, and no entry calls this an exception."
        )

    def explain_names(self, *, fault: Fault) -> list[str]:
        """
        :param fault: A fault.
        :return: What each name in it means.
        """
        used = {
            word
            for one in fault.entries
            for said in [self.by_number[one].said]
            if isinstance(said, RuleStatement)
            for word in said.conditions.words
        }
        return [
            f"By entry_{one}, *{said.conclusion.value}* means "
            f"{StrictWords.name_conditions(conditions=said.conditions)}."
            for one in sorted(fault.entries)
            for said in [self.by_number[one].said]
            if isinstance(said, RuleStatement) and said.conclusion in used
        ]

    def explain_contradiction(self, *, fault: Fault) -> str:
        """
        As :meth:`explain` for a contradiction.
        """
        plans = [
            said.conclusion.name
            for one in sorted(fault.ends)
            for said in [self.by_number[one].said]
            if isinstance(said, RuleStatement) and isinstance(said.conclusion, Plan)
        ]
        if plans:
            return (
                "Both rules can apply to the same failure, and one says "
                f"{plans[0]}, the other {plans[1]}."
            )
        return "One entry says that these objects bear it, the other that they break."

    def explain_cover(self, *, fault: Fault) -> str:
        """
        As :meth:`explain` for an exception that leaves nothing.
        """
        [exception] = [
            said
            for one in fault.ends
            for said in [self.by_number[one].said]
            if isinstance(said, ExceptionStatement)
        ]
        taken = StrictWords.name_conditions(conditions=exception.conditions)
        return (
            f"The exception takes *{exception.word.value}* back when this holds: {taken}. It "
            "always holds when the rule applies, so the rule can never be used."
        )

    def explain_never(self, *, fault: Fault) -> str:
        """
        As :meth:`explain` for limits that exclude each other.
        """
        limits = [
            limit
            for one in sorted(fault.entries)
            for said in [self.by_number[one].said]
            if isinstance(said, RuleStatement)
            for limit in said.conditions.limits
        ]
        first, second = next(
            (one, other)
            for one in limits
            for other in limits
            if one is not other and not one.leaves_room_beside(other=other)
        )
        return (
            f"The rule needs {first.text} and {second.text} at once, which cannot be."
        )

    def explain_forbidden(self, *, fault: Fault) -> str:
        """
        As :meth:`explain` for a plan that breaks the object.
        """
        [weak] = [
            strength
            for one in fault.entries
            for strength in self.by_number[one].said.strengths
            if not strength.bears and one in fault.ends
        ]
        return (
            "The rule leads to exactly this plan without asking what the object bears: "
            f"{StrictWords.name_strength(strength=weak)}."
        )


if __name__ == "__main__":
    page = ExamplePage(lot=ChainedLot.load(lot_number=101))
    (Path(__file__).parent / "examples.md").write_text(page.write())
