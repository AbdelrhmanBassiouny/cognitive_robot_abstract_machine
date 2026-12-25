"""
Compares the engine version behind the shell with plain Python over the rules saved for
the rule questions, and over the conditions typed at the shell.

It runs with the ``krrood`` of the branch ``D-ui``, as the shell did.
"""

from __future__ import annotations

import ast
import gzip
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from typing_extensions import Any

from comparing import Comparison
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from plain_rules import CaseReader, SavedRulesFile
from practice_cases import PracticeCase


# %% conditions as they were typed


@dataclass(kw_only=True)
class TypedConditionReader(ast.NodeTransformer):
    """
    Brings a condition typed at the shell into the form that :class:`CaseReader` reads.
    """

    case: CaseReader
    """
    Reads the case the question was about, which can be named at the shell.
    """

    def visit_Attribute(self, node: ast.Attribute) -> ast.expr:
        """
        :param node: An attribute.
        :return: Its value when it belongs to the case of the question; the member itself
            for the name of a member of an enumeration.
        """
        match node:
            case ast.Attribute(value=ast.Attribute() as member, attr="name"):
                return member
            case ast.Attribute(value=ast.Name(id="case_instance"), attr=name):
                return ast.Constant(value=self.case.values[name])
        return node

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.expr:
        """
        :param node: Python's own ``and`` or ``or``.
        :return: What the shell keeps of it: the last part of ``and``, a fault that the
            first report names.
        """
        if not isinstance(node.op, ast.And):
            raise SystemExit(f"Not expected: {ast.unparse(node)}")
        return self.visit(node.values[-1])


# %% the comparison


@dataclass(kw_only=True)
class ShellComparison:
    """
    Compares what the shell's engine told with plain Python.
    """

    results: Path = Path(__file__).parent.parent / "results"
    """
    The folder with the finished results.
    """

    cases: list[PracticeCase] = field(default_factory=PracticeCase.load_all)
    """
    The stored cases.
    """

    stopped: int = 0
    """
    How many cases stopped an accepted condition with an error during the runs.
    """

    def compare_rules(self) -> Comparison:
        """
        :return: What the saved rules conclude for every stored case.
        """
        comparison = Comparison(about="shell: conclusions of the saved rules")
        for path in sorted((self.results / "questions").glob("order_*.py")):
            engine = EQLSingleClassRDR.load(path=str(path))
            rules = SavedRulesFile(path=path).rules
            for position, one in enumerate(self.cases):
                found = engine.classify(one.case)
                deciding = rules.find_counting(case=one.case)
                comparison.compare(
                    engine=None if found in (None, ...) else found.name,
                    plain=None if deciding is None else deciding.conclusion,
                    question=f"{path.stem}, case {position}",
                )
        return comparison

    def compare_conditions(self) -> Comparison:
        """
        :return: For which cases the accepted conditions hold.
        """
        comparison = Comparison(about="shell: cases an accepted condition holds for")
        questions = json.loads((self.results / "questions/questions.json").read_text())
        places = {one["identifier"]: one["case_position"] for one in questions}
        for answer in self.read_answers():
            asked = self.cases[places[answer["question"]]].case
            condition = TypedConditionReader(
                case=CaseReader.from_case(case=asked)
            ).visit(self.find_condition(typed=answer["typed"]))
            for position, (one, holds) in enumerate(
                zip(self.cases, answer["holds_for"])
            ):
                if holds is None:
                    self.stopped += 1
                    continue
                comparison.compare(
                    engine=holds,
                    plain=CaseReader.from_case(case=one.case).holds(node=condition),
                    question=f"{ast.unparse(condition)}, case {position}",
                )
        return comparison

    def read_answers(self) -> Iterator[dict[str, Any]]:
        """
        :return: Every answer at the shell that ended with an accepted condition.
        """
        for path in sorted(self.results.glob("question_step*.json.gz")):
            for line in gzip.decompress(path.read_bytes()).decode().splitlines():
                answer = json.loads(line)
                if answer["way"] == "shell" and answer["holds_for"] is not None:
                    yield answer

    @staticmethod
    def find_condition(*, typed: list[str]) -> ast.expr:
        """
        :param typed: What was typed.
        :return: The condition that was typed last.
        """
        starts = ("%conditions ", "conditions = ")
        [*_, last] = [line for line in typed if line.startswith(starts)]
        return ast.parse(last[len(starts[0]) :].strip(), mode="eval").body


if __name__ == "__main__":
    comparison = ShellComparison()
    for one in (comparison.compare_rules(), comparison.compare_conditions()):
        print(f"{one.different:6} of {one.asked:6} differ: {one.about}")
        for example in one.examples:
            print(example)
    print(f"{comparison.stopped} cases stopped a condition with an error")
