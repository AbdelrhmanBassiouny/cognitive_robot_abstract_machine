"""The three forms the same knowledge is kept in, and the guard behind them."""

from __future__ import annotations

import ast
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from uuid import UUID

from typing_extensions import Any, Callable, Iterator, Self

from entries import Lot
from exceptions import UnusableKnowledgeError
from failures import Colour, Ending, Failure, ObjectKind, Plan
from krrood.entity_query_language.factories import add, entity
from krrood.entity_query_language.rdr.condition_language import ConditionParser
from krrood.entity_query_language.rdr.exceptions import ConditionLanguageError
from krrood.entity_query_language.rdr.rule_tree import (
    insert_alternative,
    insert_refinement,
)
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from possible_failures import AllOf, AnyOf, Condition, read_vocabulary
from reading import CalledFunctions, ConditionReader

# %% what every form can do


class FormName(StrEnum):
    """The forms of the knowledge."""

    NOTES = "notes"
    """The saved notes, which only a language model can read."""

    PYTHON = "python"
    """The same knowledge as plain Python functions."""

    RULES = "rules"
    """The same knowledge as EQL rules with exceptions."""


@dataclass(kw_only=True)
class Knowledge(ABC):
    """What the robot knows: the new entries and, behind them, what was saved."""

    lot: Lot
    """The new entries in words, with the written demand."""

    @property
    @abstractmethod
    def saved_text(self) -> str:
        """What was saved before the entries came."""

    @abstractmethod
    def write_entries(self, *, struck: frozenset[str]) -> str:
        """
        :param struck: The names of the entries that are left out.
        :return: The other entries in this form.
        """


@dataclass(kw_only=True)
class NotesKnowledge(Knowledge):
    """The saved notes with the entries in words before them."""

    notes: str
    """The notes."""

    @property
    def saved_text(self) -> str:
        return self.notes

    def write_entries(self, *, struck: frozenset[str]) -> str:
        return "\n".join(
            entry.text for entry in self.lot.entries if entry.name not in struck
        )


@dataclass(kw_only=True, frozen=True)
class Advised:
    """What the knowledge says to do about a failure."""

    plan: Plan
    """The plan."""

    source: str
    """The entry or the part of the saved knowledge it comes from."""


@dataclass(kw_only=True)
class ExecutableKnowledge(Knowledge, ABC):
    """Knowledge that a program can run and take apart."""

    @abstractmethod
    def ask_entry(self, *, name: str, failure: Failure) -> Plan | None:
        """
        :param name: The name of an entry.
        :param failure: A failure.
        :return: The plan the entry advises, ``None`` when it does not apply.
        """

    @abstractmethod
    def read_entry(self, *, name: str) -> dict[Plan, Condition]:
        """
        :param name: The name of an entry.
        :return: For every plan it can advise, when it does.
        :raises NotReadableError: When a program cannot tell.
        :raises UnusableKnowledgeError: When there is no such entry.
        """

    @abstractmethod
    def read_saved(self) -> dict[Plan, Condition]:
        """
        :return: For every plan the saved knowledge can lead to, when it does; a failure
            for which it names none gets a person called.
        :raises NotReadableError: When a program cannot tell.
        """

    def read_everything(self, *, struck: frozenset[str]) -> dict[Plan, Condition]:
        """
        :param struck: The names of the entries that are left out.
        :return: For every plan :meth:`decide` can lead to, when it does.
        :raises NotReadableError: When a program cannot tell.
        """
        parts = [
            self.read_entry(name=entry.name)
            for entry in self.lot.entries
            if entry.name not in struck
        ]
        return read_in_order(parts=[*parts, self.read_saved()])

    @abstractmethod
    def ask_saved(self, *, failure: Failure) -> Advised:
        """
        :param failure: A failure.
        :return: What the saved knowledge says without the entries.
        """

    def try_entry(self, *, name: str, failure: Failure) -> Plan | None:
        """
        :param name: The name of an entry.
        :param failure: A failure.
        :return: As :meth:`ask_entry`, and ``None`` as well when the entry breaks off.
        """
        try:
            return self.ask_entry(name=name, failure=failure)
        except UnusableKnowledgeError:
            return None

    def decide(self, *, failure: Failure, struck: frozenset[str]) -> Advised:
        """
        :param failure: A failure.
        :param struck: The names of the entries that are left out.
        :return: What the first entry that applies says, or else the saved knowledge.
        """
        for entry in self.lot.entries:
            if entry.name in struck:
                continue
            plan = self.ask_entry(name=entry.name, failure=failure)
            if plan is not None:
                return Advised(plan=plan, source=entry.name)
        return self.ask_saved(failure=failure)


def read_in_order(*, parts: list[dict[Plan, Condition]]) -> dict[Plan, Condition]:
    """
    :param parts: For each part of some knowledge when it leads to which plan.
    :return: The same for all parts together, where the first that leads to a plan counts.
    """
    found: dict[Plan, list[Condition]] = {}
    earlier: tuple[Condition, ...] = ()
    for plans in parts:
        for plan, condition in plans.items():
            found.setdefault(plan, []).append(AllOf(parts=(condition, *earlier)))
        earlier += tuple(condition.negated for condition in plans.values())
    return {plan: AnyOf(parts=tuple(ways)) for plan, ways in found.items()}


# %% plain Python


@dataclass(kw_only=True)
class PythonSource:
    """A piece of Python that a language model wrote."""

    text: str
    """The source."""

    @property
    def allowed_calls(self) -> dict[str, Callable]:
        """The functions it may call besides its own."""
        return {
            called.__name__: called
            for called in (abs, all, any, bool, float, int, len, max, min, round, sum)
        }

    @cached_property
    def tree(self) -> ast.Module:
        """The source taken apart.

        :raises UnusableKnowledgeError: When it is no Python or does more than decide.
        """
        try:
            tree = ast.parse(self.text)
        except SyntaxError as error:
            raise UnusableKnowledgeError(fault=f"this is no Python: {error}") from error
        for node in ast.walk(tree):
            forbidden = isinstance(
                node,
                (ast.Import, ast.ImportFrom, ast.While, ast.ClassDef, ast.Global),
            ) or (isinstance(node, ast.Attribute) and node.attr.startswith("_"))
            if forbidden:
                raise UnusableKnowledgeError(
                    fault=f"this is not allowed: {ast.unparse(node)[:80]}"
                )
        return tree

    @cached_property
    def functions(self) -> dict[str, ast.FunctionDef]:
        """Its functions by name."""
        return {
            node.name: node
            for node in self.tree.body
            if isinstance(node, ast.FunctionDef)
        }

    @cached_property
    def names(self) -> dict[str, Any]:
        """Everything it defines, ready to be called."""
        names = {
            "__builtins__": self.allowed_calls,
            **{kind.__name__: kind for kind in (Colour, Ending, ObjectKind)},
        }
        exec(compile(self.tree, "knowledge", "exec"), names)
        return names

    def read_plans(self, *, name: str) -> dict[Plan, Condition]:
        """
        :param name: The name of one of its functions.
        :return: For every plan it can return, when it does.
        :raises NotReadableError: When a program cannot tell.
        :raises UnusableKnowledgeError: When it is missing.
        """
        if name not in self.functions:
            raise UnusableKnowledgeError(fault=f"there is no function {name}")
        constants = {
            target.id: node.value
            for node in self.tree.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        return CalledFunctions(
            failure_name="failure", functions=self.functions, constants=constants
        ).read_plans(name=name)

    def call(self, *, name: str, failure: Failure) -> Any:
        """
        :param name: The name of one of its functions.
        :param failure: The failure it gets.
        :return: What it returns.
        :raises UnusableKnowledgeError: When it is missing or breaks off.
        """
        if name not in self.functions:
            raise UnusableKnowledgeError(fault=f"there is no function {name}")
        try:
            return self.names[name](failure)
        except (
            ArithmeticError,
            LookupError,
            NameError,
            TypeError,
            ValueError,
        ) as error:
            raise UnusableKnowledgeError(
                fault=f"{name} breaks off at failure {failure.number}: {error!r}"
            ) from error


@dataclass(kw_only=True)
class PythonKnowledge(ExecutableKnowledge):
    """The knowledge as plain Python functions."""

    entry_source: PythonSource
    """One function per entry; each returns the name of a plan or ``None``."""

    saved_source: PythonSource
    """The function ``decide``, which returns the name of a plan and a reason."""

    @property
    def saved_text(self) -> str:
        return self.saved_source.text

    def write_entries(self, *, struck: frozenset[str]) -> str:
        lines = self.entry_source.text.splitlines()
        functions = self.entry_source.functions
        for name in struck.intersection(functions):
            function = functions[name]
            for line in range(function.lineno - 1, function.end_lineno):
                lines[line] = None
        return "\n".join(line for line in lines if line is not None)

    def ask_entry(self, *, name: str, failure: Failure) -> Plan | None:
        found = self.entry_source.call(name=name, failure=failure)
        if found is None:
            return None
        if found not in Plan.__members__:
            raise UnusableKnowledgeError(fault=f"{name} returns {found!r}")
        return Plan[found]

    def read_entry(self, *, name: str) -> dict[Plan, Condition]:
        return self.entry_source.read_plans(name=name)

    def read_saved(self) -> dict[Plan, Condition]:
        return self.saved_source.read_plans(name="decide")

    def ask_saved(self, *, failure: Failure) -> Advised:
        match self.saved_source.call(name="decide", failure=failure):
            case (str(plan), str(reason)) if plan in Plan.__members__:
                return Advised(plan=Plan[plan], source=reason)
            case other:
                raise UnusableKnowledgeError(
                    fault=f"decide returns {other!r} at failure {failure.number}"
                )


# %% EQL rules


@dataclass(kw_only=True)
class Rule:
    """One rule with its exceptions, as a language model wrote it."""

    name: str
    """What it is called."""

    condition: str
    """When it applies, in the condition language."""

    plan: Plan
    """What to do then."""

    because: str = ""
    """Where it comes from."""

    exceptions: list[Rule] = field(default_factory=list)
    """Rules that go before it where it applies, the first that applies counts."""

    @classmethod
    def from_json(cls, *, data: Any) -> Self:
        """
        :param data: The rule as a language model wrote it.
        :return: The rule.
        :raises UnusableKnowledgeError: When something is missing or unknown.
        """
        match data:
            case {
                "name": str(name),
                "condition": str(condition),
                "plan": str(plan),
                **others,
            } if plan in Plan.__members__:
                return cls(
                    name=name,
                    condition=condition,
                    plan=Plan[plan],
                    because=str(others.get("because", "")),
                    exceptions=[
                        cls.from_json(data=one) for one in others.get("exceptions", [])
                    ],
                )
        raise UnusableKnowledgeError(
            fault=f'a rule needs "name", "condition" and a known "plan": {data}'
        )

    def write(self, *, depth: int = 0) -> str:
        """
        :param depth: How many rules it is an exception of.
        :return: The rule as text.
        """
        indent, word = "    " * depth, "except " if depth else ""
        because = f"  # {self.because}" if self.because else ""
        lines = [
            f"{indent}{word}{self.name}: if {self.condition}: {self.plan.name}{because}"
        ]
        lines += [one.write(depth=depth + 1) for one in self.exceptions]
        return "\n".join(lines)

    def walk(self) -> Iterator[Rule]:
        """
        :return: The rule and all exceptions below it.
        """
        yield self
        for exception in self.exceptions:
            yield from exception.walk()

    def read(self) -> dict[Plan, Condition]:
        """
        :return: For every plan it can lead to, when it does.
        :raises NotReadableError: When a program cannot tell.
        """
        found: dict[Plan, list[Condition]] = {}
        reader = ConditionReader(failure_name="case_variable", missing_differs=False)
        own = reader.read(node=ast.parse(self.condition, mode="eval").body)
        earlier = [own]
        for exception in self.exceptions:
            applies = reader.read(node=ast.parse(exception.condition, mode="eval").body)
            for plan, condition in exception.read().items():
                found.setdefault(plan, []).append(AllOf(parts=(*earlier, condition)))
            earlier.append(applies.negated)
        found.setdefault(self.plan, []).append(AllOf(parts=tuple(earlier)))
        return {plan: AnyOf(parts=tuple(ways)) for plan, ways in found.items()}


@dataclass(kw_only=True)
class RuleTree:
    """Rules in order, run by the rule engine of the entity query language."""

    rules: list[Rule]
    """The rules; the first that applies counts."""

    names: dict[UUID, str] = field(default_factory=dict)
    """The name of the rule behind each condition of the tree."""

    @cached_property
    def engine(self) -> EQLSingleClassRDR:
        """The rules in the engine.

        :raises UnusableKnowledgeError: When it refuses a condition.
        """
        engine = EQLSingleClassRDR(case_type=Failure, conclusion_attribute_name="plan")
        for rule in self.rules:
            condition = self.parse(engine=engine, rule=rule)
            if engine.query is None:
                query = entity(engine.case_variable).where(condition)
                with query:
                    add(engine.conclusion_variable, rule.plan)
                query.build()
                engine.query = query
                anchor = query._conditions_root_
            else:
                anchor = insert_alternative(
                    engine.query._conditions_root_,
                    condition,
                    engine.conclusion_variable,
                    rule.plan,
                )
            self.names[anchor._id_] = rule.name
            self.add_exceptions(engine=engine, anchor=anchor, rule=rule)
        return engine

    def add_exceptions(
        self, *, engine: EQLSingleClassRDR, anchor: Any, rule: Rule
    ) -> None:
        """
        :param engine: The engine that gets the exceptions.
        :param anchor: The condition of the rule in the engine.
        :param rule: The rule.
        """
        for exception in rule.exceptions:
            added = insert_refinement(
                anchor,
                self.parse(engine=engine, rule=exception),
                engine.conclusion_variable,
                exception.plan,
            )
            self.names[added._id_] = exception.name
            self.add_exceptions(engine=engine, anchor=added, rule=exception)

    @staticmethod
    def parse(*, engine: EQLSingleClassRDR, rule: Rule) -> Any:
        """
        :param engine: The engine the rule is for.
        :param rule: The rule.
        :return: Its condition as an expression.
        :raises UnusableKnowledgeError: When it is no condition of the language.
        """
        parser = ConditionParser(
            case_variable=engine.case_variable, vocabulary=read_vocabulary()
        )
        try:
            return parser.parse(text=rule.condition)
        except ConditionLanguageError as error:
            raise UnusableKnowledgeError(fault=f"{rule.name}: {error}") from error

    def ask(self, *, failure: Failure) -> Advised | None:
        """
        :param failure: A failure.
        :return: What the rules say, ``None`` when none applies.
        """
        if not self.rules:
            return None
        trace = self.engine.trace_classification(case=failure)
        if trace.conclusion is ...:
            return None
        return Advised(plan=trace.conclusion, source=self.names[trace.firing_anchor_id])


@dataclass(kw_only=True)
class RuleKnowledge(ExecutableKnowledge):
    """The knowledge as EQL rules."""

    entry_rules: list[Rule]
    """One rule per entry, by the name of the entry."""

    saved_rules: list[Rule]
    """What was saved, as rules in order."""

    @cached_property
    def entry_trees(self) -> dict[str, RuleTree]:
        """Each entry as a small tree of its own."""
        return {rule.name: RuleTree(rules=[rule]) for rule in self.entry_rules}

    @cached_property
    def saved_tree(self) -> RuleTree:
        """The saved rules as one tree."""
        return RuleTree(rules=self.saved_rules)

    @property
    def saved_text(self) -> str:
        return "\n".join(rule.write() for rule in self.saved_rules)

    def write_entries(self, *, struck: frozenset[str]) -> str:
        return "\n".join(
            rule.write() for rule in self.entry_rules if rule.name not in struck
        )

    def ask_entry(self, *, name: str, failure: Failure) -> Plan | None:
        if name not in self.entry_trees:
            raise UnusableKnowledgeError(fault=f"there is no rule {name}")
        advised = self.entry_trees[name].ask(failure=failure)
        return None if advised is None else advised.plan

    def read_entry(self, *, name: str) -> dict[Plan, Condition]:
        if name not in self.entry_trees:
            raise UnusableKnowledgeError(fault=f"there is no rule {name}")
        return self.entry_trees[name].rules[0].read()

    def read_saved(self) -> dict[Plan, Condition]:
        return read_in_order(parts=[rule.read() for rule in self.saved_rules])

    def ask_saved(self, *, failure: Failure) -> Advised:
        return self.saved_tree.ask(failure=failure) or Advised(
            plan=Plan.CALL_A_PERSON, source="no rule applies"
        )
