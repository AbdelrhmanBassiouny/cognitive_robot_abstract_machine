"""
Ripple-down rules learned from cases, by the engine that keeps its conditions as Python
text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from tempfile import TemporaryDirectory

from typing_extensions import Any

from krrood.entity_query_language.factories import a, contains, entity, variable
from krrood.ripple_down_rules.datastructures.callable_expression import (
    CallableExpression,
)
from krrood.ripple_down_rules.datastructures.dataclasses import CaseQuery
from krrood.ripple_down_rules.experts import Expert
from krrood.ripple_down_rules.rdr import GeneralRDR, MultiClassRDR, SingleClassRDR
from krrood.ripple_down_rules.rules import SingleClassRule

from reports import Report, Verdict, make_reports, true_verdict
from showing import Shown

# %% somebody who answers


@dataclass(kw_only=True)
class ScriptedExpert(Expert):
    """
    Answers with the condition prepared for the verdict that is asked about.
    """

    conditions: dict[Any, str]
    """
    The condition to give for each verdict.
    """

    asked: list[Any] = field(default_factory=list)
    """
    The verdicts it was asked about.
    """

    all_expert_answers: list[Any] = field(default_factory=list)
    """
    What was answered, which the engine keeps on the expert.
    """

    def __post_init__(self) -> None:
        super().__init__()

    def ask_for_conditions(
        self, *, case_query: CaseQuery, last_evaluated_rule: Any = None
    ) -> CallableExpression:
        verdict = case_query.target_value
        if isinstance(verdict, set):
            verdict = frozenset(verdict)
        self.asked.append(verdict)
        condition = CallableExpression(
            f"return {self.conditions[verdict]}",
            bool,
            scope=case_query.scope,
        )
        case_query.conditions = condition
        return condition

    def ask_for_conclusion(self, *, case_query: CaseQuery) -> CallableExpression | None:
        return case_query.target


def _expert() -> ScriptedExpert:
    """
    :return: An expert who knows what each verdict rests on.
    """
    return ScriptedExpert(
        conditions={
            Verdict.KEEP: "case.temperature <= 70",
            Verdict.COOL: "case.temperature > 70",
            Verdict.SCRAP: "case.temperature > 70 and case.weight > 5",
        }
    )


def _question(*, report: Report, target: Any) -> CaseQuery:
    """
    :param report: A case.
    :param target: What should be concluded.
    :return: The case with its verdict, as the engine wants it.
    """
    return CaseQuery(
        original_case=report,
        attribute_name="verdict",
        _attribute_types=(Verdict,),
        mutually_exclusive=True,
        _target=target,
    )


def _learned(*, reports: list[Report]) -> tuple[SingleClassRDR, ScriptedExpert]:
    """
    :param reports: The cases to learn from.
    :return: Rules that were shown them, and the expert who was asked.
    """
    rules, expert = SingleClassRDR(), _expert()
    rules.fit(
        case_queries=[
            _question(report=report, target=true_verdict(report=report))
            for report in reports
        ],
        expert=expert,
        animate_tree=False,
    )
    return rules, expert


def _verdicts(*, rules: Any, reports: list[Report]) -> list[Any]:
    """
    :param rules: Rules.
    :param reports: Cases.
    :return: What the rules say about each.
    """
    return [rules.classify(case=report) for report in reports]


# %% learning


def learns_from_cases_and_judges_new_ones() -> Shown:
    """
    Ten cases to learn from, forty new ones to judge.
    """
    reports = make_reports(count=50)
    rules, expert = _learned(reports=reports[:10])
    return Shown(
        should_be=[true_verdict(report=report) for report in reports[10:]],
        came_out=_verdicts(rules=rules, reports=reports[10:]),
        detail=expert.asked,
    )


def a_rule_keeps_the_case_it_was_written_for() -> Shown:
    """
    Every rule remembers its case, so that a later correction can be compared with it.
    """
    rules, _ = _learned(reports=make_reports(count=10))
    kept = [rules.start_rule, *rules.start_rule.descendants]
    return Shown(
        should_be=True, came_out=all(rule.corner_case is not None for rule in kept)
    )


def refuses_a_rule_that_breaks_an_older_case() -> Shown:
    """
    A correction whose condition is always true also takes the older case; is it refused?
    """
    older = Report(number=0, temperature=80.0, weight=1.0)
    newer = Report(number=1, temperature=90.0, weight=9.0)
    rules = SingleClassRDR()
    expert = ScriptedExpert(
        conditions={Verdict.COOL: "case.temperature > 70", Verdict.SCRAP: "True"}
    )
    for report, target in [(older, Verdict.COOL), (newer, Verdict.SCRAP)]:
        rules.fit_case(
            case_query=_question(report=report, target=target), expert=expert
        )
    return Shown(should_be=Verdict.COOL, came_out=rules.classify(case=older))


def which_rule_fired() -> Shown:
    """
    The rules that led to a verdict, as text a reader can follow.
    """
    rules, _ = _learned(reports=make_reports(count=10))
    hot_and_heavy = Report(number=99, temperature=85.0, weight=6.5)
    rules.classify(case=hot_and_heavy)
    fired = [str(rule.conditions.user_input) for rule in rules.get_fired_rule_tree()]
    return Shown(
        should_be=True,
        came_out=any("case.weight > 5" in text for text in fired),
        detail=fired,
    )


# %% keeping


def saved_and_read_back() -> Shown:
    """
    Rules written to a file and read again judge the same.
    """
    reports = make_reports(count=50)
    rules, _ = _learned(reports=reports[:10])
    with TemporaryDirectory() as folder:
        name = rules.save(save_dir=folder)
        again = SingleClassRDR.load(load_dir=folder, model_name=name)
    return Shown(
        should_be=_verdicts(rules=rules, reports=reports),
        came_out=_verdicts(rules=again, reports=reports),
    )


# %% more than one conclusion


@dataclass(kw_only=True)
class Labelled:
    """
    A case that may have several labels at once.
    """

    temperature: float
    """
    How hot it is.
    """

    weight: float
    """
    How heavy it is.
    """

    labels: set[str] = field(default_factory=set)
    """
    What it is called.
    """


def several_conclusions_for_one_case() -> Shown:
    """
    One case is hot, the next one hot and heavy: the second gets both labels, and a part
    that is only heavy gets that one.
    """
    rules = MultiClassRDR()
    expert = ScriptedExpert(
        conditions={
            frozenset({"hot"}): "case.temperature > 70",
            frozenset({"hot", "heavy"}): "case.weight > 5",
        }
    )
    hot = Labelled(temperature=80.0, weight=1.0)
    both = Labelled(temperature=80.0, weight=6.0)
    for case, labels in [(hot, {"hot"}), (both, {"hot", "heavy"})]:
        rules.fit_case(
            case_query=CaseQuery(
                original_case=case,
                attribute_name="labels",
                _attribute_types=(str,),
                mutually_exclusive=False,
                _target=labels,
            ),
            expert=expert,
        )
    heavy = Labelled(temperature=20.0, weight=6.0)
    return Shown(
        should_be=[["hot"], ["heavy", "hot"], ["heavy"]],
        came_out=[sorted(rules.classify(case=case)) for case in (hot, both, heavy)],
    )


@dataclass(kw_only=True)
class Order:
    """
    A case with two open questions, the second of which needs the first.
    """

    temperature: float
    """
    How hot the part is.
    """

    state: str | None = None
    """
    The first question.
    """

    action: str | None = None
    """
    The second question.
    """


def a_rule_uses_what_another_rule_concluded() -> Shown:
    """
    "Cool it" rests on "it is hot", which another rule concludes first.
    """
    rules = GeneralRDR()
    expert = ScriptedExpert(
        conditions={"hot": "case.temperature > 70", "cool it": "case.state == 'hot'"}
    )
    for attribute_name, target in [("state", "hot"), ("action", "cool it")]:
        rules.fit_case(
            case_query=CaseQuery(
                original_case=Order(temperature=80.0),
                attribute_name=attribute_name,
                _attribute_types=(str,),
                mutually_exclusive=True,
                _target=target,
            ),
            expert=expert,
        )
    return Shown(
        should_be={"state": "hot", "action": "cool it"},
        came_out=dict(rules.classify(case=Order(temperature=90.0))),
        detail=rules.classify(case=Order(temperature=20.0)),
    )


# %% rules looked at and changed by a program


def ask_a_query_about_the_rules() -> Shown:
    """
    An EQL query over the rules themselves: whose condition mentions the weight?
    """
    rules, _ = _learned(reports=make_reports(count=10))
    rule = variable(SingleClassRule, [rules.start_rule, *rules.start_rule.descendants])
    found = a(
        entity(rule).where(contains(rule.conditions.user_input, "case.weight"))
    ).tolist()
    return Shown(
        should_be=[Verdict.SCRAP], came_out=[one.conclusion(None) for one in found]
    )


def learned_in_two_steps() -> Shown:
    """
    Five cases, then five more while the rules are in use, against all ten at once.
    """
    reports = make_reports(count=50)
    at_once, _ = _learned(reports=reports[:10])
    in_steps, expert = _learned(reports=reports[:5])
    _verdicts(rules=in_steps, reports=reports[:5])
    in_steps.fit(
        case_queries=[
            _question(report=report, target=true_verdict(report=report))
            for report in reports[5:10]
        ],
        expert=expert,
        animate_tree=False,
    )
    return Shown(
        should_be=_verdicts(rules=at_once, reports=reports),
        came_out=_verdicts(rules=in_steps, reports=reports),
    )


def replace_a_condition() -> Shown:
    """
    The condition of the first rule replaced by a program while the rules are in use.
    """
    rules = SingleClassRDR()
    report = Report(number=0, temperature=65.0, weight=1.0)
    rules.fit_case(
        case_query=_question(
            report=Report(number=1, temperature=80.0, weight=1.0), target=Verdict.COOL
        ),
        expert=_expert(),
    )
    before = rules.classify(case=report)
    rules.start_rule.conditions = CallableExpression(
        "return case.temperature > 60", bool
    )
    return Shown(
        should_be=(None, Verdict.COOL), came_out=(before, rules.classify(case=report))
    )


def take_a_rule_out() -> Shown:
    """
    The exception taken out again: a hot and heavy part should be "cool" as before.
    """
    hot = Report(number=0, temperature=80.0, weight=1.0)
    heavy = Report(number=1, temperature=80.0, weight=9.0)
    rules, expert = SingleClassRDR(), _expert()
    rules.fit_case(case_query=_question(report=hot, target=Verdict.COOL), expert=expert)
    before = rules.classify(case=heavy)
    rules.fit_case(
        case_query=_question(report=heavy, target=Verdict.SCRAP), expert=expert
    )
    with_it = rules.classify(case=heavy)
    rules.start_rule.refinement = None
    return Shown(
        should_be=(Verdict.COOL, Verdict.SCRAP, Verdict.COOL),
        came_out=(before, with_it, rules.classify(case=heavy)),
    )
