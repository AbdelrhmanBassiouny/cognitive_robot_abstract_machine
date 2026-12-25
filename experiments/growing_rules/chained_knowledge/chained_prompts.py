"""
The texts that a language model gets, put together from the files in the folder of the
prompts.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

from answers import NoPlan
from chained_entries import ChainedEntry, write_entries
from entries import Limit
from failures import Colour, Ending, Failure, ObjectKind, Plan
from noise import SensorNoise
from possible_failures import describe_example, read_vocabulary
from solutions import RunPrompt
from statements import (
    CodeWord,
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Strength,
    StrengthStatement,
)

# %% the files


class ChainedPrompt(StrEnum):
    """
    The texts, by the name of their file.
    """

    BACKGROUND = "background"
    """
    What everybody is told about the robots and what they measure.
    """

    MEANING = "meaning"
    """
    What everybody is told about what the entries mean.
    """

    EVERYDAY_WORDS = "everyday_words"
    """
    How the measurements are called in everyday sentences.
    """

    FAULTS = "faults"
    """
    What can be wrong with entries, for whoever looks for it by reading.
    """

    FAULT_ANSWER = "fault_answer"
    """
    The form in which faults are named.
    """

    FIND_IN_EVERYTHING = "find_in_everything"
    """
    To look for faults in the entries as they came.
    """

    FIND_FROM_PAGE = "find_from_page"
    """
    To look for faults from one page of the notes.
    """

    FIND_IN_SMALL_GROUPS = "find_in_small_groups"
    """
    To look for faults among a few entries that are given together.
    """

    EXAMINE_NEWCOMER = "examine_newcomer"
    """
    To look for what a new entry brings.
    """

    SECOND_READING = "second_reading"
    """
    To read once more for what is missing.
    """

    LOOK_UPS = "look_ups"
    """
    What can be looked up in the notes.
    """

    DECIDE = "decide"
    """
    To say which plan the entries lead to.
    """

    KNOWLEDGE_WHOLE = "knowledge_whole"
    """
    That all entries are given.
    """

    KNOWLEDGE_PAGES = "knowledge_pages"
    """
    That one page is given.
    """

    PAGE_STATION = "page_station"
    """
    That a reader gets one page alone.
    """

    PAGE_CHAIN = "page_chain"
    """
    That a reader gets the linked pages as well.
    """

    SORT = "sort"
    """
    To write a card for each entry.
    """

    LIST_WHAT_BREAKS = "list_what_breaks"
    """
    To fill the table for the guard.
    """

    WRITE_ENTRIES = "write_entries"
    """
    To write entries in a form that a program can run.
    """

    CORRECTION = "correction"
    """
    To write some of them again.
    """

    FORM_PYTHON = "form_python"
    """
    What an entry looks like as Python.
    """

    FORM_RULES = "form_rules"
    """
    What an entry looks like as rules.
    """

    GUIDE_SHORT_PYTHON = "guide_short_python"
    """
    How names and exceptions work in Python, in a sentence.
    """

    GUIDE_SHORT_RULES = "guide_short_rules"
    """
    The same for rules.
    """

    GUIDE_EXAMPLES_PYTHON = "guide_examples_python"
    """
    The same with examples in Python.
    """

    GUIDE_EXAMPLES_RULES = "guide_examples_rules"
    """
    The same with examples as rules.
    """

    @property
    def text(self) -> str:
        """
        What the file says.
        """
        path = Path(__file__).parent / "prompts" / f"{self.value}.md"
        return path.read_text().strip()

    def fill_in(self, **parts: str | int) -> str:
        """
        :param parts: What stands in the places of the text that change.
        :return: The text with it and with what everybody is told.
        """
        return self.text.format(
            **parts,
            background=describe_background(),
            meaning=describe_meaning(),
            faults=self.FAULTS.text,
            fault_answer=self.FAULT_ANSWER.text.format(),
        )


# %% what is the same for everybody


def describe_background() -> str:
    """
    :return: What everybody is told about the robots.
    """
    return ChainedPrompt.BACKGROUND.text.format(
        plans=RunPrompt.PLANS.text.strip(),
        attributes="\n".join(
            f"- {attribute.attribute_name}: {' '.join((attribute.meaning or '').split())}"
            for attribute in read_vocabulary().attributes
        ),
        endings=", ".join(f"{ending.name} ({ending.value})" for ending in Ending),
        colours=", ".join(colour.name for colour in Colour),
    )


def describe_meaning() -> str:
    """
    :return: What everybody is told about what the entries mean.
    """
    return ChainedPrompt.MEANING.text.format(
        everyday_words=ChainedPrompt.EVERYDAY_WORDS.text
    )


def describe_noise() -> str:
    """
    :return: The size of the noise of every measurement that an entry can ask for.
    """
    return "\n".join(
        f"- {size:g} for {', '.join(names)}"
        for size, names in (one.value for one in SensorNoise)
    )


def describe_entries(*, entries: Iterable[ChainedEntry]) -> str:
    """
    :param entries: Some entries.
    :return: One line for each.
    """
    return "\n".join(entry.text for entry in entries)


def describe_failures(*, failures: dict[int, tuple[int, Failure]]) -> str:
    """
    :param failures: The station and the measurements of some failures, by number.
    :return: One line for each.
    """
    return "\n".join(
        f"failure {number}, at station {station}: {describe_example(failure=failure)}"
        for number, (station, failure) in failures.items()
    )


def list_answers() -> set[str]:
    """
    :return: Everything that may be answered for a failure.
    """
    return {*Plan.__members__, *NoPlan}


# %% examples for whoever writes entries down


def list_example_statements() -> dict[int, Statement]:
    """
    :return: One entry of each kind, about stations that are in no lot.
    """
    white, blue = (
        Strength(kind=kind, colour=colour, bears=bears)
        for kind, colour, bears in (
            (ObjectKind.CUP, Colour.WHITE, True),
            (ObjectKind.DRAWER, Colour.BLUE, False),
        )
    )
    shaking = Limit(attribute_name="arm_shaking", is_above=True, bound=3.5)
    apart = Limit(attribute_name="cameras_apart", is_above=False, bound=7.5)
    return {
        9001: StrengthStatement(station=901, strength=white),
        9002: LinkStatement(station=902, model=901, exceptions=(blue,)),
        9003: LinkStatement(station=903, model=902, exceptions=()),
        9004: RuleStatement(
            station=901,
            conditions=Conditions(limits=(shaking,)),
            conclusion=CodeWord.ACORN,
        ),
        9005: ExceptionStatement(
            station=902, conditions=Conditions(limits=(apart,)), word=CodeWord.ACORN
        ),
        9006: RuleStatement(
            station=None,
            conditions=Conditions(
                kind=ObjectKind.CUP,
                ending=Ending.SLID_OUT,
                colours=(Colour.WHITE, Colour.GREY),
                words=(CodeWord.ACORN,),
                bears=True,
            ),
            conclusion=Plan.SQUEEZE,
        ),
    }


def list_example_entries() -> list[ChainedEntry]:
    """
    :return: The same examples in words.
    """
    return write_entries(statements=list_example_statements(), lot_number=0)
