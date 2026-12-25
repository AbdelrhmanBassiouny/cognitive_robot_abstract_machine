"""
The two forms in which a language model writes entries: how its answer is split into
entries, whether each of them can be used, and whether it means what its sentence says.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import cached_property
from multiprocessing import get_context

from typing_extensions import Any

from areas import Area, NamedArea
from attempts import Attempt
from chained_deciding import (
    ChainedDecider,
    ConclusionTree,
    PythonDecider,
    RulesDecider,
    WrittenRule,
    make_named_failure,
)
from chained_prompts import (
    ChainedPrompt,
    describe_entries,
    list_example_entries,
    list_example_statements,
)
from chained_settings import Guide
from exceptions import UnusableKnowledgeError
from failures import Failure
from form_writers import FormWriter, PythonWriter, RulesWriter
from krrood.patterns.called_positionally import called_positionally
from named_conditions import NamedCondition, Topic
from possible_failures import FailureShape
from statements import CodeWord, Statement
from written_entries import PythonForm, RuleKey, RulesForm, WrittenEntry, WrittenForm

# %% the forms


@dataclass(kw_only=True)
class EntryLanguage(ABC):
    """
    A form in which entries are written.
    """

    @property
    @abstractmethod
    def writer(self) -> FormWriter:
        """
        Writes entries in this form without a mistake.
        """

    @property
    @abstractmethod
    def form_prompt(self) -> ChainedPrompt:
        """
        Explains the form.
        """

    @property
    @abstractmethod
    def guides(self) -> dict[Guide, ChainedPrompt]:
        """
        Explain how names and exceptions work.
        """

    @abstractmethod
    def split(self, *, text: str) -> dict[int, str]:
        """
        :param text: What a language model answered.
        :return: The text of each entry by its number, so that one that cannot be read
            spoils no other.
        """

    @abstractmethod
    def join(self, *, texts: dict[int, str]) -> str:
        """
        :param texts: The text of each entry by its number.
        :return: All of them as one text in this form.
        """

    @abstractmethod
    def read(self, *, text: str) -> WrittenForm:
        """
        :param text: Some entries in this form.
        :return: The entries.
        """

    @abstractmethod
    def make_decider(self, *, text: str) -> ChainedDecider:
        """
        :param text: Some entries in this form.
        :return: What decides failures with them.
        """

    @abstractmethod
    def try_out(self, *, text: str, number: int, failures: list[Failure]) -> None:
        """
        Run one entry, and raise whatever goes wrong with it.

        :param text: The entry.
        :param number: Its number.
        :param failures: Failures to run it with.
        """

    def write_examples(self) -> str:
        """
        :return: One entry of each kind in this form.
        """
        return self.writer.write(statements=list_example_statements())

    def explain(self, *, guide: Guide) -> str:
        """
        :param guide: How much is explained.
        :return: How names and exceptions work.
        """
        return self.guides[guide].text.format(
            sentences=describe_entries(entries=list_example_entries()),
            written=self.write_examples(),
        )


@dataclass(kw_only=True)
class PythonLanguage(EntryLanguage):
    """
    Each entry is a function.
    """

    @property
    def writer(self) -> PythonWriter:
        return PythonWriter()

    @property
    def form_prompt(self) -> ChainedPrompt:
        return ChainedPrompt.FORM_PYTHON

    @property
    def guides(self) -> dict[Guide, ChainedPrompt]:
        return {
            Guide.SHORT: ChainedPrompt.GUIDE_SHORT_PYTHON,
            Guide.EXAMPLES: ChainedPrompt.GUIDE_EXAMPLES_PYTHON,
        }

    def split(self, *, text: str) -> dict[int, str]:
        functions = re.findall(
            r"^@.*?^def entry_(\d+)\(.*?(?=^@|^```|\Z)", text, re.DOTALL | re.MULTILINE
        )
        whole = re.finditer(
            r"^@.*?^def entry_\d+\(.*?(?=^@|^```|\Z)", text, re.DOTALL | re.MULTILINE
        )
        return {
            int(number): one.group().strip()
            for number, one in zip(functions, whole, strict=True)
        }

    def join(self, *, texts: dict[int, str]) -> str:
        return "\n\n".join(texts.values())

    def read(self, *, text: str) -> PythonForm:
        return PythonForm.from_text(text=text, helpers=self.make_helpers(answer=None))

    def make_decider(self, *, text: str) -> PythonDecider:
        return PythonDecider(text=text)

    @staticmethod
    def make_helpers(*, answer: bool | None) -> dict[str, Callable]:
        """
        :param answer: What is to be concluded about everything.
        :return: The functions for the names and for what an object bears.
        """

        @called_positionally
        def conclude(failure: Failure) -> bool | None:
            """
            :param failure: A failure.
            :return: The same for every failure.
            """
            return answer

        return {str(name): conclude for name in (*CodeWord, Topic.BEARS_HARDER)}

    def try_out(self, *, text: str, number: int, failures: list[Failure]) -> None:
        for answer in (None, True, False):
            form = PythonForm.from_text(
                text=text, helpers=self.make_helpers(answer=answer)
            )
            placed = form.source.names[f"entry_{number}"]
            for failure in failures:
                list(placed.function(failure))


@dataclass(kw_only=True)
class RulesLanguage(EntryLanguage):
    """
    Each entry is a JSON object on a line of its own that begins with its number.
    """

    number_key: str = "entry"
    """
    The key of the number.
    """

    @property
    def writer(self) -> RulesWriter:
        return RulesWriter()

    @property
    def form_prompt(self) -> ChainedPrompt:
        return ChainedPrompt.FORM_RULES

    @property
    def guides(self) -> dict[Guide, ChainedPrompt]:
        return {
            Guide.SHORT: ChainedPrompt.GUIDE_SHORT_RULES,
            Guide.EXAMPLES: ChainedPrompt.GUIDE_EXAMPLES_RULES,
        }

    def split(self, *, text: str) -> dict[int, str]:
        head = rf'^\{{\s*"{self.number_key}":\s*(\d+)\s*,?'
        found: dict[int, str] = {}
        for line in re.split(rf"(?={head})", text, flags=re.MULTILINE):
            begin = re.match(head, line)
            if begin is not None:
                rest = line[begin.end() :].split("\n```")[0]
                found[int(begin.group(1))] = "{" + rest.strip()
        return found

    def join(self, *, texts: dict[int, str]) -> str:
        lines = [f'"{number}": {text}' for number, text in texts.items()]
        return "{\n" + ",\n".join(lines) + "\n}"

    def read(self, *, text: str) -> RulesForm:
        return RulesForm.from_text(text=text)

    def make_decider(self, *, text: str) -> RulesDecider:
        return RulesDecider(text=text)

    def write_examples(self) -> str:
        """
        Like :meth:`EntryLanguage.write_examples`, with one line for each entry.
        """
        return "\n".join(
            self.write_line(number=number, said=said)
            for number, said in list_example_statements().items()
        )

    def write_line(self, *, number: int, said: Statement) -> str:
        """
        :param number: The number of an entry.
        :param said: What it says.
        :return: The line that a language model should write for it.
        """
        return json.dumps({self.number_key: number, **self.writer.describe(said=said)})

    def try_out(self, *, text: str, number: int, failures: list[Failure]) -> None:
        for rule in self.read(text=text).by_number[number].get(RuleKey.RULES, []):
            tree = ConclusionTree(
                subject=rule[RuleKey.CONCLUDE],
                rules=[WrittenRule(condition=rule[RuleKey.WHEN], value=True)],
            )
            for failure in failures:
                tree.ask(failure=make_named_failure()(**vars(failure)))


# %% can an entry be used


@dataclass(kw_only=True)
class EntryTrial:
    """
    Finds out whether the checker can read an entry and whether it runs.
    """

    language: EntryLanguage
    """
    The form.
    """

    failures: list[Failure]
    """
    Failures to run it with.
    """

    def find_fault(self, *, number: int, text: str) -> str | None:
        """
        :param number: The number of an entry.
        :param text: How it was written.
        :return: Why it cannot be used, ``None`` when it can.
        """
        return Attempt.make(work=lambda: self.use(number=number, text=text)).fault

    def use(self, *, number: int, text: str) -> WrittenEntry:
        """
        :param number: The number of an entry.
        :param text: How it was written.
        :return: The entry, after it was read and run; whatever is wrong is raised.
        """
        whole = self.language.join(texts={number: text})
        form = self.language.read(text=whole)
        if form.find_numbers() != [number]:
            raise UnusableKnowledgeError(fault=f"it is not only entry {number}")
        entry = form.read_entry(number=number)
        for name, station in (("station", entry.station), ("model", entry.model)):
            if not isinstance(station, int | None):
                raise UnusableKnowledgeError(fault=f"the {name} is {station!r}")
        if entry.model is not None and entry.station is None:
            raise UnusableKnowledgeError(fault="all stations are built like one")
        for saying in entry.sayings:
            NamedArea.from_condition(condition=saying.condition)
        self.language.try_out(text=whole, number=number, failures=self.failures)
        return entry


@dataclass(kw_only=True)
class EntryInspector:
    """
    Lets other processes try out entries, for many interviews at the same time.
    """

    trial: EntryTrial
    """
    What is done with each entry.
    """

    # The first thread that uses a query never reports its end, see
    # ``engine_limits/thread_that_never_ends.py``.
    workers: Executor = field(
        default_factory=lambda: ProcessPoolExecutor(3, mp_context=get_context("spawn"))
    )
    """
    Run what a language model wrote apart from everything else.
    """

    def find_faults(self, *, texts: dict[int, str]) -> dict[int, str]:
        """
        :param texts: The text of some entries by number.
        :return: Why it cannot be used, for each that cannot.
        """
        faults = {
            number: self.workers.submit(self.trial.find_fault, number=number, text=text)
            for number, text in texts.items()
        }
        return {
            number: found.result()
            for number, found in faults.items()
            if found.result() is not None
        }


# %% does an entry mean what it should


@dataclass(kw_only=True)
class MeaningComparison:
    """
    Compares two ways to write an entry for all possible failures.
    """

    @cached_property
    def shapes(self) -> list[Area]:
        """
        All possible failures, by what stands there and how the try ended.
        """
        return [
            one.area
            for shape in FailureShape.every_known()
            for one in NamedArea.from_condition(condition=shape.condition)
        ]

    def is_same(self, *, one: WrittenEntry, other: WrittenEntry) -> bool:
        """
        :param one: An entry.
        :param other: The same entry, written by somebody else.
        :return: Whether both hold at the same stations and conclude the same of every
            possible failure.
        """
        if (one.station, one.model) != (other.station, other.model):
            return False
        own, others = self.sort_areas(entry=one), self.sort_areas(entry=other)
        return all(
            self.is_within(inner=own.get(key, []), outer=others.get(key, []))
            and self.is_within(inner=others.get(key, []), outer=own.get(key, []))
            for key in own.keys() | others.keys()
        )

    def sort_areas(
        self, *, entry: WrittenEntry
    ) -> dict[tuple[str, Any, frozenset[NamedCondition]], list[Area]]:
        """
        :param entry: An entry.
        :return: The possible failures of which it concludes something, by what it
            concludes and which conclusions it needs.
        """
        found: dict[tuple[str, Any, frozenset[NamedCondition]], list[Area]] = {}
        for saying in entry.sayings:
            for part in NamedArea.from_condition(condition=saying.condition):
                for shape in self.shapes:
                    both = shape.meet(other=part.area)
                    if both is not None:
                        key = (str(saying.subject), saying.value, part.needed)
                        found.setdefault(key, []).append(both)
        return found

    @staticmethod
    def is_within(*, inner: list[Area], outer: list[Area]) -> bool:
        """
        :param inner: Some areas.
        :param outer: Other areas.
        :return: Whether the others cover all of them.
        """
        return not any(one.leave_out(others=outer) for one in inner)
