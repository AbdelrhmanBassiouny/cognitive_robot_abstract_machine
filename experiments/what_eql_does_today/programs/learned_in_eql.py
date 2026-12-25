"""
Ripple-down rules learned from cases, by the unmerged engine that keeps its rules as one
EQL expression.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from typing_extensions import Any

from krrood.entity_query_language.core.variable import Literal
from krrood.entity_query_language.evaluation_context import EvaluationContext
from krrood.entity_query_language.factories import (
    a,
    and_,
    entity,
    not_,
    or_,
    variable,
)
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.entity_query_language.rdr.backend import RDRBackend
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
    ConditionWriter,
)
from krrood.entity_query_language.rdr.expert import Expert
from krrood.entity_query_language.rdr.interface import CaseContext, FunctionInterface
from krrood.entity_query_language.rdr.rule_acceptance import RecordedCases
from krrood.entity_query_language.rdr.serialization import FileModelSaver
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)

from comparison_counter import ComparisonCounter
from programs.changing_itself import attribute_name
from reports import KnownReport, Report, Verdict, make_reports, true_verdict
from showing import Shown

# %% somebody who answers


def _knows() -> dict[Verdict, Callable[[Any], Any]]:
    """
    :return: What each verdict rests on.
    """
    return {
        Verdict.KEEP: lambda report: report.temperature <= 70,
        Verdict.COOL: lambda report: report.temperature > 70,
        Verdict.SCRAP: lambda report: and_(report.temperature > 70, report.weight > 5),
    }


def _expert(*, knows: dict[Verdict, Callable[[Any], Any]]) -> Expert:
    """
    :param knows: What each verdict rests on.
    :return: An expert who answers with it.
    """

    def answer(context: CaseContext, requests: list[Any]) -> dict[AnswerName, Any]:
        return {
            AnswerName.CONDITIONS: knows[context.target_conclusion](
                context.case_variable
            )
        }

    return Expert(interface=FunctionInterface(answer_function=answer))


def _learned(*, reports: list[Report], **settings: Any) -> EQLSingleClassRDR:
    """
    :param reports: The cases to learn from.
    :param settings: More for the engine.
    :return: Rules that were shown them.
    """
    rules = EQLSingleClassRDR(Report, "verdict", **settings)
    return rules.fit(
        reports,
        [true_verdict(report=report) for report in reports],
        _expert(knows=_knows()),
    )


# %% learning


def learns_from_cases_and_judges_new_ones() -> Shown:
    """
    Ten cases to learn from, forty new ones to judge.
    """
    reports = make_reports(count=50)
    rules = _learned(reports=reports[:10])
    return Shown(
        should_be=[true_verdict(report=report) for report in reports[10:]],
        came_out=[rules.classify(report) for report in reports[10:]],
    )


def refuses_a_rule_that_breaks_an_older_case() -> Shown:
    """
    A correction that is always true also takes the older case; is it refused, and does
    the older case keep its verdict?
    """
    older = Report(number=0, temperature=80.0, weight=1.0)
    newer = Report(number=1, temperature=90.0, weight=9.0)
    rules = EQLSingleClassRDR(Report, "verdict", recorded_cases=RecordedCases())
    expert = _expert(
        knows={
            Verdict.COOL: lambda report: report.temperature > 70,
            Verdict.SCRAP: lambda report: report.temperature > 60,
        }
    )
    rules.fit_case(older, Verdict.COOL, expert)
    context = rules._build_context(newer, Verdict.SCRAP)
    objection = rules.rule_acceptance.find_objection(
        context=context, condition=rules.case_variable.temperature > 60
    )
    return Shown(
        should_be=("refused", Verdict.COOL),
        came_out=(
            "accepted" if objection is None else "refused",
            rules.classify(older),
        ),
        detail=objection,
    )


def which_rule_fired() -> Shown:
    """
    The rules a case passed on its way to a verdict.
    """
    rules = _learned(reports=make_reports(count=10))
    trace = rules.trace_classification(
        case=Report(number=99, temperature=85.0, weight=6.5)
    )
    return Shown(should_be=True, came_out=trace is not None, detail=trace)


def every_way_to_a_verdict() -> Shown:
    """
    The sets of conditions that lead to a verdict, without any case.
    """
    rules = _learned(reports=make_reports(count=10))
    ways = rules.sufficient_conditions_for(Verdict.COOL)
    reports = make_reports(count=50)
    return Shown(
        should_be=[true_verdict(report=report) == Verdict.COOL for report in reports],
        came_out=[
            any(
                way.evaluate_against(shared_variable=rules.case_variable, case=report)
                for way in ways.sufficient_condition_sets
            )
            for report in reports
        ],
        detail=ways,
    )


# %% keeping and reading


def saved_and_read_back() -> Shown:
    """
    Rules written to a file and read again judge the same.
    """
    reports = make_reports(count=50)
    with TemporaryDirectory() as folder:
        file = Path(folder) / "rules.py"
        rules = _learned(
            reports=reports[:10], model_saver=FileModelSaver(path=str(file))
        )
        written = file.read_text()
        again = EQLSingleClassRDR.load(path=str(file))
    return Shown(
        should_be=[rules.classify(report) for report in reports],
        came_out=[again.classify(report) for report in reports],
        detail=written,
    )


def saved_and_read_back_when_the_engine_tracks_the_cases() -> Shown:
    """
    The same for cases of a class that inherits ``Symbol``.
    """
    case = KnownReport(number=0, temperature=80.0, weight=1.0)
    rules = EQLSingleClassRDR(KnownReport, "verdict")
    with TemporaryDirectory() as folder:
        file = Path(folder) / "rules.py"
        rules.model_saver = FileModelSaver(path=str(file))
        rules.fit([case], [Verdict.COOL], _expert(knows=_knows()))
        again = EQLSingleClassRDR.load(path=str(file))
    return Shown(should_be=Verdict.COOL, came_out=again.classify(case))


def a_condition_read_from_text() -> Shown:
    """
    A person or a language model writes a condition as text; it is read and never run.
    """
    parser = ConditionParser(
        case_variable=variable(Report, domain=[]),
        vocabulary=CaseVocabulary.from_case_type(
            case_type=Report, withheld_attribute_names=["verdict"]
        ),
    )
    condition = parser.parse(
        text="and_(case_variable.temperature > 70, not_(case_variable.weight > 5))"
    )
    return Shown(
        should_be="and_(case_variable.temperature > 70, not_(case_variable.weight > 5))",
        came_out=ConditionWriter(case_variable=parser.case_variable).write_condition(
            condition=condition
        ),
    )


def a_condition_that_calls_something_is_refused() -> Shown:
    """
    Text that would run a function is not accepted.
    """
    parser = ConditionParser(
        case_variable=variable(Report, domain=[]),
        vocabulary=CaseVocabulary.from_case_type(
            case_type=Report, withheld_attribute_names=["verdict"]
        ),
    )
    parser.parse(text="print(case_variable.temperature)")
    return Shown(should_be="refused", came_out="read")


# %% rules looked at by a program


def no_case_is_left_without_an_answer() -> Shown:
    """
    The learned rules answer every possible case and not only the ten they were shown.
    """
    rules = _learned(reports=make_reports(count=10))
    ways = [
        and_(
            *[
                not_(guard.original_expression)
                if guard.negated
                else guard.original_expression
                for guard in way.conditions
            ],
            rules.case_variable.temperature > float("-inf"),
        )
        for verdict in Verdict
        for way in rules.sufficient_conditions_for(verdict).sufficient_condition_sets
    ]
    left = WhereExpressionToRandomEventTranslator(
        conditions_root=not_(or_(*ways))
    ).translate()
    return Shown(should_be=True, came_out=left.is_empty(), detail=str(left))


def ask_a_query_about_the_rules() -> Shown:
    """
    An EQL query over the comparisons in the learned rules: which read the weight?
    """
    rules = _learned(reports=make_reports(count=10))
    comparison = variable(
        Comparator,
        [
            node
            for node in rules.conditions_root._descendants_
            if isinstance(node, Comparator)
        ],
    )
    found = a(
        entity(comparison).where(attribute_name(node=comparison.left) == "weight")
    ).tolist()
    return Shown(should_be=[5], came_out=[one.right._value_ for one in found])


def fills_in_an_open_field_of_a_query() -> Shown:
    """
    The rules as another place to send a query to: "which verdict have these reports".
    """
    reports = make_reports(count=10)
    query = a(Report)(verdict=...).from_(domain=reports)
    backend = RDRBackend(expert=_expert(knows=_knows()))
    backend.fit(query, lambda report: true_verdict(report=report))
    backend.fill(query)
    return Shown(
        should_be=[true_verdict(report=report) for report in reports],
        came_out=[report.verdict for report in reports],
    )


# %% watched and changed by a program


def watch_while_it_judges() -> Shown:
    """
    An observer sees every comparison the rules make for one case, which is hot.
    """
    rules = _learned(reports=make_reports(count=10))
    report = Report(number=99, temperature=85.0, weight=6.5)
    rules.classify(report)
    counter = ComparisonCounter()
    list(
        rules.query._evaluate_in_new_context_(
            evaluation_context=EvaluationContext(observers=[counter])
        )
    )
    return Shown(should_be=True, came_out=counter.counted > 0, detail=counter.counted)


def learned_in_two_steps() -> Shown:
    """
    Five cases, then five more while the rules are in use, against all ten at once.
    """
    reports = make_reports(count=50)
    at_once, in_steps = (_learned(reports=reports[:count]) for count in (10, 5))
    in_steps.classify(reports[0])
    in_steps.fit(
        reports[5:10],
        [true_verdict(report=report) for report in reports[5:10]],
        _expert(knows=_knows()),
    )
    return Shown(
        should_be=[at_once.classify(report) for report in reports],
        came_out=[in_steps.classify(report) for report in reports],
    )


def change_a_number_in_a_learned_rule() -> Shown:
    """
    A program moves the limit of the learned rules from 70 to 60 degrees, and then back.
    """
    reports = make_reports(count=50)
    rules = _learned(reports=reports[:10])
    before = [rules.classify(report) for report in reports]
    limits = [
        node
        for node in rules.conditions_root._descendants_
        if isinstance(node, Comparator) and node.right._value_ == 70
    ]
    old = [node.right for node in limits]
    new = [Literal(_value_=60, _type_=int) for _ in limits]
    for node, one, other in zip(limits, old, new, strict=True):
        node._replace_child_(old_child=one, new_child=other)
    changed = [rules.classify(report) for report in reports]
    for node, one, other in zip(limits, old, new, strict=True):
        node._replace_child_(old_child=other, new_child=one)
    return Shown(
        should_be=(
            [
                true_verdict(
                    report=Report(
                        number=report.number,
                        temperature=report.temperature + 10,
                        weight=report.weight,
                    )
                )
                for report in reports
            ],
            before,
        ),
        came_out=(changed, [rules.classify(report) for report in reports]),
        detail=len(limits),
    )
