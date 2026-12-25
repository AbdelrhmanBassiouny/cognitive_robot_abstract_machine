"""
Lets a program answer the questions about the entries, without a language model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from check import EntryChecker
from failures import Failure, Plan
from forms import ExecutableKnowledge
from judging import Question, QuestionClass
from possible_failures import AnyOf, Condition

# %% answering


@dataclass(kw_only=True)
class ProgramAnswerer:
    """
    Answers each kind of question by running or taking apart the knowledge.
    """

    checker: EntryChecker
    """
    Takes the entries apart.
    """

    new_failures: dict[str, Failure] = field(default_factory=dict)
    """
    The failures the questions are about, by letter.
    """

    @property
    def knowledge(self) -> ExecutableKnowledge:
        """
        The knowledge.
        """
        return self.checker.knowledge

    @property
    def readable(self) -> dict[str, dict[Plan, Condition]]:
        """
        When each entry that a program can read advises which plan.
        """
        return {
            name: plans
            for name, plans in self.checker.conditions.items()
            if not isinstance(plans, str)
        }

    def answer(self, *, question: Question) -> list[str]:
        """
        :param question: A question.
        :return: The names that answer it.
        """
        failure = self.new_failures.get(question.failure_letter)
        match question.question_class:
            case QuestionClass.APPLIES:
                return [
                    name
                    for name in self.readable
                    if self.knowledge.try_entry(name=name, failure=failure)
                ]
            case QuestionClass.DECIDES:
                return [
                    self.knowledge.decide(failure=failure, struck=frozenset()).plan.name
                ]
            case QuestionClass.READS:
                return [
                    name
                    for name, plans in self.readable.items()
                    if question.attribute_name
                    in AnyOf(parts=tuple(plans.values())).attribute_names
                ]
            case QuestionClass.POSSIBLE | QuestionClass.GRIPS_HARDER:
                return self.find_possible(question=question)
            case QuestionClass.CONTRADICTS:
                return [
                    report.name for report in self.checker.check() if report.partners
                ]
            case QuestionClass.HIDDEN:
                return self.find_hidden()

    def find_possible(self, *, question: Question) -> list[str]:
        """
        :param question: A question about failures that are only partly described.
        :return: The entries that can apply to such a failure, with a harder grip where
            the question asks for one.
        """
        needs_grip = question.question_class is QuestionClass.GRIPS_HARDER
        return [
            name
            for name, plans in self.readable.items()
            if any(
                self.checker.search.find_example(
                    conditions=[question.described, condition]
                )
                for plan, condition in plans.items()
                if not needs_grip or "SQUEEZE" in plan.name
            )
        ]

    def find_hidden(self) -> list[str]:
        """
        :return: The entries that can apply, but only where one certain earlier entry
            applies too.
        """
        applies = {
            name: AnyOf(parts=tuple(plans.values()))
            for name, plans in self.readable.items()
        }
        names = list(applies)
        search = self.checker.search
        return [
            name
            for position, name in enumerate(names)
            if search.find_example(conditions=[applies[name]])
            and any(
                not search.find_example(
                    conditions=[applies[name], applies[earlier].negated]
                )
                for earlier in names[:position]
            )
        ]
