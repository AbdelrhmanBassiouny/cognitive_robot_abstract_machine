"""
Exceptions raised by the EQL-RDR subsystem.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field

from typing_extensions import TYPE_CHECKING, Any

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.exceptions import DataclassException

if TYPE_CHECKING:
    from krrood.entity_query_language.rdr.conclusion_domain import ConclusionDomain


# %% branch-semantics dispatch


@dataclass(kw_only=True)
class AmbiguousBranchSemanticsError(DataclassException):
    """
    Two or more branch-semantics classes are equally specific for the same conclusion
    selector, so the winner would otherwise be decided by declaration order.

    Surfaced as an error so an accidental overlap is caught rather than masked.
    """

    selector: object
    """
    The conclusion selector node being dispatched when the collision occurred.
    """

    candidates: list[type]
    """
    The equally-specific branch-semantics classes that collided.
    """

    def error_message(self) -> str:
        names = ", ".join(sorted(candidate.__name__ for candidate in self.candidates))
        return f"{names} are equally specific for {type(self.selector).__name__}."

    def suggest_correction(self) -> str:
        return (
            "Give each class a distinct ``selector``, or have one subclass the other to "
            "declare it the more-specific special case."
        )


# %% rule construction


@dataclass(kw_only=True)
class ExpertAbort(DataclassException):
    """
    Raised by
    :meth:`~krrood.entity_query_language.rdr.interface.ExpertInterface.interact` when
    the expert cancels the session.
    """

    missing: list[str]
    """
    The names of the still-missing required answers, so the calling
    :class:`~krrood.entity_query_language.rdr.expert.Expert` can raise its own specific
    exception.
    """

    def error_message(self) -> str:
        return f"Expert cancelled without supplying: {', '.join(self.missing) or '(nothing)'}"

    def suggest_correction(self) -> str:
        return ""


@dataclass(kw_only=True)
class ConclusionSelectorAsConditionError(DataclassException):
    """Raised when a
    :class:`~krrood.entity_query_language.rules.conclusion_selector.ConclusionSelector` is
    used as a rule condition."""

    condition: SymbolicExpression
    """
    The offending node that was passed as a condition.
    """

    def error_message(self) -> str:
        return f"A ConclusionSelector cannot be used as a rule condition: {self.condition!r}"

    def suggest_correction(self) -> str:
        return ""


# %% underspecified inference targets


@dataclass(kw_only=True)
class NoInferenceTarget(DataclassException):
    """
    Raised when an underspecified ``Match`` has no ``...`` attribute to infer.
    """

    case_type: type
    """
    The type whose instances were queried.
    """

    def error_message(self) -> str:
        return f"{self.case_type.__name__} has no underspecified (`...`) attribute to infer."

    def suggest_correction(self) -> str:
        return "Mark the attribute to infer with `...`, e.g. an(Animal)(species=...)."


@dataclass(kw_only=True)
class QueryIsNotAMatch(DataclassException):
    """
    Raised when the RDR backend is asked to answer an expression that is not a ``Match``.

    Only a ``Match`` marks an attribute with ``...``, so anything else names no attribute
    for the backend to complete.
    """

    expression: Any
    """The expression the backend was handed."""

    def error_message(self) -> str:
        return (
            f"{type(self.expression).__name__} marks no attribute with `...`, so there "
            "is nothing for an RDR to infer."
        )

    def suggest_correction(self) -> str:
        return (
            "Evaluate a match that underspecifies the attribute, e.g. "
            "an(Animal)(species=...).from_(domain=animals)."
        )


@dataclass(kw_only=True)
class MultipleInferenceTargets(DataclassException):
    """
    Raised when a single-class RDR is handed more than one ``...`` attribute.
    """

    attribute_names: list[str]
    """
    The names of the attributes that were all marked with ``...``.
    """

    def error_message(self) -> str:
        return (
            "Single-class RDR infers one attribute, but several were underspecified: "
            f"{self.attribute_names}."
        )

    def suggest_correction(self) -> str:
        return "Use a separate RDR per attribute (or a future MultiClassRDR)."


@dataclass(kw_only=True)
class UnsupportedInferenceTarget(DataclassException):
    """
    Raised when an ``...`` attribute is an unbounded iterable.

    .. note::
        Inferring an unbounded-iterable (multi-valued) attribute is not currently
        supported; it is planned as a future feature of ``MultiClassRDR``.
    """

    case_type: type
    """
    The type whose instances were queried.
    """

    attribute_name: str
    """
    The name of the unbounded-iterable attribute that was marked with ``...``.
    """

    def error_message(self) -> str:
        return (
            f"{self.case_type.__name__}.{self.attribute_name} is an unbounded iterable; "
            "single-class RDR only infers single-valued attributes."
        )

    def suggest_correction(self) -> str:
        return "This will be supported by a future MultiClassRDR."


@dataclass(kw_only=True)
class UndeclaredInferenceTarget(DataclassException):
    """
    Raised when an ``...`` attribute is not a declared field of the case type, so the
    shape of the value to infer is unknown.
    """

    case_type: type
    """
    The type whose instances were queried.
    """

    attribute_name: str
    """
    The name of the attribute that was marked with ``...``.
    """

    def error_message(self) -> str:
        return (
            f"{self.case_type.__name__}.{self.attribute_name} is not a declared field of "
            f"{self.case_type.__name__}, so the value to infer cannot be checked."
        )

    def suggest_correction(self) -> str:
        return (
            f"Make {self.case_type.__name__} a dataclass that declares "
            f"{self.attribute_name} as a field."
        )


# %% rule-tree serialization


@dataclass
class EmptyRuleTreeError(DataclassException):
    """
    Raised when serializing an RDR that has no rules yet.
    """

    def error_message(self) -> str:
        return "Cannot serialize an empty RDR (no rules have been added)."

    def suggest_correction(self) -> str:
        return "Fit at least one rule before saving."


# %% expert answers


@dataclass
class NoAnswerProvided(DataclassException):
    """
    Raised when the expert session ended (via :class:`ExpertAbort`) without supplying a
    required answer. Concrete subclasses (:class:`NoConditionsProvided`,
    :class:`NoConclusionProvided`) fix which answer.
    """

    case: Any
    """
    The case for which the answer was never supplied.
    """

    answer_name: AnswerName
    """
    Which answer (conditions or conclusion) was never supplied.
    """

    def error_message(self) -> str:
        return f"The expert cancelled without supplying `{self.answer_name}` for {self.case!r}."

    def suggest_correction(self) -> str:
        return f"Retry with an interface that can supply `{self.answer_name}`."


@dataclass
class NoConditionsProvided(NoAnswerProvided):
    """
    Raised when the expert session ended without supplying the conditions answer.
    """

    answer_name: AnswerName = field(default=AnswerName.CONDITIONS, init=False)


@dataclass
class NoConclusionProvided(NoAnswerProvided):
    """
    Raised when the expert session ended without supplying the conclusion answer.
    """

    answer_name: AnswerName = field(default=AnswerName.CONCLUSION, init=False)


@dataclass
class ConditionsRequired(DataclassException):
    """
    Raised when a conditions answer is validated while still unset.
    """

    answer_name: AnswerName
    """
    The namespace variable the expert must assign a conditions expression to.
    """

    case_variable_name: str
    """
    The shared EQL variable the conditions expression must be built over.
    """

    def error_message(self) -> str:
        return f"Assign an EQL condition to `{self.answer_name}`, built over `{self.case_variable_name}`."

    def suggest_correction(self) -> str:
        return (
            f"e.g. `{self.answer_name} = {self.case_variable_name}.some_attr == True`."
        )


@dataclass
class ConditionsNotAnExpression(DataclassException):
    """
    Raised when a conditions answer is not an EQL expression.
    """

    value: Any
    """
    The offending value the expert assigned.
    """

    answer_name: AnswerName
    """
    The namespace variable the expert must assign a conditions expression to.
    """

    case_variable_name: str
    """
    The shared EQL variable the conditions expression must be built over.
    """

    case_instance_name: str
    """
    The namespace variable bound to the concrete case (a common source of confusion).
    """

    def error_message(self) -> str:
        return (
            f"`{self.answer_name}` must be an EQL expression built over `{self.case_variable_name}` "
            f"(got {type(self.value).__name__})."
        )

    def suggest_correction(self) -> str:
        return (
            f"Did you build it over `{self.case_instance_name}` (the concrete case) instead of "
            f"`{self.case_variable_name}`?"
        )


@dataclass
class ConclusionRequired(DataclassException):
    """
    Raised when no rule fired and the expert left the conclusion answer unset.
    """

    domain: ConclusionDomain
    """
    The resolved allowable-value domain of the conclusion attribute.
    """

    answer_name: AnswerName = field(default=AnswerName.CONCLUSION, init=False)
    """
    Always the conclusion answer.
    """

    def error_message(self) -> str:
        return "No rule fired for this case."

    def suggest_correction(self) -> str:
        return f"Assign a conclusion ({self.domain.hint()})."


@dataclass
class WrongConclusionProvided(DataclassException):
    """
    Raised when a conclusion answer was supplied but violates the resolved
    :class:`ConclusionDomain` in some way. Concrete subclasses each cover one violation.
    """

    domain: ConclusionDomain
    """
    The resolved allowable-value domain of the conclusion attribute.
    """

    answer_name: AnswerName = field(default=AnswerName.CONCLUSION, init=False)
    """
    Always the conclusion answer.
    """


@dataclass
class ConclusionMayNotBeNone(WrongConclusionProvided):
    """
    Raised when a conclusion answer is ``None`` but the declared type does not admit it.
    """

    def error_message(self) -> str:
        return "The conclusion may not be None."

    def suggest_correction(self) -> str:
        return f"Set {self.domain.hint()}."


@dataclass
class ConclusionNotInDomain(WrongConclusionProvided):
    """
    Raised when a conclusion answer is not one of the domain's enumerable members.
    """

    value: Any
    """
    The offending value the expert assigned.
    """

    def error_message(self) -> str:
        return f"The conclusion must be one of: {self.domain.display()} (got {self.value!r})."

    def suggest_correction(self) -> str:
        return f"Choose a value from the conclusion domain: {self.domain.display()}."


@dataclass
class ConclusionWrongType(WrongConclusionProvided):
    """
    Raised when a conclusion answer is not an instance of the domain's expected type(s).
    """

    value: Any
    """
    The offending value the expert assigned.
    """

    def error_message(self) -> str:
        return (
            f"The conclusion must be a {self.domain.type_display} "
            f"(got {type(self.value).__name__})."
        )

    def suggest_correction(self) -> str:
        return f"Provide a {self.domain.type_display}."


# %% fitting


@dataclass
class ExpertRequired(DataclassException):
    """
    Raised when a case needs a new rule but no expert was supplied to author it.
    """

    case: Any
    """
    The case that could not be fitted.
    """

    def error_message(self) -> str:
        return f"No expert was supplied to author a rule for {self.case!r}."

    def suggest_correction(self) -> str:
        return "Pass an `Expert` to `fit_case`/`fit`, or fit only cases the rule tree already classifies correctly."


@dataclass
class RDRDidNotConvergeError(DataclassException):
    """
    Raised when the fitting loop stops because the misclassified-case set repeated,
    meaning the rule tree oscillates instead of converging.
    """

    clashing_cases: List[Any]
    """
    The cases still misclassified when the repeat was detected.
    """

    passes: int
    """
    How many passes had completed at that point.
    """

    def error_message(self) -> str:
        cases = ", ".join(repr(case) for case in self.clashing_cases)
        return f"Fitting stopped after {self.passes} pass(es) without converging. Clashing cases: {cases}."

    def suggest_correction(self) -> str:
        return (
            "Supply conditions that distinguish the clashing cases from each other; a condition "
            "shared by all of them lets every new rule intercept the previously fitted case."
        )


@dataclass
class ConditionsNotInsertable(DataclassException):
    """
    Raised when a conditions answer is a well-formed expression that still cannot become
    a rule, because it is the node the new rule would be anchored on.
    """

    anchor: SymbolicExpression
    """
    The condition node the new rule would have been spliced beneath.
    """

    answer_name: AnswerName = field(default=AnswerName.CONDITIONS, init=False)
    """
    Names the conditions answer, so a re-prompt can attribute the failure to it.
    """

    def error_message(self) -> str:
        return f"The conditions are the rule's own anchor {self.anchor!r}, so the rule would refine itself."

    def suggest_correction(self) -> str:
        return "Give a condition that distinguishes this case from the one the anchored rule was written for."


# %% conditions written as text


@dataclass(kw_only=True)
class ConditionLanguageError(DataclassException, ABC):
    """
    Raised when a text is not a condition a program may answer with.
    """

    answer_name: AnswerName = field(default=AnswerName.CONDITIONS, init=False)
    """
    Names the conditions answer, so a re-prompt can attribute the failure to it.
    """


@dataclass(kw_only=True)
class ConditionNotReadable(ConditionLanguageError):
    """
    Raised when the text of a condition is not a single expression.
    """

    problem: str
    """
    Where and why reading it failed.
    """

    def error_message(self) -> str:
        return f"The condition is not a single expression: {self.problem}."

    def suggest_correction(self) -> str:
        return "Write one expression without an assignment, such as `case_variable.some_attribute > 3`."


@dataclass(kw_only=True)
class ConditionTooLong(ConditionLanguageError):
    """
    Raised when a condition has more of something than allowed, such as characters.
    """

    measured: str
    """
    What there is too much of.
    """

    count: int
    """
    How many there are.
    """

    limit: int
    """
    How many are allowed.
    """

    def error_message(self) -> str:
        return f"The condition has {self.count} {self.measured}, and {self.limit} are allowed."

    def suggest_correction(self) -> str:
        return "Leave out what is not needed to tell this case from the others."


@dataclass(kw_only=True)
class ConstructNotAllowed(ConditionLanguageError):
    """
    Raised when a condition holds something the language has no meaning for.
    """

    construct: str
    """
    The part of the text that is not allowed.
    """

    def error_message(self) -> str:
        return f"`{self.construct}` is not allowed at this place of a condition."

    def suggest_correction(self) -> str:
        return (
            "Use only one comparison at a time (==, !=, <, <=, >, >=) of attributes of `case_variable`, "
            "numbers, texts, True, False, None and enum members, sums, differences and products of numbers, "
            "and and_(...), or_(...) with two or more conditions and not_(...) with one. "
            "The Python words `and`, `or`, `not`, `in` and `is`, chained comparisons and other calls are not EQL."
        )


@dataclass(kw_only=True)
class NumberTooLarge(ConstructNotAllowed):
    """
    Raised when a condition holds a number beyond the greatest allowed one.
    """

    limit: float
    """
    The greatest number, leaving the sign out.
    """

    def error_message(self) -> str:
        return f"A number in the condition is larger than {self.limit:.0f}, the greatest one allowed."

    def suggest_correction(self) -> str:
        return "Compare with a number an attribute of the case can have."


@dataclass(kw_only=True)
class CalculationWithoutAttribute(ConstructNotAllowed):
    """
    Raised when a calculation reads no attribute, so that its result never changes.
    """

    def error_message(self) -> str:
        return f"The calculation `{self.construct}` reads no attribute of the case."

    def suggest_correction(self) -> str:
        return "Write its result instead."


@dataclass(kw_only=True)
class UnknownAttribute(ConditionLanguageError):
    """
    Raised when a condition reads an attribute it may not read or that does not exist.
    """

    attribute_name: str
    """
    The name that was read.
    """

    known_names: list[str]
    """
    The names that may be read.
    """

    def error_message(self) -> str:
        return f"The case has no attribute `{self.attribute_name}` that a condition may read."

    def suggest_correction(self) -> str:
        return f"Read one of: {', '.join(self.known_names)}."


@dataclass(kw_only=True)
class UnknownWithheldAttribute(DataclassException):
    """
    Raised when an attribute that should stay hidden does not exist, so that the one
    that was meant would be shown.
    """

    attribute_name: str
    """
    The name that should stay hidden.
    """

    known_names: list[str]
    """
    The attributes the case type has.
    """

    def error_message(self) -> str:
        return f"The case type has no attribute `{self.attribute_name}` to withhold."

    def suggest_correction(self) -> str:
        return f"Withhold one of: {', '.join(self.known_names)}."


@dataclass(kw_only=True)
class UnknownValue(ConditionLanguageError):
    """
    Raised when a condition names a value that is no member of a known enum.
    """

    value_name: str
    """
    The name that was used.
    """

    known_names: list[str]
    """
    The names that may be used.
    """

    def error_message(self) -> str:
        return f"`{self.value_name}` is not a known value."

    def suggest_correction(self) -> str:
        return f"Use an attribute of `case_variable` or one of: {', '.join(self.known_names) or '(no named values)'}."


@dataclass(kw_only=True)
class ValuesNotComparable(ConditionLanguageError):
    """
    Raised when a comparison can say nothing about a case, because its two sides are of
    different kinds or read no attribute.
    """

    comparison: str
    """
    The comparison as it was written.
    """

    left_type: type
    """
    The type of its left side.
    """

    right_type: type
    """
    The type of its right side.
    """

    def error_message(self) -> str:
        return f"`{self.comparison}` compares {self.left_type.__name__} with {self.right_type.__name__}, which says nothing about a case."

    def suggest_correction(self) -> str:
        return (
            "Compare an attribute with a value of its own type. Only numbers have an order, "
            "and only an attribute that can be missing can be compared with None."
        )


# %% rules that would do harm


@dataclass(kw_only=True)
class RuleObjection(DataclassException, ABC):
    """
    Raised when a condition is readable but a rule with it would do harm.
    """

    answer_name: AnswerName = field(default=AnswerName.CONDITIONS, init=False)
    """
    Names the conditions answer, so a re-prompt can attribute the failure to it.
    """

    example: Any
    """
    The case that shows the harm.

    The message never prints it, because it can hold attributes that must stay hidden.
    """


@dataclass(kw_only=True)
class MissesNewCase(RuleObjection):
    """
    Raised when a condition does not hold for the case its rule is written for.
    """

    def error_message(self) -> str:
        return "The condition does not hold for the new case, so the rule would not change its conclusion."

    def suggest_correction(self) -> str:
        return "Compare each part of the condition with the values of the new case."


@dataclass(kw_only=True)
class HoldsForCornerCase(RuleObjection):
    """
    Raised when a condition also holds for the case that the corrected rule was written
    for.
    """

    def error_message(self) -> str:
        return "The condition also holds for the earlier case that the present rule was written for."

    def suggest_correction(self) -> str:
        return (
            "Add a part that is true for the new case and false for the earlier case."
        )


@dataclass(kw_only=True)
class ChangesRecordedConclusion(RuleObjection):
    """
    Raised when a rule would change the conclusion of a recorded case.
    """

    case_number: int
    """
    The number of the recorded case.
    """

    def error_message(self) -> str:
        return f"The condition also holds for the recorded case {self.case_number}, whose conclusion is right and would change."

    def suggest_correction(self) -> str:
        return (
            f"Add a part that is true for the new case and false for the recorded case "
            f"{self.case_number}."
        )


# %% questions to a program


@dataclass(kw_only=True)
class UnknownCaseNumber(DataclassException):
    """
    Raised when no recorded case has the number that was asked for.
    """

    number: int
    """
    The number that was asked for.
    """

    known_numbers: list[int]
    """
    The numbers the recorded cases have.
    """

    def error_message(self) -> str:
        return f"There is no recorded case {self.number}."

    def suggest_correction(self) -> str:
        return f"Ask for one of: {', '.join(map(str, self.known_numbers)) or '(no case is recorded)'}."


@dataclass(kw_only=True)
class UnknownConclusion(DataclassException):
    """
    Raised when a program names a conclusion that does not exist.
    """

    answer_name: AnswerName = field(default=AnswerName.CONCLUSION, init=False)
    """
    Names the conclusion answer, so a re-prompt can attribute the failure to it.
    """

    conclusion: str
    """
    The conclusion as it was written.
    """

    known_conclusions: list[str]
    """
    The conclusions that exist.
    """

    def error_message(self) -> str:
        return f"`{self.conclusion}` is not a conclusion."

    def suggest_correction(self) -> str:
        return f"Choose one of: {', '.join(self.known_conclusions)}."


@dataclass(kw_only=True)
class ReplyNotReadable(DataclassException):
    """
    Raised when the reply of a program has no known form.
    """

    problem: str
    """
    What is wrong with the reply.
    """

    def error_message(self) -> str:
        return f"The reply could not be read: {self.problem}."

    def suggest_correction(self) -> str:
        return "Reply in one of the forms the question names."


@dataclass(kw_only=True)
class ReplyDoesNotFit(DataclassException):
    """
    Raised when a reply has a known form that does not answer the question.
    """

    answer_name: AnswerName
    """
    What the question asks for.
    """

    def error_message(self) -> str:
        return f"The question asks for the {self.answer_name}, and the reply gives something else."

    def suggest_correction(self) -> str:
        return f"Reply with the {self.answer_name}."


@dataclass(kw_only=True)
class NoLookUpsLeft(DataclassException):
    """
    Raised when a program asks to look something up more often than allowed.
    """

    limit: int
    """
    The number of look-ups allowed for one question.
    """

    def error_message(self) -> str:
        return f"No look-up is left; {self.limit} are allowed for one question."

    def suggest_correction(self) -> str:
        return "Answer the question, or say that you do not know."


@dataclass(kw_only=True)
class TriesUsedUp(ExpertAbort):
    """
    Raised when a program has given as many wrong answers as it may.
    """

    limit: int
    """
    The number of tries allowed for one question.
    """

    def error_message(self) -> str:
        return f"None of {self.limit} tries gave an acceptable answer."


@dataclass(kw_only=True)
class DoesNotKnow(ExpertAbort):
    """
    Raised when a program says that it does not know the answer.
    """

    reason: str
    """
    Why it does not know, in its own words.
    """

    def error_message(self) -> str:
        return f"The expert does not know the answer: {self.reason}"


# %% serialization


@dataclass(kw_only=True)
class MissingAddConclusionError(DataclassException):
    """
    Raised when saving a rule whose condition holds no ``Add`` conclusion, so the saved
    module has no value for the rule to conclude.
    """

    condition: Any
    """
    The rule's condition.
    """

    def error_message(self) -> str:
        return f"The rule condition {self.condition!r} holds no add(...) conclusion."

    def suggest_correction(self) -> str:
        return "Conclude every rule with an add(...) before saving the rule tree."
