"""Asks one question in the interactive shell, as a person would see it.

This runs in a process of its own with the version of ``krrood`` that
has the shell. What the accepted condition holds for is only worked out
after the shell has closed, when the other cases are handed over.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.entity_query_language.rdr.exceptions import NoAnswerProvided
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.guard_condition import GuardCondition
from krrood.entity_query_language.rdr.interactive import IPythonInterface
from krrood.entity_query_language.rdr.serialization import NullModelSaver
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from practice_cases import FailedGrasp, Repair


class ShellFile(StrEnum):
    """The files through which the shell's process and its driver talk."""

    RULES = "rules.py"
    """The rules at the moment of the question."""

    QUESTION = "question.json"
    """The case in question and its right repair."""

    CLOSED = "closed"
    """Appears when the shell has closed."""

    CASES = "cases.json"
    """All cases, handed over once the shell has closed."""

    HOLDS_FOR = "holds_for.json"
    """For each of those cases whether the condition holds, ``null`` for a case
    that stops it with an error, or ``null`` altogether without a condition."""


@dataclass
class RememberingInterface(IPythonInterface):
    """The shell as it is, which remembers the accepted condition."""

    accepted: SymbolicExpression | None = None
    """The accepted condition."""

    def interact(self, context, requests, initial_errors=None):
        answers = super().interact(context, requests, initial_errors=initial_errors)
        self.accepted = answers[AnswerName.CONDITIONS]
        return answers


def find_out_whether_it_holds(
    *, condition: SymbolicExpression, case_variable: Variable, case: FailedGrasp
) -> bool | None:
    """
    :param condition: A condition the shell accepted.
    :param case_variable: What the condition is about.
    :param case: A case.
    :return: Whether the condition holds, or ``None`` when the case stops it with an error.
    """
    try:
        return GuardCondition(original_expression=condition).holds_for(
            shared_variable=case_variable, case=case
        )
    except TypeError:
        return None


def ask(*, folder: Path) -> None:
    """
    :param folder: Where the files of the question are.
    """
    question = json.loads((folder / ShellFile.QUESTION).read_text())
    rdr = EQLSingleClassRDR.load(path=str(folder / ShellFile.RULES))
    rdr.model_saver = NullModelSaver()
    interface = RememberingInterface(rdr=rdr, use_color=False)
    try:
        rdr.fit_case(
            FailedGrasp.from_json(data=question["case"]),
            Repair(question["repair"]),
            Expert(interface=interface),
        )
    except NoAnswerProvided as error:
        print(error.error_message())
    (folder / ShellFile.CLOSED).touch()
    while not (folder / ShellFile.CASES).exists():
        time.sleep(0.05)
    cases = json.loads((folder / ShellFile.CASES).read_text())
    holds_for = None
    if interface.accepted is not None:
        holds_for = [
            find_out_whether_it_holds(
                condition=interface.accepted,
                case_variable=rdr.case_variable,
                case=FailedGrasp.from_json(data=case),
            )
            for case in cases
        ]
    (folder / ShellFile.HOLDS_FOR).write_text(json.dumps(holds_for))


if __name__ == "__main__":
    ask(folder=Path(sys.argv[1]))
