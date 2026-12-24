"""
The *mechanism* for how to get answers (rule conditions and conclusions) from an expert.

An :class:`ExpertInterface` is the I/O strategy an :class:`~krrood.entity_query_language.rdr.expert.Expert`
delegates to. The :class:`Expert` decides *what* to ask (a condition, or a conclusion +
condition) and *how to validate* it; the interface owns the build-namespace → render →
run → validate → re-prompt loop. Concrete interfaces implement only :meth:`ExpertInterface._run`.

Two value objects carry the request across the boundary:

* :class:`CaseContext` — the concrete case, the shared EQL variable, and the current /
  target conclusions.
* :class:`AnswerRequest` — one named answer the expert must supply, with a validator and
  an example.

The expert writes **EQL expressions**: conditions that are built over the
``case_variable`` (the shared rule-tree variable), while ``case_instance`` is the concrete
object they can inspect and experiment on.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from typing_extensions import TYPE_CHECKING, Any, Callable, Dict, List, Optional

from krrood.entity_query_language.core.mapped_variable import CanBehaveLikeAVariable
from krrood.entity_query_language.rdr.exceptions import (
    ExpertAbort,
    HoldsForCornerCase,
    MissesNewCase,
    RuleObjection,
)
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName, NamespaceName
from krrood.entity_query_language.rdr.guard_condition import GuardCondition
from krrood.entity_query_language.scope import get_definition_scope
from krrood.exceptions import DataclassException

if TYPE_CHECKING:
    from krrood.entity_query_language.core.base_expressions import SymbolicExpression
    from krrood.entity_query_language.rdr.conclusion_helper import ConclusionHelper
    from krrood.entity_query_language.rdr.conclusion_domain import ConclusionDomain
    from krrood.entity_query_language.rdr.condition_resolver import ResolvedCondition
    from krrood.entity_query_language.rdr.corner_case import CornerCaseStore
    from krrood.entity_query_language.rdr.observer import ClassificationTrace
    from krrood.entity_query_language.rdr.rule_acceptance import RuleAcceptance


@dataclass
class CaseContext:
    """
    The data an expert needs to author a rule for one case.
    """

    case_instance: Any
    """
    The concrete case object (e.g. an ``Animal`` instance) to inspect.
    """

    case_variable: CanBehaveLikeAVariable
    """
    The shared EQL variable the rule tree ranges over; conditions are built over it.
    """

    current_conclusion: Any = ...
    """
    What the RDR currently concludes for the case (``...`` if no rule fired).
    """

    target_conclusion: Any = ...
    """
    The known correct conclusion, or absent (sentinel) when the expert must label it.
    """

    trace: Optional[ClassificationTrace] = None
    """
    The classification trace for this case, for visualizing the rule tree (``None`` when
    the RDR is empty / no classification was run).
    """

    conclusion_domain: Optional[ConclusionDomain] = None
    """
    The resolved allowable-value domain of the conclusion attribute, when the expert
    must label the case (``None`` on the conditions-only path, where the conclusion is
    known).
    """

    helpers: List[ConclusionHelper] = field(default_factory=list)
    """
    Optional task-specific helpers consulted while labelling the case, each presenting
    supporting material and/or suggesting a conclusion.

    Empty by default.
    """

    corner_case: Optional[Any] = None
    """
    The corner case of the firing rule, when a rule fired during the classification
    trace.

    ``None`` when no rule fired (first rule or alternative path).
    """
    suggested_condition: Optional[ResolvedCondition] = None
    """
    The full auto-resolved condition (expression + resolver provenance) suggested to the
    expert in HINT mode; ``None`` when no hint is available (AUTOMATIC mode or resolver
    found nothing).
    """

    conclusion_attribute_name: Optional[str] = None
    """
    The attribute of the case the rules conclude on, whose value the case must not give
    away.
    """

    corner_cases: Optional[CornerCaseStore] = None
    """
    The corner case of every rule, or ``None`` when they are unknown.
    """

    rule_acceptance: Optional[RuleAcceptance] = None
    """
    The checks the new rule has to pass, or ``None`` when every rule is accepted.
    """

    def holds_for(self, *, condition: SymbolicExpression, case: Any) -> bool:
        """
        :param condition: A condition over :attr:`case_variable`.
        :param case: This case or another one.
        :return: Whether the condition holds for the case.
        """
        return GuardCondition(original_expression=condition).holds_for(
            shared_variable=self.case_variable, case=case
        )

    def find_own_case_objection(
        self, *, condition: SymbolicExpression
    ) -> Optional[RuleObjection]:
        """
        :param condition: The condition a rule for this case would fire on.
        :return: The reason not to accept the rule that this case or the corner case
            gives, or ``None``.
        """
        if not self.holds_for(condition=condition, case=self.case_instance):
            return MissesNewCase(example=self.case_instance)
        if (
            self.corner_case is not None
            and self.corner_case is not self.case_instance
            and self.holds_for(condition=condition, case=self.corner_case)
        ):
            return HoldsForCornerCase(example=self.corner_case)
        return None

    def find_objection(
        self, *, condition: SymbolicExpression
    ) -> Optional[DataclassException]:
        """
        :param condition: The condition a rule for this case would fire on.
        :return: The reason not to accept the rule, or ``None``.
        """
        if self.rule_acceptance is None:
            return None
        return self.rule_acceptance.find_objection(context=self, condition=condition)

    @property
    def has_target(self) -> bool:
        """:return: True when a ground-truth ``target_conclusion`` was supplied."""
        return self.target_conclusion is not ...

    @property
    def has_current_conclusion(self) -> bool:
        """:return: True when the RDR has concluded a conclusion for the case."""
        return self.current_conclusion is not ...


@dataclass
class AnswerValidator(ABC):
    """
    Validates one answer's value, returning the exception describing why it is
    unacceptable, or ``None``.

    A first-class replacement for a bare ``Callable[[Any], Optional[DataclassException]]``
    so an :attr:`AnswerRequest.validate` is a checkable concept, not any function.
    Concrete subclasses implement :meth:`validate`; :meth:`__call__` forwards to it so a
    validator is still usable as a plain callable.
    """

    def __call__(self, value: Any) -> Optional[DataclassException]:
        """
        :param value: The candidate answer value.
        :return: The exception describing why ``value`` is unacceptable, or ``None``.
        """
        return self.validate(value)

    @abstractmethod
    def validate(self, value: Any) -> Optional[DataclassException]:
        """
        :param value: The candidate answer value.
        :return: The exception describing why ``value`` is unacceptable, or ``None``.
        """
        ...


@dataclass
class AnswerRequest:
    """
    One named answer the expert must place in the namespace, with validation.
    """

    name: AnswerName
    """
    The namespace variable the expert assigns.
    """

    validate: AnswerValidator
    """
    Returns the exception describing why the assigned value is unacceptable, else ``None``.
    """

    example: str
    """A copy-pasteable example shown in the header (e.g. ``conditions = ...``)."""
    required: bool = True
    """
    Whether the session may not complete until a valid value is supplied.
    """

    default: Any = None
    """
    The value the answer name is seeded with in the namespace before the expert edits it
    (e.g. ``...`` to distinguish "left unset" from a deliberate ``None``, or a pre-
    seeded suggestion).
    """


@dataclass
class ExpertInterface(ABC):
    """
    The I/O strategy an :class:`Expert` uses as the interaction interface through which
    answers and questions are communicated.

    Carries the question-and-answer surface only. Model persistence
    (:class:`~krrood.entity_query_language.rdr.serialization.ModelSaver`) and fitting
    progress (:class:`~krrood.entity_query_language.rdr.progress.ProgressReporter`) are
    the RDR's own collaborators.
    """

    def interact(
        self,
        context: CaseContext,
        requests: List[AnswerRequest],
        initial_errors: Optional[List[DataclassException]] = None,
    ) -> Dict[AnswerName, Any]:
        """
        Drive the request loop until every required answer validates.

        Builds a namespace from the case-definition scope plus ``case_instance`` /
        ``case_variable`` and the EQL factories, runs the (subclass-specific) collection
        step, validates, and re-prompts with an error summary on failure. An explicit
        ``exit()`` raises :class:`ExpertAbort`.

        :param initial_errors: Errors from a previous interaction cycle to display on
            the first render (e.g. a post-submission validation failure from the
            caller).
        :return:``{request.name: value}`` for every request, all validated.
        """
        namespace = self._build_namespace(context, requests)

        def validate() -> List[DataclassException]:
            return self._validate(namespace, requests)

        errors: List[DataclassException] = initial_errors or []
        while True:
            header = self._render_header(context, requests, errors)
            self._run(namespace, header, validate)
            if namespace.get(NamespaceName.ABORT_FLAG):
                raise ExpertAbort(missing=self._missing_required(namespace, requests))
            errors = validate()
            if not errors:
                return {r.name: namespace.get(r.name) for r in requests}

    def _build_namespace(
        self, context: CaseContext, requests: List[AnswerRequest]
    ) -> Dict[str, Any]:
        namespace = get_definition_scope(context.case_variable)
        namespace[NamespaceName.CASE_INSTANCE] = context.case_instance
        namespace[NamespaceName.CASE_VARIABLE] = context.case_variable
        namespace[NamespaceName.ABORT_FLAG] = False
        namespace[NamespaceName.EXIT] = _make_exit(namespace)
        for request in requests:
            namespace[request.name] = request.default
        return namespace

    @staticmethod
    def _validate(
        namespace: Dict[str, Any], requests: List[AnswerRequest]
    ) -> List[DataclassException]:
        """
        Run every request's validator against its current namespace value.

        :param namespace: The interaction namespace, keyed by answer name.
        :param requests: The answers to validate.
        :return: The validation failures, one per request whose value failed (each
            exception names its own request via :attr:`~DataclassException.answer_name`).
        """
        errors: List[DataclassException] = []
        for request in requests:
            error = request.validate(namespace.get(request.name))
            if error is not None:
                errors.append(error)
        return errors

    @classmethod
    def _missing_required(
        cls, namespace: Dict[str, Any], requests: List[AnswerRequest]
    ) -> List[AnswerName]:
        """
        :param namespace: The interaction namespace, keyed by answer name.
        :param requests: The answers to check.
        :return: The names of the required requests whose current value still fails
            validation.
        """
        failing_names = {
            error.answer_name for error in cls._validate(namespace, requests)
        }
        return [r.name for r in requests if r.required and r.name in failing_names]

    def _render_header(
        self,
        context: CaseContext,
        requests: List[AnswerRequest],
        errors: List[DataclassException],
    ) -> str:
        """
        Plain-text header.

        Interactive subclasses may override with richer rendering.
        :param context: The case being labelled.
        :param requests: The answers the expert must supply.
        :param errors: Validation errors from the previous cycle.
        :return: The rendered header text.
        """
        lines: List[str] = []
        lines.append(f"  {NamespaceName.CASE_INSTANCE}: {context.case_instance!r}")
        lines.append(f"  current: {context.current_conclusion!r}")
        if context.has_target:
            lines.append(f"  target:  {context.target_conclusion!r}")
        for request in requests:
            lines.append(f"  set `{request.name}`   e.g.  {request.example}")
        lines.append(
            "EQL RDR — supply the answer(s) above, then press Ctrl-D to submit "
            f"(call {NamespaceName.EXIT}() to cancel):"
        )
        for error in errors:
            lines.append(f"[error] {error.answer_name}: {error}")
        return "\n".join(lines)

    @abstractmethod
    def _run(
        self,
        namespace: Dict[str, Any],
        header: str,
        validate: Callable[[], List[DataclassException]],
    ) -> None:
        """
        Present ``header`` and let the expert populate the answer names in
        ``namespace``.

        Implementations must leave the expert's assignments (and any ``exit()`` flag)
        visible in ``namespace`` when they return. ``validate`` re-runs the request
        validators against the current namespace and is available to interfaces that
        want to enforce the post-condition before returning (e.g. veto a premature shell
        exit).

        :param namespace: The interaction namespace to populate with answers.
        :param header: The rendered header text to present to the expert.
        :param validate: Re-runs the request validators against ``namespace``.
        :return: None; assignments are communicated back via ``namespace``.
        """
        ...


@dataclass
class FunctionInterface(ExpertInterface):
    """
    A non-interactive interface that delegates to a plain ``(context, requests) ->
    dict``.

    Useful for programmatic experts and as a test double: the supplied function returns the
    answers, which are written into the namespace and then validated by the normal loop.
    """

    answer_function: Callable[[CaseContext, List[AnswerRequest]], Dict[AnswerName, Any]]
    """
    Returns ``{name: value}`` for the requested answers.

    ``None`` values re-prompt (which, for a deterministic function, would loop) — return
    :func:`abort` semantics by raising :class:`ExpertAbort` instead.
    """

    _context: Optional[CaseContext] = field(init=False, default=None)
    """
    The context of the in-flight :meth:`interact` call, threaded to :meth:`_run`.
    """

    _requests: List[AnswerRequest] = field(init=False, default_factory=list)
    """
    The requests of the in-flight :meth:`interact` call, threaded to :meth:`_run`.
    """

    def interact(
        self,
        context: CaseContext,
        requests: List[AnswerRequest],
        initial_errors: Optional[List[DataclassException]] = None,
    ) -> Dict[AnswerName, Any]:
        self._context = context
        self._requests = requests
        return super().interact(context, requests, initial_errors=initial_errors)

    def _run(
        self,
        namespace: Dict[str, Any],
        header: str,
        validate: Callable[[], List[DataclassException]],
    ) -> None:
        answers = self.answer_function(self._context, self._requests)
        namespace.update(answers)


def _make_exit(namespace: Dict[str, Any]) -> Callable[[], None]:
    def exit() -> None:
        namespace[NamespaceName.ABORT_FLAG] = True

    return exit
