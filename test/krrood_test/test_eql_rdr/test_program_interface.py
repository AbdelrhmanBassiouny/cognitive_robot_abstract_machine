"""
A program answering for the expert: what it is shown, what it is told about a wrong
answer and when the dialogue ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.entity_query_language.rdr.condition_resolver import (
    ConditionResolver,
    ResolutionMode,
    ResolvedCondition,
)
from krrood.entity_query_language.rdr.dialogue import (
    Accepted,
    CaseLookUp,
    CaseShown,
    ConclusionReply,
    ConditionReply,
    Dialogue,
    DialogueLog,
    DialogueOutcome,
    DoesNotKnowReply,
    MatchingCase,
    MatchingCasesLookUp,
    MatchingCasesShown,
    Rejected,
    Reply,
    RulesLookUp,
    RulesShown,
    UnreadableReply,
)
from krrood.entity_query_language.rdr.exceptions import (
    ChangesRecordedConclusion,
    HoldsForCornerCase,
    MissesNewCase,
    NoConclusionProvided,
    NoConditionsProvided,
    NoLookUpsLeft,
    ReplyDoesNotFit,
    ReplyNotReadable,
    UnknownAttribute,
    UnknownCaseNumber,
    UnknownConclusion,
)
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.interface import AnswerRequest, CaseContext
from krrood.entity_query_language.rdr.program_interface import (
    DialogueSession,
    ProgramInterface,
)
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
from krrood.entity_query_language.rdr.serialization import FileModelSaver
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR

from .grasp_report import Ending, GraspReport, Remedy

# %% a program that says what it was told to say


@dataclass(kw_only=True)
class ScriptedProgram(ProgramInterface):
    """
    Gives prepared replies one after the other.
    """

    withheld_attribute_names: list[str] = field(default_factory=lambda: ["true_cause"])
    """
    The hidden cause, which no reply may use.
    """

    replies: list[Reply]
    """
    The replies still to give, the next one first.
    """

    def reply_to(self, *, dialogue: Dialogue) -> Reply:
        return self.replies.pop(0)


def condition(text: str) -> ConditionReply:
    """
    :param text: A condition.
    :return: The reply that gives it.
    """
    return ConditionReply(condition=text, reason="because")


# %% cases


@pytest.fixture
def slipped() -> GraspReport:
    """
    The case the first rule is written for.
    """
    return GraspReport(
        ending=Ending.SLIPPED,
        opening=4.0,
        tries=0,
        object_name="cup",
        was_dark=False,
        load=0.5,
        true_cause="wet",
    )


@pytest.fixture
def slipped_in_the_dark(slipped) -> GraspReport:
    """
    A case the first rule gets right.
    """
    return GraspReport(
        ending=Ending.SLIPPED,
        opening=3.0,
        tries=1,
        object_name="cup",
        was_dark=True,
        load=0.25,
        true_cause="wet",
    )


@pytest.fixture
def slipped_open(slipped) -> GraspReport:
    """
    A case the first rule gets wrong.
    """
    return GraspReport(
        ending=Ending.SLIPPED,
        opening=9.0,
        tries=2,
        object_name="cup",
        was_dark=True,
        true_cause="tilted",
    )


@pytest.fixture
def rdr(slipped, slipped_in_the_dark) -> EQLSingleClassRDR:
    """
    Rules with one rule and two recorded cases.
    """
    rdr = EQLSingleClassRDR(GraspReport, "remedy", recorded_cases=RecordedCases())
    program = ScriptedProgram(
        replies=[condition("case_variable.ending == Ending.SLIPPED")]
    )
    rdr.fit_case(slipped, Remedy.SQUEEZE, Expert(interface=program))
    rdr.fit_case(slipped_in_the_dark, Remedy.SQUEEZE)
    return rdr


def ask(
    *, rdr: EQLSingleClassRDR, case: GraspReport, program: ScriptedProgram
) -> Dialogue:
    """
    Have a program correct the rules for a case that needs a closer look.

    :param rdr: The rules.
    :param case: The case they get wrong.
    :param program: Answers for the expert.
    :return: The dialogue.
    """
    rdr.fit_case(case, Remedy.LOOK_AGAIN, Expert(interface=program))
    [dialogue] = program.dialogues
    return dialogue


# %% the question


def test_the_question_describes_the_case_and_the_rule_that_fired(
    rdr, slipped, slipped_open
):
    program = ScriptedProgram(replies=[condition("case_variable.opening > 5")])
    question = ask(rdr=rdr, case=slipped_open, program=program).question

    assert question.answer_name is AnswerName.CONDITIONS
    assert question.case.number is None
    assert question.case.values == {
        "ending": "Ending.SLIPPED",
        "opening": "9.0",
        "tries": "2",
        "object_name": "'cup'",
        "was_dark": "True",
        "load": "None",
        "warned": "None",
    }
    assert question.current_conclusion == "Remedy.SQUEEZE"
    assert question.wanted_conclusion == "Remedy.LOOK_AGAIN"
    assert question.fired_rule.condition == "case_variable.ending == Ending.SLIPPED"
    assert question.fired_rule.conclusion == "Remedy.SQUEEZE"
    assert question.fired_rule.corner_case.number == 1
    assert question.differing_attribute_names == [
        "opening",
        "tries",
        "was_dark",
        "load",
    ]
    assert question.conclusion_attribute.allowed_values == [
        "Remedy.LOOK_AGAIN",
        "Remedy.SQUEEZE",
        "Remedy.SLOW_DOWN",
    ]


def test_hidden_attributes_appear_nowhere_in_a_dialogue(rdr, slipped_open, tmp_path):
    log = DialogueLog(path=tmp_path / "dialogues.jsonl")
    program = ScriptedProgram(
        log=log,
        replies=[
            RulesLookUp(),
            CaseLookUp(number=1),
            MatchingCasesLookUp(condition="case_variable.was_dark"),
            condition("case_variable.tries > 0"),
            condition("case_variable.opening < 5"),
            condition("case_variable.opening > 5"),
        ],
    )
    ask(rdr=rdr, case=slipped_open, program=program)
    text = log.path.read_text()
    for hidden in ["true_cause", "wet", "tilted"]:
        assert hidden not in text


# %% rejected answers


@pytest.mark.parametrize(
    "text, error_type",
    [
        ("case_variable.opening < 5", MissesNewCase),
        ("case_variable.ending == Ending.SLIPPED", HoldsForCornerCase),
        ("case_variable.was_dark", ChangesRecordedConclusion),
    ],
)
def test_a_harmful_rule_is_rejected_with_an_example(
    rdr, slipped, slipped_in_the_dark, slipped_open, text, error_type
):
    program = ScriptedProgram(
        replies=[condition(text), condition("case_variable.opening > 5")]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)

    example = {
        MissesNewCase: slipped_open,
        HoldsForCornerCase: slipped,
        ChangesRecordedConclusion: slipped_in_the_dark,
    }[error_type]
    rejection = dialogue.exchanges[0].response
    arguments = {"case_number": 2} if error_type is ChangesRecordedConclusion else {}
    assert rejection.reason == error_type(example=example, **arguments).error_message()
    assert rejection.example.values["opening"] == repr(example.opening)
    assert isinstance(dialogue.exchanges[1].response, Accepted)
    assert rdr.recorded_cases.find_changed(rdr=rdr) == []


def test_an_answer_outside_the_language_is_rejected_with_the_reason(rdr, slipped_open):
    program = ScriptedProgram(
        replies=[
            condition("case_variable.true_cause == 'tilted'"),
            UnreadableReply(text="hm", problem="no form"),
            ConclusionReply(conclusion="Remedy.SQUEEZE", reason=""),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)
    known_names = [
        attribute.attribute_name for attribute in dialogue.question.attributes
    ]
    assert [exchange.response.reason for exchange in dialogue.exchanges[:3]] == [
        UnknownAttribute(
            attribute_name="true_cause", known_names=known_names
        ).error_message(),
        ReplyNotReadable(problem="no form").error_message(),
        ReplyDoesNotFit(answer_name=AnswerName.CONDITIONS).error_message(),
    ]


# %% looking things up


def test_a_draft_shows_which_cases_it_holds_for(rdr, slipped_open):
    program = ScriptedProgram(
        replies=[
            MatchingCasesLookUp(condition="case_variable.was_dark"),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)
    assert dialogue.exchanges[0].response == MatchingCasesShown(
        holds_for_new_case=True,
        holds_for_corner_case=False,
        cases=[MatchingCase(number=2, conclusion="Remedy.SQUEEZE", would_change=True)],
        number_of_recorded_cases=2,
    )


def test_a_recorded_case_and_the_rules_can_be_shown(rdr, slipped_open):
    program = ScriptedProgram(
        replies=[
            CaseLookUp(number=2),
            RulesLookUp(),
            CaseLookUp(number=9),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)
    shown_case, shown_rules, refused = [
        exchange.response for exchange in dialogue.exchanges[:3]
    ]
    assert isinstance(shown_case, CaseShown)
    assert (shown_case.case.number, shown_case.case.conclusion) == (2, "Remedy.SQUEEZE")
    assert shown_rules == RulesShown(rules=[dialogue.question.fired_rule])
    assert isinstance(refused, Rejected)
    assert (
        refused.reason
        == UnknownCaseNumber(number=9, known_numbers=[1, 2]).error_message()
    )


def test_a_draft_shows_whether_it_holds_for_the_corner_case(rdr, slipped_open):
    program = ScriptedProgram(
        replies=[
            MatchingCasesLookUp(condition="case_variable.opening > 2"),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)
    assert dialogue.exchanges[0].response.holds_for_corner_case is True


# %% the end of a dialogue


def test_wrong_answers_end_the_dialogue_when_the_tries_are_used_up(rdr, slipped_open):
    program = ScriptedProgram(
        number_of_tries=3, replies=[condition("case_variable.opening < 5")] * 5
    )
    with pytest.raises(NoConditionsProvided):
        rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, Expert(interface=program))
    assert len(program.dialogues[0].exchanges) == program.number_of_tries
    assert program.dialogues[0].outcome is DialogueOutcome.TRIES_USED_UP
    assert rdr.classify(slipped_open) is Remedy.SQUEEZE
    assert len(rdr.recorded_cases.entries) == 2


def test_look_ups_without_end_use_up_the_tries(rdr, slipped_open):
    program = ScriptedProgram(
        number_of_tries=2, number_of_look_ups=3, replies=[RulesLookUp()] * 9
    )
    with pytest.raises(NoConditionsProvided):
        rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, Expert(interface=program))
    responses = [exchange.response for exchange in program.dialogues[0].exchanges]
    assert [type(response) for response in responses] == [RulesShown] * 3 + [
        Rejected
    ] * 2
    assert responses[-1].reason == NoLookUpsLeft(limit=3).error_message()


def test_a_program_may_say_that_it_does_not_know(rdr, slipped_open):
    program = ScriptedProgram(replies=[DoesNotKnowReply(reason="they look the same")])
    with pytest.raises(NoConditionsProvided):
        rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, Expert(interface=program))
    assert program.dialogues[0].outcome is DialogueOutcome.DOES_NOT_KNOW


def test_every_dialogue_is_written_and_read_again(rdr, slipped_open, tmp_path):
    program = ScriptedProgram(
        log=DialogueLog(path=tmp_path / "dialogues.jsonl"),
        number_of_tries=1,
        replies=[
            MatchingCasesLookUp(condition="case_variable.was_dark"),
            RulesLookUp(),
            condition("case_variable.was_dark"),
            condition("case_variable.opening > 5"),
        ],
    )
    expert = Expert(interface=program)
    with pytest.raises(NoConditionsProvided):
        rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, expert)
    rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, expert)
    assert len(program.dialogues) == 2
    assert program.log.read() == program.dialogues


# %% labelling


def test_a_program_can_give_the_conclusion_first(rdr, slipped_open):
    program = ScriptedProgram(
        replies=[
            ConclusionReply(conclusion="Remedy.HOPE", reason=""),
            ConclusionReply(conclusion="Remedy.LOOK_AGAIN", reason=""),
            condition("case_variable.opening > 5"),
        ]
    )
    conclusion = rdr.fit_case(slipped_open, expert=Expert(interface=program))
    assert conclusion is Remedy.LOOK_AGAIN
    assert rdr.classify(slipped_open) is Remedy.LOOK_AGAIN
    first, second = program.dialogues
    assert first.question.wanted_conclusion is None
    assert second.question.wanted_conclusion == "Remedy.LOOK_AGAIN"
    assert (
        first.exchanges[0].response.reason
        == UnknownConclusion(
            conclusion="Remedy.HOPE",
            known_conclusions=first.question.conclusion_attribute.allowed_values,
        ).error_message()
    )


def test_a_program_may_not_know_the_conclusion(rdr, slipped_open):
    program = ScriptedProgram(replies=[DoesNotKnowReply(reason="unclear")])
    with pytest.raises(NoConclusionProvided):
        rdr.fit_case(slipped_open, expert=Expert(interface=program))
    assert rdr.classify(slipped_open) is Remedy.SQUEEZE


# %% correcting an earlier conclusion


def test_the_conclusion_of_a_recorded_case_can_be_corrected(rdr, slipped_in_the_dark):
    program = ScriptedProgram(replies=[condition("case_variable.was_dark")])
    ask(rdr=rdr, case=slipped_in_the_dark, program=program)
    assert rdr.classify(slipped_in_the_dark) is Remedy.LOOK_AGAIN
    assert rdr.recorded_cases.find(number=2).conclusion is Remedy.LOOK_AGAIN


# %% nothing is accepted unchecked and nothing said is lost


@pytest.mark.parametrize(
    "text",
    [
        "case_variable.load + 1 == None",
        "case_variable.tries > 1" + "0" * 400,
        "not " * 490 + "case_variable.was_dark",
    ],
    ids=["missing calculation", "huge number", "deep nesting"],
)
def test_a_hostile_condition_is_rejected_and_stored(rdr, slipped_open, text):
    program = ScriptedProgram(
        replies=[
            MatchingCasesLookUp(condition=text),
            condition(text),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=program)
    assert [type(exchange.response) for exchange in dialogue.exchanges] == [
        Rejected,
        Rejected,
        Accepted,
    ]


@dataclass(kw_only=True)
class BreakingInterface(ScriptedProgram):
    """
    Has an error of its own while it judges a reply.
    """

    def _open_session(self, *, request: AnswerRequest) -> DialogueSession:
        session = super()._open_session(request=request)
        session.request = AnswerRequest(
            name=request.name, validate=lambda answer: 1 / 0, example=""
        )
        return session


def test_the_last_reply_is_stored_when_the_program_breaks(rdr, slipped_open, tmp_path):
    reply = condition("case_variable.opening > 5")
    program = BreakingInterface(
        log=DialogueLog(path=tmp_path / "dialogues.jsonl"), replies=[reply]
    )
    with pytest.raises(ZeroDivisionError):
        rdr.fit_case(slipped_open, Remedy.LOOK_AGAIN, Expert(interface=program))
    [dialogue] = program.log.read()
    assert (dialogue.outcome, dialogue.unanswered_reply) == (
        DialogueOutcome.UNFINISHED,
        reply,
    )


@pytest.mark.parametrize(
    "text, error_type",
    [
        ("case_variable.opening < 5", MissesNewCase),
        ("case_variable.ending == Ending.SLIPPED", HoldsForCornerCase),
    ],
)
def test_new_case_and_corner_case_are_checked_without_recorded_cases(
    slipped, slipped_open, text, error_type
):
    rdr = EQLSingleClassRDR(GraspReport, "remedy")
    first = ScriptedProgram(
        replies=[
            condition("case_variable.tries == 99"),
            condition("case_variable.ending == Ending.SLIPPED"),
        ]
    )
    rdr.fit_case(slipped, Remedy.SQUEEZE, Expert(interface=first))
    assert (
        first.dialogues[0].exchanges[0].response.reason
        == MissesNewCase(example=slipped).error_message()
    )
    second = ScriptedProgram(
        replies=[condition(text), condition("case_variable.opening > 5")]
    )
    dialogue = ask(rdr=rdr, case=slipped_open, program=second)
    assert (
        dialogue.exchanges[0].response.reason
        == error_type(example=slipped_open).error_message()
    )


def test_saved_rules_keep_their_recorded_cases(
    rdr, slipped, slipped_in_the_dark, slipped_open, tmp_path
):
    path = str(tmp_path / "rules.py")
    rdr.model_saver = FileModelSaver(path=path)
    rdr.fit_case(slipped, rdr.classify(slipped))
    loaded = EQLSingleClassRDR.load(path=path)
    assert loaded.recorded_cases == rdr.recorded_cases
    program = ScriptedProgram(
        replies=[
            condition("case_variable.was_dark"),
            condition("case_variable.opening > 5"),
        ]
    )
    dialogue = ask(rdr=loaded, case=slipped_open, program=program)
    assert dialogue.question.fired_rule.corner_case.number == 1
    assert (
        dialogue.exchanges[0].response.reason
        == ChangesRecordedConclusion(
            example=slipped_in_the_dark, case_number=2
        ).error_message()
    )


def test_rules_without_recorded_cases_are_loaded_without_them(slipped, tmp_path):
    rdr = EQLSingleClassRDR(GraspReport, "remedy")
    program = ScriptedProgram(
        replies=[condition("case_variable.ending == Ending.SLIPPED")]
    )
    rdr.fit_case(slipped, Remedy.SQUEEZE, Expert(interface=program))
    path = str(tmp_path / "rules.py")
    FileModelSaver(path=path).save(rdr)
    assert EQLSingleClassRDR.load(path=path).recorded_cases is None


@dataclass(kw_only=True)
class CarelessResolver(ConditionResolver):
    """
    Always finds a condition that also holds for the corner case.
    """

    def _resolve_against_corner_case(
        self, rdr: EQLSingleClassRDR, context: CaseContext
    ) -> ResolvedCondition | None:
        return ResolvedCondition(
            expression=rdr.case_variable.opening > 1, resolver_type=type(self)
        )


def test_a_harmful_rule_found_by_a_program_is_left_to_the_expert(rdr, slipped_open):
    rdr.condition_resolver = CarelessResolver()
    rdr.resolution_mode = ResolutionMode.AUTOMATIC
    program = ScriptedProgram(replies=[condition("case_variable.opening > 5")])
    ask(rdr=rdr, case=slipped_open, program=program)
    assert rdr.recorded_cases.find_changed(rdr=rdr) == []
    assert rdr.classify(slipped_open) is Remedy.LOOK_AGAIN
