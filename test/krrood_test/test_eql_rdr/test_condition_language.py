"""
What a condition written as text may say, and what it means once it is EQL.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import variable
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
)
from krrood.entity_query_language.rdr.exceptions import (
    CalculationWithoutAttribute,
    ConditionNotReadable,
    ConditionTooLong,
    ConstructNotAllowed,
    NumberTooLarge,
    UnknownAttribute,
    UnknownValue,
    UnknownWithheldAttribute,
    ValuesNotComparable,
)
from krrood.entity_query_language.rdr.guard_condition import GuardCondition

from .grasp_report import Ending, GraspReport

# %% fixtures


@pytest.fixture
def parser() -> ConditionParser:
    """
    A parser over grasp reports that withholds the true cause and the conclusion.
    """
    return ConditionParser(
        case_variable=variable(GraspReport, domain=[]),
        vocabulary=CaseVocabulary.from_case_type(
            case_type=GraspReport, withheld_attribute_names=["true_cause", "remedy"]
        ),
    )


@pytest.fixture
def report() -> GraspReport:
    """
    A report of a try that lifted nothing.
    """
    return GraspReport(
        ending=Ending.SLIPPED,
        opening=0.5,
        tries=2,
        object_name="cup",
        was_dark=True,
    )


def holds(*, parser: ConditionParser, text: str, case: GraspReport) -> bool:
    """
    :param parser: Reads the text.
    :param text: A condition.
    :param case: The case it is asked about.
    :return: Whether the condition holds for the case.
    """
    return GuardCondition(original_expression=parser.parse(text=text)).holds_for(
        shared_variable=parser.case_variable, case=case
    )


# %% vocabulary


def test_the_vocabulary_holds_what_can_be_compared_and_is_not_withheld(parser):
    assert parser.vocabulary.attribute_names == [
        "ending",
        "opening",
        "tries",
        "object_name",
        "was_dark",
        "load",
        "warned",
    ]


def test_an_attribute_is_described_by_its_docstring(parser):
    load = parser.vocabulary.find_attribute(attribute_name="load")
    assert load.may_be_missing
    assert load.value_type is float
    assert load.meaning == (
        "The weight felt after lifting in newtons, missing when nothing was lifted."
    )


# %% meaning


@pytest.mark.parametrize(
    "text, expected",
    [
        ("case_variable.opening < 1", True),
        ("0.5 >= case_variable.opening", True),
        ("case_variable.ending == Ending.SLIPPED", True),
        ("case_variable.ending != Ending.SLIPPED", False),
        ("case_variable.object_name == 'cup'", True),
        ("case_variable.object_name == 'puc'", False),
        ("case_variable.was_dark", True),
        ("not_(case_variable.was_dark)", False),
        ("case_variable.was_dark == False", False),
        ("case_variable.tries > case_variable.opening", True),
        ("case_variable.tries - 2 * case_variable.opening == 1", True),
        ("case_variable.opening > -1.5", True),
        ("and_(case_variable.tries == 2, case_variable.opening > 1)", False),
        ("or_(case_variable.tries == 2, case_variable.opening > 1)", True),
        ("not_(or_(case_variable.tries == 3, case_variable.opening > 1))", True),
    ],
)
def test_a_condition_means_what_it_says(parser, report, text, expected):
    assert holds(parser=parser, text=text, case=report) is expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("case_variable.load < 3", False),
        ("case_variable.load >= 3", False),
        ("not_(case_variable.load < 3)", True),
        ("case_variable.load + case_variable.opening < 3", False),
        ("case_variable.load == None", True),
        ("case_variable.load != None", False),
        ("case_variable.load != 3", False),
        ("case_variable.warned", False),
        ("not_(case_variable.warned)", True),
    ],
)
def test_a_comparison_with_a_missing_value_does_not_hold(
    parser, report, text, expected
):
    assert holds(parser=parser, text=text, case=report) is expected


# %% rejection


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os').system('true')",
        "case_variable.place[0] > 1",
        "case_variable.opening.real > 1",
        "case_variable",
        "True",
        "case_variable.opening",
        "0 < case_variable.opening < 1",
        "case_variable.opening > 0 and case_variable.tries > 1",
        "not case_variable.was_dark",
        "(case_variable.opening > 0) & (case_variable.tries > 1)",
        "case_variable.ending in (Ending.SLIPPED, Ending.HELD)",
        "case_variable.load is None",
        "and_(case_variable.was_dark)",
        "and_()",
        "not_(case_variable.was_dark, case_variable.was_dark)",
        "and_(*[case_variable.was_dark, case_variable.was_dark])",
        "exists(case_variable.place, case_variable.place > 1)",
        "(lambda: case_variable.was_dark)()",
        "case_variable.opening / 0 > 1",
        "case_variable.opening ** 9 > 1",
        "case_variable.opening > 1e999",
        "case_variable.opening > 1 + 1",
        "case_variable.opening > -True",
        "case_variable.opening + case_variable.was_dark > 1",
        "case_variable.opening > 3j",
        "case_variable.opening > (chosen := 3)",
        "case_variable.object_name == f'{case_variable}'",
        "case_variable.opening > case_variable.opening.__class__",
    ],
)
def test_what_is_not_part_of_the_language_is_rejected(parser, text):
    with pytest.raises(ConstructNotAllowed):
        parser.parse(text=text)


@pytest.mark.parametrize(
    "text",
    ["", "conditions = case_variable.was_dark", "case_variable.", "(((", "a\0b", "x;y"],
)
def test_a_text_that_is_no_expression_is_rejected(parser, text):
    with pytest.raises(ConditionNotReadable):
        parser.parse(text=text)


@pytest.mark.parametrize("name", ["true_cause", "remedy", "place", "__class__", "x"])
def test_an_attribute_outside_the_vocabulary_is_rejected(parser, name):
    with pytest.raises(UnknownAttribute) as raised:
        parser.parse(text=f"case_variable.{name} == 'cup'")
    assert raised.value.attribute_name == name
    assert raised.value.known_names == parser.vocabulary.attribute_names


@pytest.mark.parametrize("name", ["Ending.LOST", "Remedy.SQUEEZE", "Ending.__class__"])
def test_an_unknown_value_is_rejected(parser, name):
    with pytest.raises(UnknownValue):
        parser.parse(text=f"case_variable.ending == {name}")


@pytest.mark.parametrize(
    "text",
    [
        "1 < 2",
        "case_variable.opening == None",
        "case_variable.load < None",
        "case_variable.object_name > 'a'",
        "case_variable.was_dark == 1",
        "case_variable.tries == '2'",
        "case_variable.ending == 'slipped'",
        "case_variable.ending < Ending.SLIPPED",
        "case_variable.was_dark > False",
    ],
)
def test_a_comparison_that_says_nothing_is_rejected(parser, text):
    with pytest.raises(ValuesNotComparable):
        parser.parse(text=text)


def test_a_condition_with_too_many_comparisons_is_rejected(parser):
    comparisons = ["case_variable.tries > 1"] * (parser.greatest_comparison_count + 1)
    with pytest.raises(ConditionTooLong) as raised:
        parser.parse(text=f"and_({', '.join(comparisons)})")
    assert raised.value.limit == parser.greatest_comparison_count


def test_a_very_long_text_is_rejected_before_it_is_read(parser):
    with pytest.raises(ConditionTooLong) as raised:
        parser.parse(text="(" * (parser.greatest_length + 1))
    assert raised.value.limit == parser.greatest_length


def test_nested_conditions_are_understood(parser, report):
    depth = 51
    text = "not_(" * depth + "case_variable.was_dark" + ")" * depth
    assert holds(parser=parser, text=text, case=report) is False


def test_nesting_deeper_than_python_reads_is_rejected(parser):
    depth = 300
    with pytest.raises(ConditionNotReadable):
        parser.parse(text="not_(" * depth + "case_variable.was_dark" + ")" * depth)


# %% the limits, each with its own reason


@pytest.mark.parametrize(
    "text",
    [
        "case_variable.load + 1 == None",
        "None != 2 * case_variable.load",
        "case_variable.load - case_variable.load == None",
    ],
)
def test_a_calculation_is_not_asked_whether_it_is_missing(parser, text):
    with pytest.raises(ValuesNotComparable):
        parser.parse(text=text)


@pytest.mark.parametrize("number", ["1000000000001", "1" + "0" * 400, "1e999"])
def test_a_number_beyond_the_limit_is_rejected_with_the_limit(parser, number):
    for sign in ("", "-"):
        with pytest.raises(NumberTooLarge) as raised:
            parser.parse(text=f"case_variable.tries > {sign}{number}")
        assert raised.value.limit == parser.greatest_number


def test_the_greatest_number_is_allowed(parser, report):
    text = f"case_variable.tries < {int(parser.greatest_number)}"
    assert holds(parser=parser, text=text, case=report) is True


@pytest.mark.parametrize(
    "text",
    [
        "not " * 490 + "case_variable.was_dark",
        "case_variable" + ".was_dark" * 200,
        "case_variable.tries > " + "-" * 1900 + "1",
        "case_variable.tries" + " + 1" * 400 + " > 1",
    ],
)
def test_a_text_that_is_nested_too_deeply_is_rejected(parser, text):
    with pytest.raises((ConditionTooLong, ConditionNotReadable)):
        parser.parse(text=text)


def test_too_many_calculations_are_rejected_with_their_limit(parser, report):
    limit = parser.greatest_calculation_count
    allowed = "case_variable.tries" + " + 1" * limit
    assert holds(parser=parser, text=f"{allowed} > {limit}", case=report) is True
    with pytest.raises(ConditionTooLong) as raised:
        parser.parse(text=f"{allowed} + 1 > 0")
    assert (raised.value.count, raised.value.limit) == (limit + 1, limit)


def test_a_calculation_without_an_attribute_is_named(parser):
    with pytest.raises(CalculationWithoutAttribute) as raised:
        parser.parse(text="case_variable.tries > 1 + 1")
    assert raised.value.construct == "1 + 1"


# %% what the vocabulary says


def test_a_withheld_name_that_does_not_exist_is_an_error():
    with pytest.raises(UnknownWithheldAttribute) as raised:
        CaseVocabulary.from_case_type(
            case_type=GraspReport, withheld_attribute_names=["remedy", "true_cuase"]
        )
    assert raised.value.attribute_name == "true_cuase"
