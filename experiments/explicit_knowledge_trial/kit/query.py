"""
Compares the knowledge statements with the source code, without an agent and without
running a plan.

Usage: ``python query.py <source tree>``. Prints every mismatch it finds.
"""

from __future__ import annotations

import ast
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


# %% the statements


@dataclass(kw_only=True)
class Statement:
    """
    The parts of a knowledge statement that a query can use.
    """

    identifier: str
    """
    The number of the statement.
    """

    subject: str
    """
    The class, or the member of a class, it is about.
    """

    relation: str
    """
    What it says about the subject.
    """
    target: str
    """
    The value or thing the subject is related to.
    """
    file: str
    """
    The source file of the subject.
    """

    @classmethod
    def from_json(cls, *, line: str) -> Statement:
        """
        :return: The statement on one line of ``statements.jsonl``.
        """
        data = json.loads(line)
        return cls(
            identifier=data["id"],
            subject=data["subject"],
            relation=data["relation"],
            target=data["object"],
            file=data["file"],
        )


# %% the queries


@dataclass(kw_only=True)
class StatementCodeComparison:
    """
    Looks for places where the source code disagrees with the statements.
    """

    statements: list[Statement]
    """
    Everything that is known.
    """

    source_tree: Path
    """
    The directory of the packages.
    """

    def classes_in(self, *, file: str) -> dict[str, ast.ClassDef]:
        """
        :return: The classes of a source file by their name.
        """
        tree = ast.parse((self.source_tree / file).read_text())
        return {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}

    def axes_that_differ(self) -> Iterator[str]:
        """
        :return: Each axis that a class returns while a statement names another.
        """
        for statement in self.statements:
            class_name, _, member = statement.subject.partition(".")
            if statement.relation != "points_along" or "-axis" not in statement.target:
                continue
            owner = self.classes_in(file=statement.file).get(class_name)
            for node in owner.body if owner else []:
                if isinstance(node, ast.FunctionDef) and node.name == member:
                    returned = ast.unparse(node.body[-1])
                    if "Vector3Dimensional" not in returned:
                        continue
                    sign = "NEGATIVE_" if "negative" in statement.target else ""
                    [letter] = [
                        axis for axis in "xyz" if f"{axis}-axis" in statement.target
                    ]
                    if f".{sign}{letter.upper()}(" not in returned:
                        yield (
                            f"{statement.identifier}: {statement.subject} should be the"
                            f" {statement.target}, the code says '{returned}'"
                        )

    def limited_arms_on_a_base_held_still(self) -> Iterator[str]:
        """
        :return: Each robot whose arm lacks something, according to a statement, while
            its base keeps the default of holding still.
        """
        for statement in self.statements:
            if statement.relation != "lacks" or not statement.subject.endswith("Arm"):
                continue
            base_name = statement.subject.removesuffix("Arm") + "MobileBase"
            base = self.classes_in(file=statement.file).get(base_name)
            if base and "full_body_controlled" not in ast.unparse(base):
                yield (
                    f"{statement.identifier} with ROB-22: {statement.subject} lacks"
                    f" {statement.target}, but {base_name} keeps the default of"
                    " full_body_controlled"
                )


if __name__ == "__main__":
    [tree] = sys.argv[1:]
    knowledge = Path(__file__).parents[1] / "knowledge" / "statements.jsonl"
    comparison = StatementCodeComparison(
        statements=[
            Statement.from_json(line=line)
            for line in knowledge.read_text().splitlines()
        ],
        source_tree=Path(tree),
    )
    for mismatch in [
        *comparison.axes_that_differ(),
        *comparison.limited_arms_on_a_base_held_still(),
    ]:
        print(mismatch)
