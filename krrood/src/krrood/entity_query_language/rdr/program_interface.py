"""
The interface through which a program, and not a person at a shell, answers for the
expert.

The program gets a :class:`~krrood.entity_query_language.rdr.dialogue.Dialogue` and gives
the next reply. Its conditions are text, which is read by
:class:`~krrood.entity_query_language.rdr.condition_language.ConditionParser` and never
run.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from typing_extensions import Any, Callable

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.entity_query_language.rdr.conclusion_domain import ConclusionDomain
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
    ConditionWriter,
)
from krrood.entity_query_language.rdr.dialogue import (
    Accepted,
    AttributeDescription,
    CaseDescription,
    CaseLookUp,
    CaseShown,
    ConclusionReply,
    ConditionReply,
    Dialogue,
    DialogueLog,
    DialogueOutcome,
    DoesNotKnowReply,
    LookUpReply,
    MatchingCase,
    MatchingCasesLookUp,
    MatchingCasesShown,
    Question,
    Rejected,
    Reply,
    Response,
    RuleDescription,
    RulesLookUp,
    RulesShown,
    UnreadableReply,
)
from krrood.entity_query_language.rdr.exceptions import (
    ConditionLanguageError,
    DoesNotKnow,
    NoLookUpsLeft,
    ReplyDoesNotFit,
    ReplyNotReadable,
    RuleObjection,
    TriesUsedUp,
    UnknownCaseNumber,
    UnknownConclusion,
)
from krrood.entity_query_language.rdr.interface import (
    AnswerRequest,
    CaseContext,
    ExpertInterface,
)
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
from krrood.entity_query_language.rdr.rule_tree_view import RuleView, walk_rules
from krrood.entity_query_language.verbalization.fragments.source_reference import (
    SourceReference,
)
from krrood.entity_query_language.verbalization.pipeline import VerbalizationPipeline
from krrood.entity_query_language.verbalization.rendering.source_documentation import (
    attribute_documentation,
)
from krrood.exceptions import DataclassException

# %% putting a situation into words


@dataclass(kw_only=True)
class CaseContextDescriber:
    """
    Puts what is known about a case into the plain data of a dialogue, leaving out what
    must stay hidden.
    """

    context: CaseContext
    """
    What is known about the case.
    """

    vocabulary: CaseVocabulary
    """
    The attributes that may be shown.
    """

    @property
    def writer(self) -> ConditionWriter:
        """
        Writes the conditions and values that are shown.
        """
        return ConditionWriter(case_variable=self.context.case_variable)

    @property
    def recorded_cases(self) -> RecordedCases:
        """
        The cases that can be shown.
        """
        if self.context.rule_acceptance is None:
            return RecordedCases()
        return self.context.rule_acceptance.recorded_cases

    @property
    def rules(self) -> list[RuleView]:
        """
        The rules in the order they are asked.
        """
        if self.context.trace is None:
            return []
        return walk_rules(self.context.trace.rule_tree_root)

    @property
    def fired_rule(self) -> RuleView | None:
        """
        The rule that gives the current conclusion.
        """
        for rule in self.rules:
            if rule.condition is self.context.trace.firing_anchor:
                return rule
        return None

    def describe_question(
        self,
        *,
        answer_name: AnswerName,
        earlier_errors: list[DataclassException],
        number_of_tries: int,
        number_of_look_ups: int,
    ) -> Question:
        """
        :param answer_name: What is asked for.
        :param earlier_errors: What was wrong with earlier answers about the same case.
        :param number_of_tries: How many answers may be given.
        :param number_of_look_ups: How many times something may be looked up.
        :return: The question.
        """
        fired_rule = self.fired_rule
        return Question(
            answer_name=answer_name,
            case=self.describe_case(case=self.context.case_instance),
            attributes=[
                self.describe_attribute(
                    attribute_name=attribute.attribute_name,
                    domain=attribute.domain,
                    meaning=attribute.meaning,
                )
                for attribute in self.vocabulary.attributes
            ],
            conclusion_attribute=self.describe_attribute(
                attribute_name=self.context.conclusion_attribute_name,
                domain=self.context.conclusion_domain,
                meaning=attribute_documentation(
                    source_reference=SourceReference(
                        owner_type=self.context.case_variable._type_,
                        attribute=self.context.conclusion_attribute_name,
                    )
                ),
            ),
            current_conclusion=self.describe_conclusion(
                conclusion=self.context.current_conclusion
            ),
            wanted_conclusion=self.describe_conclusion(
                conclusion=self.context.target_conclusion
            ),
            fired_rule=(
                self.describe_rule(rule=fired_rule) if fired_rule is not None else None
            ),
            differing_attribute_names=self.find_differing_attribute_names(),
            earlier_problems=[
                self.describe_problem(error=error) for error in earlier_errors
            ],
            number_of_tries=number_of_tries,
            number_of_look_ups=number_of_look_ups,
        )

    def describe_attribute(
        self, *, attribute_name: str, domain: ConclusionDomain, meaning: str | None
    ) -> AttributeDescription:
        """
        :param attribute_name: The name of an attribute.
        :param domain: The values it can take.
        :param meaning: What it tells about a case.
        :return: Its description.
        """
        return AttributeDescription(
            attribute_name=attribute_name,
            type_name=" or ".join(type_.__name__ for type_ in domain.expected_types),
            allowed_values=[
                self.writer.write_value(value=member) for member in domain.members
            ],
            may_be_missing=domain.allows_none,
            meaning=meaning,
        )

    def describe_case(self, *, case: Any) -> CaseDescription:
        """
        :param case: A case.
        :return: What may be shown of it, with its conclusion when it is recorded.
        """
        entry = next(
            (entry for entry in self.recorded_cases.entries if entry.case is case),
            None,
        )
        return CaseDescription(
            number=entry.number if entry is not None else None,
            values={
                attribute_name: self.writer.write_value(
                    value=getattr(case, attribute_name)
                )
                for attribute_name in self.vocabulary.attribute_names
            },
            conclusion=(
                self.writer.write_value(value=entry.conclusion)
                if entry is not None
                else None
            ),
        )

    def describe_conclusion(self, *, conclusion: Any) -> str | None:
        """
        :param conclusion: A conclusion, or ``...`` when there is none.
        :return: The conclusion as text.
        """
        if conclusion is ...:
            return None
        return self.writer.write_value(value=conclusion)

    def describe_rule(self, *, rule: RuleView) -> RuleDescription:
        """
        :param rule: A rule.
        :return: Its description.
        """
        corner_case = self.context.corner_cases.get_corner_case_for_node(
            rule.condition._id_
        )
        return RuleDescription(
            kind=rule.kind,
            depth=rule.depth,
            condition=self.writer.write_condition(condition=rule.condition),
            condition_in_words=VerbalizationPipeline.plain().verbalize(
                expression=rule.condition
            ),
            conclusion=self.writer.write_value(
                value=rule.conclusions[0].unwrapped_value
            ),
            corner_case=(
                self.describe_case(case=corner_case)
                if corner_case is not None
                else None
            ),
        )

    def describe_problem(self, *, error: DataclassException) -> Rejected:
        """
        :param error: What is wrong with a reply.
        :return: Its description, with the case that shows it when there is one.
        """
        return Rejected(
            reason=error.error_message(),
            suggestion=error.suggest_correction(),
            example=(
                self.describe_case(case=error.example)
                if isinstance(error, RuleObjection)
                else None
            ),
        )

    def find_differing_attribute_names(self) -> list[str]:
        """
        :return: The attributes that tell the case from the corner case of the rule that
            fired.
        """
        if self.context.corner_case is None:
            return []
        return [
            attribute_name
            for attribute_name in self.vocabulary.attribute_names
            if getattr(self.context.case_instance, attribute_name)
            != getattr(self.context.corner_case, attribute_name)
        ]


# %% holding a dialogue


@dataclass(kw_only=True)
class DialogueSession:
    """
    Answers the replies of a program to one question.
    """

    describer: CaseContextDescriber
    """
    Describes the case in question.
    """

    request: AnswerRequest
    """
    The answer the question asks for.
    """

    dialogue: Dialogue
    """
    What was said so far.
    """

    accepted_answer: Any = field(init=False, default=...)
    """
    The answer once one was accepted, and ``...`` before.
    """

    @property
    def context(self) -> CaseContext:
        """
        What is known about the case in question.
        """
        return self.describer.context

    @property
    def parser(self) -> ConditionParser:
        """
        Reads the conditions of the program.
        """
        return ConditionParser(
            case_variable=self.context.case_variable,
            vocabulary=self.describer.vocabulary,
        )

    def respond(self, *, reply: Reply) -> Response:
        """
        :param reply: What the program said.
        :return: What it is told, which is :class:`Accepted` once the question is answered.
        """
        try:
            return self._respond_when_usable(reply=reply)
        except (ConditionLanguageError, UnknownCaseNumber, UnknownConclusion) as error:
            return self.describer.describe_problem(error=error)

    def _respond_when_usable(self, *, reply: Reply) -> Response:
        """
        :param reply: What the program said.
        :return: What it is told.
        :raises DataclassException: When a condition, a case number or a conclusion in it
            is not usable.
        """
        match reply:
            case LookUpReply() if self.dialogue.look_ups_left == 0:
                return self.describer.describe_problem(
                    error=NoLookUpsLeft(limit=self.dialogue.question.number_of_look_ups)
                )
            case MatchingCasesLookUp(condition=text):
                return self._show_matching_cases(condition=self.parser.parse(text=text))
            case CaseLookUp(number=number):
                entry = self.describer.recorded_cases.find(number=number)
                return CaseShown(case=self.describer.describe_case(case=entry.case))
            case RulesLookUp():
                return RulesShown(
                    rules=[
                        self.describer.describe_rule(rule=rule)
                        for rule in self.describer.rules
                    ]
                )
            case ConditionReply(condition=text) if (
                self.request.name is AnswerName.CONDITIONS
            ):
                return self._judge(answer=self.parser.parse(text=text))
            case ConclusionReply(conclusion=text) if (
                self.request.name is AnswerName.CONCLUSION
            ):
                return self._judge(answer=self._read_conclusion(text=text))
            case UnreadableReply(problem=problem):
                return self.describer.describe_problem(
                    error=ReplyNotReadable(problem=problem)
                )
            case _:
                return self.describer.describe_problem(
                    error=ReplyDoesNotFit(answer_name=self.request.name)
                )

    def _judge(self, *, answer: Any) -> Response:
        """
        :param answer: A readable answer.
        :return: Whether it is accepted, and why not.
        """
        error = self.request.validate(answer)
        if error is None and self.request.name is AnswerName.CONDITIONS:
            error = self.context.find_own_case_objection(condition=answer)
        if error is not None:
            return self.describer.describe_problem(error=error)
        self.accepted_answer = answer
        return Accepted()

    def _show_matching_cases(
        self, *, condition: SymbolicExpression
    ) -> MatchingCasesShown:
        """
        :param condition: A draft of a condition.
        :return: The cases it holds for.
        """
        holds_for = self.context.holds_for
        corner_case = self.context.corner_case
        entries = self.describer.recorded_cases.entries
        return MatchingCasesShown(
            holds_for_new_case=holds_for(
                condition=condition, case=self.context.case_instance
            ),
            holds_for_corner_case=(
                holds_for(condition=condition, case=corner_case)
                if corner_case is not None
                else None
            ),
            cases=[
                MatchingCase(
                    number=entry.number,
                    conclusion=self.describer.writer.write_value(
                        value=entry.conclusion
                    ),
                    would_change=self.context.rule_acceptance.changes_conclusion(
                        context=self.context, condition=condition, entry=entry
                    ),
                )
                for entry in entries
                if holds_for(condition=condition, case=entry.case)
            ],
            number_of_recorded_cases=len(entries),
        )

    def _read_conclusion(self, *, text: str) -> Any:
        """
        :param text: A conclusion as the question writes it.
        :return: The conclusion.
        :raises UnknownConclusion: When the question does not list it.
        """
        conclusions = {
            self.describer.writer.write_value(value=member): member
            for member in self.context.conclusion_domain.members
        }
        if text not in conclusions:
            raise UnknownConclusion(
                conclusion=text, known_conclusions=list(conclusions)
            )
        return conclusions[text]


# %% the interface


@dataclass(kw_only=True)
class ProgramInterface(ExpertInterface, ABC):
    """
    Lets a program answer for the expert, within a limited number of tries.

    Subclasses implement :meth:`reply_to`.
    """

    withheld_attribute_names: list[str]
    """
    The attributes of a case the program must neither see nor use, besides the one the
    rules conclude on.
    """

    number_of_tries: int = 4
    """
    How many answers the program may give to one question.
    """

    number_of_look_ups: int = 6
    """
    How many times the program may look something up for one question.
    """

    log: DialogueLog | None = None
    """
    Where every dialogue is written when it ends, or ``None`` to keep them only in
    :attr:`dialogues`.
    """

    dialogues: list[Dialogue] = field(init=False, default_factory=list)
    """
    Every dialogue held so far, oldest first.
    """

    _context: CaseContext | None = field(init=False, default=None)
    """
    The case the present call of :meth:`interact` is about.
    """

    _requests: list[AnswerRequest] = field(init=False, default_factory=list)
    """
    The answers the present call of :meth:`interact` asks for.
    """

    _earlier_errors: list[DataclassException] = field(init=False, default_factory=list)
    """
    What was wrong with the answers before the present call of :meth:`interact`.
    """

    @abstractmethod
    def reply_to(self, *, dialogue: Dialogue) -> Reply:
        """
        :param dialogue: The question and everything that was said about it.
        :return: What the program says next.
        """

    def interact(
        self,
        context: CaseContext,
        requests: list[AnswerRequest],
        initial_errors: list[DataclassException] | None = None,
    ) -> dict[AnswerName, Any]:
        """
        Like :meth:`ExpertInterface.interact`, but ends after a limited number of
        replies.

        :raises DoesNotKnow: When the program says that it does not know the answer.
        :raises TriesUsedUp: When no answer was acceptable within the allowed tries.
        """
        self._context = context
        self._requests = requests
        self._earlier_errors = initial_errors or []
        return super().interact(context, requests, initial_errors=initial_errors)

    def _run(
        self,
        namespace: dict[str, Any],
        header: str,
        validate: Callable[[], list[DataclassException]],
    ) -> None:
        for request in self._requests:
            namespace[request.name] = self._ask(request=request)

    def _ask(self, *, request: AnswerRequest) -> Any:
        """
        Hold the dialogue about one answer.

        :param request: The answer to ask for.
        :return: The accepted answer.
        :raises DoesNotKnow: When the program says that it does not know the answer.
        :raises TriesUsedUp: When no answer was acceptable within the allowed tries.
        """
        session = self._open_session(request=request)
        dialogue = session.dialogue
        self.dialogues.append(dialogue)
        try:
            while dialogue.tries_left > 0:
                reply = self.reply_to(dialogue=dialogue)
                dialogue.unanswered_reply = reply
                if isinstance(reply, DoesNotKnowReply):
                    dialogue.answer_reply(response=Accepted())
                    dialogue.outcome = DialogueOutcome.DOES_NOT_KNOW
                    raise DoesNotKnow(missing=[request.name], reason=reply.reason)
                response = session.respond(reply=reply)
                dialogue.answer_reply(response=response)
                if isinstance(response, Accepted):
                    dialogue.outcome = DialogueOutcome.ACCEPTED
                    return session.accepted_answer
            dialogue.outcome = DialogueOutcome.TRIES_USED_UP
            raise TriesUsedUp(missing=[request.name], limit=self.number_of_tries)
        finally:
            if self.log is not None:
                self.log.append(dialogue=dialogue)

    def _open_session(self, *, request: AnswerRequest) -> DialogueSession:
        """
        :param request: The answer to ask for.
        :return: A dialogue in which nothing was said yet.
        """
        describer = CaseContextDescriber(
            context=self._context,
            vocabulary=CaseVocabulary.from_case_type(
                case_type=self._context.case_variable._type_,
                withheld_attribute_names=[
                    *self.withheld_attribute_names,
                    self._context.conclusion_attribute_name,
                ],
            ),
        )
        return DialogueSession(
            describer=describer,
            request=request,
            dialogue=Dialogue(
                question=describer.describe_question(
                    answer_name=request.name,
                    earlier_errors=self._earlier_errors,
                    number_of_tries=self.number_of_tries,
                    number_of_look_ups=self.number_of_look_ups,
                )
            ),
        )
