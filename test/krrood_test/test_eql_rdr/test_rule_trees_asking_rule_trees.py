"""
Tests of rule trees that ask other rule trees, or themselves, for a conclusion while
they are being evaluated.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from typing_extensions import Callable

from krrood.entity_query_language.evaluation_context import (
    EvaluationContext,
    get_evaluation_context,
)
from krrood.entity_query_language.factories import (
    add,
    alternative,
    and_,
    next_rule,
    refinement,
)
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rdr.observer import trace_case

from ..dataset.case_asking_rule_trees import LabellingRuleTree, NumberedCase

# %% rule trees


def rule_tree_asking(asked_rule_tree: LabellingRuleTree) -> LabellingRuleTree:
    """
    :param asked_rule_tree: The rule tree to ask.
    :return: A rule tree that labels the cases *asked_rule_tree* labels.
    """
    return LabellingRuleTree(
        build_first_condition=lambda case: (
            case.label_by(rule_tree=asked_rule_tree) == asked_rule_tree.first_label
        ),
        first_label=f"asked {asked_rule_tree.first_label}",
    )


@pytest.fixture
def positive_rule_tree() -> LabellingRuleTree:
    """
    :return: A rule tree that asks no other one.
    """
    return LabellingRuleTree(
        build_first_condition=lambda case: case.number > 0, first_label="positive"
    )


@pytest.fixture
def asking_rule_tree(positive_rule_tree: LabellingRuleTree) -> LabellingRuleTree:
    """
    :return: A rule tree that asks another one.
    """
    return rule_tree_asking(positive_rule_tree)


# %% asking another rule tree


def test_rule_tree_asking_another_rule_tree_concludes(
    asking_rule_tree: LabellingRuleTree,
):
    """
    A rule whose condition asks another rule tree concludes for the cases it holds for
    only, also when the same case is asked about again.
    """
    positive, negative = NumberedCase(number=1), NumberedCase(number=-1)

    labels = [
        asking_rule_tree.classify(case=case).conclusion
        for case in (positive, negative, positive)
    ]

    assert labels == [asking_rule_tree.first_label, ..., asking_rule_tree.first_label]


def test_rule_trees_asking_each_other_three_deep_conclude(
    asking_rule_tree: LabellingRuleTree,
):
    """
    A rule tree concludes when the one it asks has to ask another one itself.
    """
    outermost_rule_tree = rule_tree_asking(asking_rule_tree)

    observer = outermost_rule_tree.classify(case=NumberedCase(number=1))

    assert observer.conclusion == outermost_rule_tree.first_label


def test_rule_tree_asking_the_same_rule_tree_twice_concludes(
    positive_rule_tree: LabellingRuleTree,
):
    """
    Two conditions of a rule can ask the same rule tree about different cases.
    """
    rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: and_(
            case.label_by(rule_tree=positive_rule_tree) == "positive",
            case.label_of_predecessor_by(rule_tree=positive_rule_tree) == "positive",
        ),
        first_label="both positive",
    )
    first = NumberedCase(number=1)
    second = NumberedCase(number=2, predecessor=first)

    assert rule_tree.classify(case=first).conclusion is ...
    assert rule_tree.classify(case=second).conclusion == "both positive"


def test_trace_of_a_rule_tree_asking_another_one_holds_its_own_conclusion(
    asking_rule_tree: LabellingRuleTree,
):
    """
    The trace of a classification names the rule of the traced rule tree that fired, not
    one of the rule tree it asked.
    """
    trace = trace_case(
        asking_rule_tree.query,
        asking_rule_tree.case_variable,
        asking_rule_tree.case_variable.label,
        NumberedCase(number=1),
    )

    assert trace.conclusion == asking_rule_tree.first_label
    assert trace.firing_anchor is asking_rule_tree.query._conditions_root_


# %% evaluation context around a classification


def test_no_evaluation_context_is_left_after_the_outermost_classification(
    asking_rule_tree: LabellingRuleTree,
):
    """
    Classifying outside an evaluation leaves no evaluation context behind.
    """
    asking_rule_tree.classify(case=NumberedCase(number=1))

    assert get_evaluation_context() is None


def test_surrounding_evaluation_context_is_current_again_after_a_classification(
    positive_rule_tree: LabellingRuleTree,
):
    """
    A classification leaves the evaluation context it was started in current.
    """
    surrounding_context = EvaluationContext()

    with surrounding_context.as_current():
        positive_rule_tree.classify(case=NumberedCase(number=1))
        context_after_classification = get_evaluation_context()

    assert context_after_classification is surrounding_context


def test_surrounding_evaluation_context_is_current_again_after_a_failed_classification():
    """
    A classification that raises leaves the evaluation context it was started in
    current.
    """
    failing_rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: 1 / case.number > 0, first_label="positive"
    )
    surrounding_context = EvaluationContext()

    with surrounding_context.as_current():
        with pytest.raises(ZeroDivisionError):
            failing_rule_tree.classify(case=NumberedCase(number=0))
        context_after_classification = get_evaluation_context()

    assert context_after_classification is surrounding_context
    assert get_evaluation_context() is None


def test_rule_trees_asking_each_other_conclude_in_several_threads():
    """
    Classifications running in different threads do not disturb each other.
    """
    rule_trees = [
        rule_tree_asking(
            LabellingRuleTree(
                build_first_condition=lambda case: case.number > 0,
                first_label=f"label {index}",
            )
        )
        for index in range(4)
    ]

    def labels_of_many_cases(rule_tree: LabellingRuleTree) -> set[str]:
        """
        :param rule_tree: The rule tree to classify with.
        :return: The different labels it concludes for cases it all labels alike.
        """
        return {
            rule_tree.classify(case=NumberedCase(number=number)).conclusion
            for number in range(1, 30)
        }

    with ThreadPoolExecutor(max_workers=len(rule_trees)) as executor:
        labels = list(executor.map(labels_of_many_cases, rule_trees))

    assert labels == [{rule_tree.first_label} for rule_tree in rule_trees]


# %% a rule tree asking itself


@pytest.fixture
def consecutive_cases() -> list[NumberedCase]:
    """
    :return: Three cases, each the predecessor of the next one.
    """
    first = NumberedCase(number=1)
    second = NumberedCase(number=2, predecessor=first)
    return [first, second, NumberedCase(number=3, predecessor=second)]


@pytest.mark.parametrize("add_rule", [alternative, next_rule])
def test_rule_reached_after_the_rule_tree_asked_itself_concludes_for_its_own_case(
    add_rule: Callable[..., Query], consecutive_cases: list[NumberedCase]
):
    """
    A rule reached after its rule tree asked itself about another case concludes for the
    case being classified, not for the other one.
    """
    rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: case.number > 100, first_label="large"
    )
    case = rule_tree.case_variable
    with rule_tree.query:
        with alternative(case.label_of_predecessor_by(rule_tree=rule_tree) == "large"):
            add(case.label, "after large")
        with add_rule(case.number > 0):
            add(case.label, case.number)

    labels = [rule_tree.classify(case=case).conclusion for case in consecutive_cases]

    assert labels == [case.number for case in consecutive_cases]


def test_refined_rule_concludes_when_its_refinement_asked_the_rule_tree_itself(
    consecutive_cases: list[NumberedCase],
):
    """
    A rule concludes when its refinement does not hold for the case, though it held for
    the other case the rule tree was asked about to find that out.
    """
    rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: case.number > 0, first_label="positive"
    )
    case = rule_tree.case_variable
    with rule_tree.query:
        with refinement(
            case.label_of_predecessor_by(rule_tree=rule_tree) == "positive"
        ):
            add(case.label, "after positive")

    labels = [rule_tree.classify(case=case).conclusion for case in consecutive_cases]

    assert labels == ["positive", "after positive", "positive"]


def test_refined_rule_concludes_when_a_refinement_of_its_refinement_asked_itself(
    consecutive_cases: list[NumberedCase],
):
    """
    A rule concludes when the first of several refinements asked the rule tree itself
    and none of them holds for the case.
    """
    rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: case.number > 0, first_label="positive"
    )
    case = rule_tree.case_variable
    with rule_tree.query:
        with refinement(case.number > 1):
            add(case.label, "more than one")
            with refinement(
                case.label_of_predecessor_by(rule_tree=rule_tree) == "large"
            ):
                add(case.label, "after large")
            with refinement(case.number > 100):
                add(case.label, "large")

    labels = [rule_tree.classify(case=case).conclusion for case in consecutive_cases]

    assert labels == ["positive", "more than one", "more than one"]


def test_rule_tree_asking_itself_goes_on_with_a_domain_that_can_be_read_only_once(
    consecutive_cases: list[NumberedCase],
):
    """
    A rule tree evaluated over cases that can be read only once reaches all of them,
    though it asks itself about other cases in between.
    """
    rule_tree = LabellingRuleTree(
        build_first_condition=lambda case: case.number > 100, first_label="large"
    )
    case = rule_tree.case_variable
    with rule_tree.query:
        with alternative(case.label_of_predecessor_by(rule_tree=rule_tree) == "large"):
            add(case.label, "after large")
        with next_rule(case.number > 0):
            add(case.label, "positive")
    case._update_domain_(domain=(case for case in consecutive_cases))

    assert rule_tree.query.tolist() == consecutive_cases
    assert rule_tree.query.tolist() == consecutive_cases
