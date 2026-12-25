"""
The texts a language model gets in the trust test.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from entries import Lot
from failures import Colour, Ending
from possible_failures import read_vocabulary
from solutions import RunPrompt

# %% the files


class TrustPrompt(StrEnum):
    """
    The texts, by the name of their file.
    """

    BACKGROUND = "background"
    """
    What everybody is told about the robot, the workshop and the demand.
    """

    ENTRIES = "entries"
    """
    What the new entries are and how they count.
    """

    WRITE_PYTHON = "write_python"
    """
    How knowledge is written as Python.
    """

    WRITE_RULES = "write_rules"
    """
    How knowledge is written as rules.
    """

    TASK_SAVED_PYTHON = "task_saved_python"
    """
    To turn the notes into Python.
    """

    TASK_SAVED_RULES = "task_saved_rules"
    """
    To turn the notes into rules.
    """

    TASK_ENTRIES_PYTHON = "task_entries_python"
    """
    To turn the entries into Python.
    """

    TASK_ENTRIES_RULES = "task_entries_rules"
    """
    To turn the entries into rules.
    """

    LOOK_UPS = "look_ups"
    """
    The look-ups that every form has.
    """

    LOOK_UPS_RUN = "look_ups_run"
    """
    The look-ups that need knowledge a program can run.
    """

    AUDIT = "audit"
    """
    How to check the new entries.
    """

    AUDIT_QUESTION = "audit_question"
    """
    The knowledge that is checked.
    """

    REPORT = "report"
    """
    The frame around what a program found out.
    """

    QUESTIONS = "questions"
    """
    How to answer questions about the knowledge.
    """

    DECIDE_WITH_NOTES = "decide_with_notes"
    """
    How to choose a plan with the notes and the entries.
    """

    @property
    def text(self) -> str:
        """
        What the file says.
        """
        return (Path(__file__).parent / "prompts" / f"{self.value}.md").read_text()


# %% what is filled in the same way everywhere


def describe_background(*, lot: Lot) -> str:
    """
    :param lot: The new entries, with their workshop and the demand.
    :return: What everybody is told.
    """
    return TrustPrompt.BACKGROUND.text.format(
        plans=RunPrompt.PLANS.text,
        attributes="\n".join(
            f"- {attribute.attribute_name}: {' '.join((attribute.meaning or '').split())}"
            for attribute in read_vocabulary().attributes
        ),
        endings=", ".join(f"{ending.name} ({ending.value})" for ending in Ending),
        colours=", ".join(colour.name for colour in Colour),
        after=lot.after,
        last=lot.after - 1,
        demand=lot.demand.text,
    )


def describe_entries(*, lot: Lot) -> str:
    """
    :param lot: The new entries.
    :return: What everybody is told about them, without the entries themselves.
    """
    return TrustPrompt.ENTRIES.text.format(count=len(lot.entries))
