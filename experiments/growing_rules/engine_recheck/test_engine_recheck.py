"""
Tests that the recheck reads rules rightly and that it would notice a wrong answer.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from comparing import Comparison
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from plain_rules import PlainRule, PlainRules, SavedRulesFile
from practice_cases import PracticeCase
from practice_questions import PracticeQuestion
from saved_rules import SavedRulesComparison


@dataclass(kw_only=True)
class Fruit:
    """
    A case with two attributes.
    """

    size: int
    """
    How big it is.
    """

    ripe: bool = True
    """
    Whether it can be eaten.
    """


@pytest.fixture
def rules() -> PlainRules:
    """
    :return: Two rules, the first with an exception.
    """
    unripe = PlainRule.from_text(
        condition="case_variable.ripe == False", conclusion="wait"
    )
    return PlainRules(
        rules=[
            PlainRule.from_text(
                condition="case_variable.size > 5",
                conclusion="cut",
                exceptions=[unripe],
            ),
            PlainRule.from_text(condition="case_variable.size > 3", conclusion="eat"),
        ]
    )


@pytest.fixture
def question() -> PracticeQuestion:
    """
    :return: The question with the most rules.
    """
    return max(
        PracticeQuestion.load_all(), key=lambda one: one.rules_path.stat().st_size
    )


# %% reading rules


@pytest.mark.parametrize(
    ("fruit", "conclusion"),
    [
        (Fruit(size=6), "cut"),
        (Fruit(size=6, ripe=False), "wait"),
        (Fruit(size=4, ripe=False), "eat"),
    ],
)
def test_the_first_rule_that_applies_decides_unless_an_exception_does(
    rules: PlainRules, fruit: Fruit, conclusion: str
) -> None:
    assert rules.find_counting(case=fruit).conclusion == conclusion


def test_no_rule_decides_when_none_applies(rules: PlainRules) -> None:
    assert rules.find_counting(case=Fruit(size=1)) is None


# %% comparing


def test_differences_are_counted_and_the_first_are_kept() -> None:
    comparison = Comparison(about="numbers", most_examples=1)
    for number in range(3):
        comparison.compare(engine=number, plain=0, question=number)
    assert (comparison.asked, comparison.different) == (3, 2)
    assert comparison.examples == [{"question": "1", "engine": "1", "plain": "0"}]


def compare_conclusions(
    *, question: PracticeQuestion, file: SavedRulesFile
) -> Comparison:
    """
    :param question: A question with saved rules.
    :param file: The rules in plain Python.
    :return: What the engine and plain Python conclude for every stored case.
    """
    comparison = SavedRulesComparison(cases=PracticeCase.load_all())
    engine = EQLSingleClassRDR.load(path=str(question.rules_path))
    comparison.compare(engine=engine, plain=file.rules, name=question.identifier)
    return comparison.conclusions


def test_the_engine_and_plain_python_conclude_the_same(
    question: PracticeQuestion,
) -> None:
    file = SavedRulesFile(path=question.rules_path)
    found = compare_conclusions(question=question, file=file)
    assert (found.asked, found.different) == (len(PracticeCase.load_all()), 0)


def test_one_wrong_conclusion_is_noticed(question: PracticeQuestion) -> None:
    file = SavedRulesFile(path=question.rules_path)
    first = file.rules.rules[0]
    decided = [
        file.rules.find_counting(case=one.case) for one in PracticeCase.load_all()
    ]
    first.conclusion = "something else"
    found = compare_conclusions(question=question, file=file)
    assert found.different == sum(one is first for one in decided) > 0
