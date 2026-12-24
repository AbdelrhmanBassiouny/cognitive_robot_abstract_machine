"""
Changes a hidden check by fixed rules, so that the person means something the order does
not say.
"""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass
from enum import StrEnum

from situation import Situation

# %% what is changed


class ChangeKind(StrEnum):
    """
    The ways a check is changed.
    """

    NONE = "as published"
    NUMBER = "another number"
    DROPPED = "one part does not matter"
    ADDED = "one thing more is wanted"


class AddedDemand(StrEnum):
    """
    Demands that can be added, in the words of the person.
    """

    NONE = ""
    NO_MISHAP = "nothing may lie on the floor and no dish may be upside down"
    REST_STAYS = "everything the order does not name stays within 10 cm of where it was"
    ALL_SHUT = "every door and drawer is shut at the end"

    def is_met(self, *, situation: Situation, moved: frozenset[str]) -> bool:
        """
        :param situation: The kitchen at the end.
        :param moved: The names of the things the order asks to move.
        :return: Whether the demand is met there.
        """
        match self:
            case AddedDemand.NO_MISHAP:
                return not situation.mishaps()
            case AddedDemand.REST_STAYS:
                rest = [thing for thing in situation.things if thing.name not in moved]
                return all(thing.moved < 0.1 for thing in rest)
            case AddedDemand.ALL_SHUT:
                openings = [place.openings.values() for place in situation.places]
                return all(opening < 0.02 for values in openings for opening in values)
        return True


@dataclass(kw_only=True, frozen=True)
class HiddenChange:
    """
    A changed check.
    """

    kind: ChangeKind
    """
    What was done to it.
    """

    words: str
    """
    The change in words.
    """

    source: str
    """
    The changed source code, the old one where a demand was only added.
    """

    added: AddedDemand = AddedDemand.NONE
    """
    The demand that comes on top.
    """

    def describe(self) -> str:
        """
        :return: The whole changed check as text.
        """
        if self.added is AddedDemand.NONE:
            return self.source
        return f"{self.source}\n# and besides: {self.added}\n"


# %% every change of a check


def unchanged(source: str) -> HiddenChange:
    """
    :param source: The source code of a check.
    :return: The check as it is.
    """
    return HiddenChange(
        kind=ChangeKind.NONE,
        words="nothing",
        source=ast.unparse(ast.parse(textwrap.dedent(source))),
    )


def every_change(source: str) -> list[HiddenChange]:
    """
    :param source: The source code of a check.
    :return: Every change the rules allow, in a fixed order.
    """
    tree = ast.parse(textwrap.dedent(source))
    added = [
        HiddenChange(
            kind=ChangeKind.ADDED,
            words=str(demand),
            source=ast.unparse(tree),
            added=demand,
        )
        for demand in AddedDemand
        if demand is not AddedDemand.NONE
    ]
    return [*other_numbers(tree), *dropped_parts(tree), *added]


def other_numbers(tree: ast.Module) -> Iterator[HiddenChange]:
    """
    :param tree: A check.
    :return: The check with one number halved or doubled; positions in a list and negative
        numbers, which are positions too, are left alone.
    """
    indices = {
        id(part)
        for node in ast.walk(tree)
        if isinstance(node, ast.Subscript)
        or (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub))
        for part in ast.walk(node.slice if isinstance(node, ast.Subscript) else node)
    }
    for index, node in enumerate(ast.walk(tree)):
        is_number = isinstance(node, ast.Constant) and type(node.value) in (int, float)
        if not is_number or node.value <= 0 or id(node) in indices:
            continue
        for factor in (0.5, 2.0):
            changed = deepcopy(tree)
            number = list(ast.walk(changed))[index]
            number.value = node.value * factor
            yield HiddenChange(
                kind=ChangeKind.NUMBER,
                words=f"line {node.lineno}: {number.value:g} instead of {node.value:g}",
                source=ast.unparse(changed),
            )


def dropped_parts(tree: ast.Module) -> Iterator[HiddenChange]:
    """
    :param tree: A check.
    :return: The check with one of the things that all have to be true left out.
    """
    for index, node in enumerate(ast.walk(tree)):
        if not (isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And)):
            continue
        for part, operand in enumerate(node.values):
            if "gripper" in ast.unparse(operand):
                continue
            changed = deepcopy(tree)
            list(ast.walk(changed))[index].values[part] = ast.Constant(value=True)
            yield HiddenChange(
                kind=ChangeKind.DROPPED,
                words=f"does not matter: {ast.unparse(operand)}",
                source=ast.unparse(changed),
            )
