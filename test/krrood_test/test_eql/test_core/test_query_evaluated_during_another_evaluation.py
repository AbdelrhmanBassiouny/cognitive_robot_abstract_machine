"""
Tests that a query evaluated while another query is being evaluated is an evaluation of
its own, giving the same answer it gives when evaluated alone.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from krrood.entity_query_language.explanation.explanation import explain_inference
from krrood.entity_query_language.factories import (
    a,
    add,
    alternative,
    an,
    and_,
    count,
    deduced_variable,
    entity,
    exists,
    inference,
    refinement,
    set_of,
    variable,
)
from krrood.entity_query_language.query.query import Query

from ...dataset.query_evaluated_during_another_evaluation import (
    KindConcludedOnIteration,
    NarrowOpeningKind,
    Opening,
    OpeningCount,
    OpeningKind,
    RecordedOpeningKind,
    WideOpeningCount,
    WideOpeningKind,
)

# %% rule tree


def build_opening_kind_rule_tree(opening_to_classify: Opening) -> Query:
    """
    :param opening_to_classify: The case the rule tree classifies.
    :return: A rule tree concluding the kind of *opening_to_classify* by its width.
    """
    opening = variable(Opening, domain=[opening_to_classify])
    kind = deduced_variable(OpeningKind)
    rule_tree = an(entity(kind).where(opening.width > 0))
    with rule_tree:
        add(kind, inference(OpeningKind)(opening=opening))
        with refinement(opening.width < 1):
            add(kind, inference(NarrowOpeningKind)(opening=opening))
        with alternative(opening.width > 10):
            add(kind, inference(WideOpeningKind)(opening=opening))
    return rule_tree


# %% evaluation inside another evaluation


def test_rule_tree_evaluated_alone_concludes_the_kind():
    """
    The rule tree evaluated on its own concludes the refined kind of its case.
    """
    opening = Opening(width=0.5)

    assert build_opening_kind_rule_tree(opening).tolist() == [
        NarrowOpeningKind(opening=opening)
    ]


def test_rule_tree_evaluated_while_another_query_is_evaluated_concludes_the_kind():
    """
    The rule tree evaluated while another query iterates the domain that runs it
    concludes the same kind it concludes when evaluated on its own.
    """
    opening = Opening(width=0.5)
    kind = variable(
        OpeningKind,
        domain=KindConcludedOnIteration(
            rule_tree=build_opening_kind_rule_tree(opening)
        ),
    )

    assert an(entity(kind)).tolist() == [NarrowOpeningKind(opening=opening)]


# %% concluding query as the domain of another query


@pytest.fixture
def wide_opening() -> Opening:
    """
    :return: An opening whose width is over every threshold of the rule tree.
    """
    return Opening(width=12.0)


def query_with_condition_over(domain: Query) -> Query:
    """
    :param domain: A query concluding kinds of openings.
    :return: A query for the kinds *domain* concludes, whose condition holds for each.
    """
    kind = variable(OpeningKind, domain=domain)
    return an(entity(kind).where(kind.opening.width > 1))


def select_kinds_of_existing_openings(domain: Query) -> Query:
    """
    :param domain: A query concluding kinds of openings.
    :return: A query for the kinds of *domain* for whose opening one exists.
    """
    kind = variable(OpeningKind, domain=domain)
    other_kind = variable(OpeningKind, domain=domain)
    return an(
        entity(kind).where(exists(other_kind, other_kind.opening == kind.opening))
    )


def select_kinds_filtered_by_another_variable(domain: Query) -> Query:
    """
    :param domain: A query concluding kinds of openings.
    :return: A query for the kinds of *domain* whose condition does not mention them.
    """
    kind = variable(OpeningKind, domain=domain)
    number = variable(int, domain=[1, 2])
    return an(set_of(kind, number).where(number > 1))[kind]


def select_kinds_by_a_match(domain: Query) -> Query:
    """
    :param domain: A query concluding kinds of openings.
    :return: A match over *domain* with a condition.
    """
    kind = a(OpeningKind).from_(domain=domain)
    return kind.where(kind.opening.width > 1)


@pytest.mark.parametrize(
    "build_query",
    [
        query_with_condition_over,
        lambda domain: query_with_condition_over(query_with_condition_over(domain)),
        lambda domain: an(entity(domain).where(domain.opening.width > 1)),
        select_kinds_of_existing_openings,
        select_kinds_filtered_by_another_variable,
        select_kinds_by_a_match,
    ],
    ids=["domain", "three_deep", "selection", "exists", "other_condition", "match"],
)
def test_query_with_a_condition_ranges_over_what_another_query_concludes(
    build_query: Callable[[Query], Query], wide_opening: Opening
):
    """
    A query with a condition finds the conclusions of the query it ranges over, which
    still concludes the same afterwards.
    """
    rule_tree = build_opening_kind_rule_tree(wide_opening)

    assert build_query(rule_tree).tolist() == [OpeningKind(opening=wide_opening)]
    assert rule_tree.tolist() == [OpeningKind(opening=wide_opening)]


def test_refinement_is_concluded_within_another_query():
    """
    The refined kind, not the kind it refines, is concluded within another query.
    """
    opening = Opening(width=0.5)
    kind = variable(OpeningKind, domain=build_opening_kind_rule_tree(opening))

    assert an(entity(kind).where(kind.opening.width > 0)).tolist() == [
        NarrowOpeningKind(opening=opening)
    ]


def test_two_queries_range_over_what_the_same_query_concludes(wide_opening: Opening):
    """
    Each of two queries over the same query finds its conclusions, however often it is
    evaluated.
    """
    rule_tree = build_opening_kind_rule_tree(wide_opening)
    first_query = query_with_condition_over(rule_tree)
    second_query = query_with_condition_over(rule_tree)
    expected = [OpeningKind(opening=wide_opening)]

    assert first_query.tolist() == expected
    assert second_query.tolist() == expected
    assert first_query.tolist() == expected
    assert rule_tree.tolist() == expected


def test_both_queries_conclude_when_one_ranges_over_the_other(wide_opening: Opening):
    """
    A query that concludes something from the conclusions of another query does so for
    each of them.
    """
    opening_kind = variable(
        OpeningKind, domain=build_opening_kind_rule_tree(wide_opening)
    )
    wide_kind = deduced_variable(WideOpeningKind)
    query = an(entity(wide_kind).where(opening_kind.opening.width > 10))
    with query:
        add(wide_kind, inference(WideOpeningKind)(opening=opening_kind.opening))

    assert query.tolist() == [WideOpeningKind(opening=wide_opening)]


@pytest.mark.parametrize(
    "opening_to_conclude_for",
    [
        lambda kind, concluding_query: kind.opening,
        lambda kind, concluding_query: concluding_query.opening,
    ],
    ids=["variable", "query"],
)
def test_conclusion_is_reached_once_for_each_conclusion_of_the_query_it_ranges_over(
    opening_to_conclude_for: Callable[[OpeningKind, Query], Opening],
):
    """
    A query concludes once for each conclusion of the query it ranges over, whatever
    that query itself ranges over.
    """
    openings = [Opening(width=20.0), Opening(width=30.0)]
    opening = variable(Opening, domain=openings)
    kind = deduced_variable(OpeningKind)
    concluding_query = an(entity(kind).where(opening.width > 0))
    with concluding_query:
        add(kind, inference(OpeningKind)(opening=opening))
    concluded_kind = variable(OpeningKind, domain=concluding_query)
    wide_kind = deduced_variable(WideOpeningKind)
    opening_concluded_for = opening_to_conclude_for(concluded_kind, concluding_query)
    query = an(entity(wide_kind).where(opening_concluded_for.width > 10))
    with query:
        add(wide_kind, inference(WideOpeningKind)(opening=opening_concluded_for))

    assert query.tolist() == [WideOpeningKind(opening=opening) for opening in openings]


def test_alternative_concludes_from_the_query_the_first_rule_concludes_from():
    """
    An alternative is reached for each value the first rule does not hold for, also when
    both rules conclude something from the same query.
    """
    openings = [Opening(width=width) for width in (1.0, 2.0, 3.0)]
    opening = variable(Opening, domain=openings)
    number_of_openings = an(entity(count(opening)))
    concluded_count = deduced_variable(OpeningCount)
    rule_tree = an(entity(concluded_count).where(opening.width > 2))
    with rule_tree:
        add(
            concluded_count,
            inference(WideOpeningCount)(number_of_openings=number_of_openings),
        )
        with alternative(opening.width > 0):
            add(
                concluded_count,
                inference(OpeningCount)(number_of_openings=number_of_openings),
            )

    concluded_counts = rule_tree.tolist()

    assert concluded_counts.count(WideOpeningCount(number_of_openings=3)) == 1
    assert concluded_counts.count(OpeningCount(number_of_openings=3)) == 2


def test_value_from_a_query_is_concluded_once_whatever_the_query_ranges_over():
    """
    A conclusion takes one value from each row of a query, not one for each object the
    query counts, and none from a query without rows.
    """
    opening = variable(Opening, domain=[Opening(width=1.0)])
    counted = variable(Opening, domain=[Opening(width=width) for width in (2.0, 3.0)])
    concluded_counts = []
    for number_of_openings in (
        an(entity(count(counted))),
        an(entity(counted.width).where(counted.width > 5)),
    ):
        concluded_count = deduced_variable(OpeningCount)
        rule = an(entity(concluded_count).where(opening.width > 0))
        with rule:
            add(
                concluded_count,
                inference(OpeningCount)(number_of_openings=number_of_openings),
            )
        concluded_counts.append(rule.tolist())

    assert concluded_counts == [[OpeningCount(number_of_openings=2)], []]


def test_condition_shared_with_the_surrounding_query_concludes_only_in_its_own_query():
    """
    A condition two queries share reaches the conclusions of each query with that
    query's own values.
    """
    narrow_opening, wide_opening = Opening(width=2.0), Opening(width=12.0)
    opening = variable(Opening, domain=[narrow_opening, wide_opening])
    is_wide = opening.width > 10
    kind = deduced_variable(WideOpeningKind)
    concluding_query = an(entity(kind).where(is_wide))
    with concluding_query:
        add(kind, inference(WideOpeningKind)(opening=opening))
    concluded_kind = variable(WideOpeningKind, domain=concluding_query)

    result = an(
        entity(concluded_kind).where(
            and_(is_wide, concluded_kind.opening.width == opening.width)
        )
    ).tolist()

    assert result == [WideOpeningKind(opening=wide_opening)]


def query_whether_any_conclusion_exists(domain: Query) -> Query:
    """
    :param domain: A query concluding kinds of openings.
    :return: A query for a number, whose condition holds once *domain* concluded a kind.
    """
    kind = variable(OpeningKind, domain=domain)
    number = variable(int, domain=[1])
    return an(entity(number).where(exists(kind, kind.opening.width > number - 1)))


@pytest.mark.parametrize(
    "stop_early",
    [
        lambda domain: query_with_condition_over(domain).first(),
        lambda domain: query_with_condition_over(domain).limit(n=1).tolist(),
        lambda domain: query_whether_any_conclusion_exists(domain).tolist(),
    ],
    ids=["first", "limit", "exists"],
)
def test_concluding_query_is_unchanged_by_a_surrounding_query_that_stops_early(
    stop_early: Callable[[Query], object], wide_opening: Opening
):
    """
    A query concludes the same after another query read only its first conclusion.
    """
    narrow_opening = Opening(width=0.5)
    opening = variable(Opening, domain=[wide_opening, narrow_opening])
    kind = deduced_variable(OpeningKind)
    rule_tree = an(entity(kind).where(opening.width > 0))
    with rule_tree:
        add(kind, inference(OpeningKind)(opening=opening))
        with refinement(opening.width < 1):
            add(kind, inference(NarrowOpeningKind)(opening=opening))

    stop_early(rule_tree)

    assert rule_tree.tolist() == [
        OpeningKind(opening=wide_opening),
        NarrowOpeningKind(opening=narrow_opening),
    ]


# %% conditions of a query within another query


def test_query_keeps_its_own_conditions_root_within_another_query(
    wide_opening: Opening,
):
    """
    The conditions root of a query is its own condition, before and after another query
    ranges over it.
    """
    rule_tree = build_opening_kind_rule_tree(wide_opening)
    conditions_root = rule_tree._conditions_root_

    surrounding_query = query_with_condition_over(rule_tree)
    surrounding_query.build()

    assert rule_tree._conditions_root_ is conditions_root
    assert conditions_root._conditions_root_ is conditions_root
    assert surrounding_query._conditions_root_ is not conditions_root


def test_query_without_a_condition_does_not_take_that_of_the_query_it_ranges_over(
    wide_opening: Opening,
):
    """
    A query without a condition has none, whatever condition its domain has.
    """
    kind = variable(OpeningKind, domain=build_opening_kind_rule_tree(wide_opening))

    assert not an(entity(kind))._has_condition_


def test_rules_written_after_embedding_belong_to_their_own_query():
    """
    Rules added to a query that another query already ranges over are that query's.
    """
    opening_to_classify = Opening(width=12.0)
    opening = variable(Opening, domain=[opening_to_classify])
    kind = deduced_variable(OpeningKind)
    rule_tree = an(entity(kind).where(opening.width < 1))
    query = query_with_condition_over(rule_tree)
    query.build()
    with rule_tree:
        add(kind, inference(NarrowOpeningKind)(opening=opening))
        with alternative(opening.width > 10):
            add(kind, inference(WideOpeningKind)(opening=opening))

    assert rule_tree.tolist() == [WideOpeningKind(opening=opening_to_classify)]
    assert query.tolist() == [WideOpeningKind(opening=opening_to_classify)]


# %% explanations of what the surrounding query concludes


def test_conclusions_of_a_surrounding_query_are_explained_by_its_own_condition(
    wide_opening: Opening,
):
    """
    What a query concludes from the conclusions of another query is explained by its own
    condition, not by that of the query it ranges over.
    """
    kind = variable(OpeningKind, domain=build_opening_kind_rule_tree(wide_opening))
    number = variable(int, domain=[1])
    condition = number == 1
    query = an(
        entity(inference(RecordedOpeningKind)(opening=kind.opening)).where(condition)
    )

    [recorded_kind] = query.tolist()

    assert set(explain_inference(recorded_kind).satisfied_condition_ids) == {
        condition._id_
    }


def test_conclusions_of_a_query_are_explained_by_its_own_condition_within_another():
    """
    What a query infers is explained by its own condition, also when another query
    ranges over it.
    """
    opening = variable(Opening, domain=[Opening(width=12.0)])
    condition = opening.width > 10
    inferring_query = an(
        entity(inference(RecordedOpeningKind)(opening=opening)).where(condition)
    )
    kind = variable(RecordedOpeningKind, domain=inferring_query)

    [recorded_kind] = an(entity(kind).where(kind.opening.width > 1)).tolist()

    assert set(explain_inference(recorded_kind).satisfied_condition_ids) == {
        condition._id_
    }
