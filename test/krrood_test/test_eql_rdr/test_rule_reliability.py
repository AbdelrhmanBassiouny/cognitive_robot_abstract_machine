"""
Random conditions and rules against the second, simple way to decide in
:mod:`.reference_rules`, before and after saving.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random

import pytest

from krrood.entity_query_language.factories import variable
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
    ConditionWriter,
)
from krrood.entity_query_language.rdr.dialogue import (
    ConditionReply,
    Dialogue,
    DialogueOutcome,
    Reply,
)
from krrood.entity_query_language.rdr.exceptions import NoConditionsProvided
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.guard_condition import GuardCondition
from krrood.entity_query_language.rdr.program_interface import ProgramInterface
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
from krrood.entity_query_language.rdr.serialization import (
    NullModelSaver,
    RippleDownRulesSerializer,
)
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR

from .grasp_report import GraspReport, Remedy
from .reference_rules import (
    ExampleSource,
    ReferenceCondition,
    ReferenceRule,
    ReferenceRules,
)

# %% conditions


@pytest.mark.parametrize("seed", range(8))
def test_conditions_mean_the_same_in_eql_and_in_the_reference(seed):
    source = ExampleSource(random=Random(seed))
    parser = ConditionParser(
        case_variable=variable(GraspReport, domain=[]),
        vocabulary=CaseVocabulary.from_case_type(
            case_type=GraspReport, withheld_attribute_names=["true_cause", "remedy"]
        ),
        greatest_length=100000,
        greatest_comparison_count=1000,
    )
    writer = ConditionWriter(case_variable=parser.case_variable)
    for _ in range(500):
        reference = source.draw_condition(depth=source.random.randint(0, 3))
        condition = parser.parse(text=reference.text())
        rewritten = parser.parse(text=writer.write_condition(condition=condition))
        for case in [source.draw_case() for _ in range(6)]:
            expected = reference.is_true(case=case)
            for expression in (condition, rewritten):
                assert (
                    GuardCondition(original_expression=expression).holds_for(
                        shared_variable=parser.case_variable, case=case
                    )
                    is expected
                ), (reference.text(), case)


# %% rules


@dataclass(kw_only=True)
class RandomProgram(ProgramInterface):
    """
    Answers every question with random conditions and remembers the last one.
    """

    withheld_attribute_names: list[str] = field(default_factory=lambda: ["true_cause"])
    """
    The hidden cause, which no reply may use.
    """

    number_of_tries: int = 10
    """
    Enough tries for a random condition to fit now and then.
    """

    source: ExampleSource
    """
    Where the conditions come from.
    """

    case: GraspReport
    """
    The case the questions are about.
    """

    last_condition: ReferenceCondition | None = field(init=False, default=None)
    """
    The condition of the last reply.
    """

    def reply_to(self, *, dialogue: Dialogue) -> Reply:
        self.last_condition = self.source.draw_likely_condition(
            case=self.case, depth=self.source.random.randint(0, 2)
        )
        return ConditionReply(condition=self.last_condition.text(), reason="")


@dataclass(kw_only=True)
class GrowingRules:
    """
    Rules that grow in EQL and in the reference at the same time.
    """

    source: ExampleSource
    """
    Where cases and conditions come from.
    """

    rdr: EQLSingleClassRDR = field(
        default_factory=lambda: EQLSingleClassRDR(
            GraspReport,
            "remedy",
            recorded_cases=RecordedCases(),
            model_saver=NullModelSaver(),
        )
    )
    """
    The rules in EQL.
    """

    reference: ReferenceRules = field(default_factory=ReferenceRules)
    """
    The same rules in the reference.
    """

    def fit(self, *, case: GraspReport, conclusion: Remedy) -> bool:
        """
        :param case: A case.
        :param conclusion: Its right conclusion.
        :return: Whether a rule was added.
        """
        program = RandomProgram(source=self.source, case=case)
        try:
            self.rdr.fit_case(case, conclusion, Expert(interface=program))
        except NoConditionsProvided:
            assert program.dialogues[0].outcome is DialogueOutcome.TRIES_USED_UP
            return False
        if not program.dialogues:
            return False
        self.reference.add(
            case=case,
            rule=ReferenceRule(condition=program.last_condition, conclusion=conclusion),
        )
        return True


@pytest.mark.parametrize("seed", range(8))
def test_rules_decide_like_the_reference_and_never_break_a_recorded_case(
    seed, tmp_path
):
    source = ExampleSource(random=Random(seed))
    growing = GrowingRules(source=source)
    number_of_rules = 0
    for _ in range(40):
        was_added = growing.fit(
            case=source.draw_case(), conclusion=source.random.choice(list(Remedy))
        )
        number_of_rules += was_added
        if was_added:
            assert growing.rdr.recorded_cases.find_changed(rdr=growing.rdr) == []
    assert number_of_rules >= 10

    path = str(tmp_path / "rules.py")
    RippleDownRulesSerializer(rdr=growing.rdr).save(path=path)
    loaded = EQLSingleClassRDR.load(path=path)
    for case in [source.draw_case() for _ in range(300)]:
        expected = growing.reference.conclude(case=case)
        assert growing.rdr.classify(case) is expected
        assert loaded.classify(case) is expected


@pytest.mark.parametrize("seed", range(4))
def test_a_rule_is_refused_exactly_when_it_would_do_harm(seed):
    source = ExampleSource(random=Random(1000 + seed))
    growing = GrowingRules(source=source)
    for _ in range(40):
        growing.fit(
            case=source.draw_case(), conclusion=source.random.choice(list(Remedy))
        )
    rdr, reference = growing.rdr, growing.reference
    parser = ConditionParser(
        case_variable=rdr.case_variable,
        vocabulary=CaseVocabulary.from_case_type(
            case_type=GraspReport, withheld_attribute_names=["remedy"]
        ),
    )
    numbers_of_judgements = {True: 0, False: 0}
    for _ in range(150):
        case = source.draw_case()
        conclusion = source.random.choice(list(Remedy))
        if reference.conclude(case=case) is conclusion:
            continue
        condition = source.draw_likely_condition(case=case, depth=1)
        firing_rule = reference.find_firing_rule(case=case)
        siblings = reference.rules if firing_rule is None else firing_rule.exceptions
        siblings.append(ReferenceRule(condition=condition, conclusion=conclusion))
        is_harmful = reference.conclude(case=case) is not conclusion or any(
            reference.conclude(case=entry.case) is not entry.conclusion
            for entry in rdr.recorded_cases.entries
        )
        siblings.pop()

        context = rdr._build_context(case, conclusion)
        objection = context.find_objection(
            condition=parser.parse(text=condition.text())
        )
        assert (objection is not None) is is_harmful
        numbers_of_judgements[is_harmful] += 1
    assert min(numbers_of_judgements.values()) >= 5
