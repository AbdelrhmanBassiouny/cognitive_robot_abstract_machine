"""
A program answering for the expert: what it is shown, what it is told about a wrong
answer and when the dialogue ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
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
from krrood.entity_query_language.rdr.program_interface import ProgramInterface
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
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
