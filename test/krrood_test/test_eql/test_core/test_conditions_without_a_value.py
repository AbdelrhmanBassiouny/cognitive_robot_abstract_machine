"""
Conditions that have no value for some objects, since they read an attribute of ``None``
or range over an empty collection: they are unknown, and combine as in three-valued
logic.
"""

from __future__ import annotations

import itertools
from enum import Enum, auto

import pytest

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.factories import (
    add,
    alternative,
    and_,
    deduced_variable,
    entity,
    exists,
    for_all,
    implies,
    inference,
    next_rule,
    not_,
    or_,
    refinement,
    set_of,
    sum as sum_of,
    variable,
    variable_from,
)
from ...dataset.counted_calls import IsWithinReach, Place, Visit
from ...dataset.workshop_steps import InspectionStep, Tool, WorkPlan

# %% truths and how they are observed


class Truth(Enum):
    """
    The truth of a condition for an object.
    """

    TRUE = auto()
    FALSE = auto()
    UNKNOWN = auto()


def inspection_of_truth(truth: Truth) -> InspectionStep:
    """
    :param truth: A truth.
    :return: An inspection that the condition of :func:`has_heavy_spare_tool` has that
        truth for.
    """
    match truth:
        case Truth.TRUE:
            return InspectionStep(spare_tool=Tool(weight=5.0))
        case Truth.FALSE:
            return InspectionStep(spare_tool=Tool(weight=1.0))
        case Truth.UNKNOWN:
            return InspectionStep()


def has_heavy_spare_tool(step: InspectionStep) -> SymbolicExpression:
    """
    :param step: A variable over inspections.
    :return: The condition that the spare tool is heavy.
    """
    return step.spare_tool.weight > 2.0


def truth_for_only_value(
    condition: SymbolicExpression, selected: SymbolicExpression
) -> Truth:
    """
    :param condition: The condition judged.
    :param selected: A variable with one value.
    :return: Whether the condition selects the value, its negation does, or neither.
    """
    if entity(selected).where(condition).tolist():
        return Truth.TRUE
    if entity(selected).where(not_(condition)).tolist():
        return Truth.FALSE
    return Truth.UNKNOWN


def disjunction(truths: list[Truth]) -> Truth:
    """
    :param truths: The truths of some conditions.
    :return: The truth of at least one of them holding.
    """
    if Truth.TRUE in truths:
        return Truth.TRUE
    return Truth.UNKNOWN if Truth.UNKNOWN in truths else Truth.FALSE


def conjunction(truths: list[Truth]) -> Truth:
    """
    :param truths: The truths of some conditions.
    :return: The truth of all of them holding.
    """
    if Truth.FALSE in truths:
        return Truth.FALSE
    return Truth.UNKNOWN if Truth.UNKNOWN in truths else Truth.TRUE


@pytest.fixture
def inspections() -> list[InspectionStep]:
    """
    An inspection with a heavy spare tool, one with a light one, and two without any, of
    which the first magnifies strongly.
    """
    return [
        InspectionStep(spare_tool=Tool(weight=5.0)),
        InspectionStep(spare_tool=Tool(weight=1.0)),
        InspectionStep(magnification=10.0),
        InspectionStep(),
    ]


# %% the truth table


@pytest.mark.parametrize("truths", itertools.product(Truth, repeat=2))
@pytest.mark.parametrize("operator", [and_, or_])
def test_a_connective_follows_the_three_valued_truth_table(operator, truths):
    first, second = (
        variable(InspectionStep, [inspection_of_truth(truth)]) for truth in truths
    )
    condition = operator(has_heavy_spare_tool(first), has_heavy_spare_tool(second))
    expected = {and_: conjunction, or_: disjunction}[operator](list(truths))

    assert truth_for_only_value(condition, first) is expected


@pytest.mark.parametrize("truths", itertools.product(Truth, repeat=2))
def test_an_implication_is_the_disjunction_of_the_negated_antecedent(truths):
    antecedent, consequent = (
        has_heavy_spare_tool(variable(InspectionStep, [inspection_of_truth(truth)]))
        for truth in truths
    )
    anything = variable(InspectionStep, [InspectionStep()])

    assert truth_for_only_value(
        implies(antecedent, consequent), anything
    ) is truth_for_only_value(or_(not_(antecedent), consequent), anything)


def truths_of_up_to_three_elements() -> list[tuple[Truth, ...]]:
    """
    :return: The truths a condition can have for the elements of a collection of at most
        three.
    """
    return [
        truths
        for length in range(4)
        for truths in itertools.combinations_with_replacement(Truth, length)
    ]


@pytest.mark.parametrize("truths", truths_of_up_to_three_elements())
def test_an_element_that_is_unknown_does_not_exist(truths):
    plan = variable(
        WorkPlan, [WorkPlan(steps=[inspection_of_truth(truth) for truth in truths])]
    )
    step = variable_from(plan.steps)
    condition = exists(step, has_heavy_spare_tool(step))

    assert truth_for_only_value(condition, plan) is (
        Truth.TRUE if Truth.TRUE in truths else Truth.FALSE
    )


@pytest.mark.parametrize("truths", truths_of_up_to_three_elements())
def test_a_universal_condition_needs_every_element_to_be_true(truths):
    plan = variable(
        WorkPlan, [WorkPlan(steps=[inspection_of_truth(truth) for truth in truths])]
    )
    step = variable_from(plan.steps)
    condition = for_all(step, has_heavy_spare_tool(step))

    # Its negation asks for an element that is false, which an unknown one is not.
    assert truth_for_only_value(condition, plan) is conjunction(list(truths))


# %% operands of every kind, in any order


@pytest.mark.parametrize("tool_condition_comes_first", [True, False])
def test_a_disjunction_selects_an_element_whose_sibling_has_a_value(
    inspections, tool_condition_comes_first
):
    step = variable_from(variable(WorkPlan, [WorkPlan(steps=inspections)]).steps)
    conditions = [has_heavy_spare_tool(step), step.magnification > 2.0]
    if not tool_condition_comes_first:
        conditions.reverse()

    assert entity(step).where(or_(*conditions)).tolist() == [
        inspections[0],
        inspections[2],
    ]


def test_a_disjunction_selects_an_object_whose_first_collection_is_empty(inspections):
    empty_plan = WorkPlan(steps=[])
    plans = [WorkPlan(steps=inspections[:1]), empty_plan]
    plan = variable(WorkPlan, plans)
    step = variable_from(plan.steps)

    assert entity(plan).where(
        or_(step.magnification > 2.0, plan == empty_plan)
    ).tolist() == [empty_plan]


@pytest.mark.parametrize("quantifier", [exists, for_all])
def test_a_disjunction_selects_an_object_its_quantifier_compares_nothing_with(
    inspections, quantifier
):
    step = variable(InspectionStep, inspections)
    other_step = variable(InspectionStep, inspections)
    weight = step.spare_tool.weight
    has_heaviest_tool = quantifier(other_step, other_step.spare_tool.weight > weight)

    selected = entity(step).where(
        or_(has_heaviest_tool, weight < 0.0, step.magnification > 2.0)
    )

    assert inspections[2] in selected.tolist()


def test_a_disjunction_over_two_variables_keeps_every_pair_that_satisfies_it(
    inspections,
):
    step = variable(InspectionStep, inspections)
    other_step = variable(InspectionStep, inspections)
    query = set_of(step, other_step).where(
        or_(
            step.spare_tool.weight == other_step.spare_tool.weight,
            other_step.magnification > 2.0,
        )
    )

    # Tools of equal weight are the ones of the same step here.
    pairs = [
        (inspections.index(row[step]), inspections.index(row[other_step]))
        for row in query.tolist()
    ]
    assert sorted(pairs) == [(0, 0), (0, 2), (1, 1), (1, 2), (2, 2), (3, 2)]


def test_arithmetic_on_an_unknown_value_is_unknown(inspections):
    step = variable(InspectionStep, inspections[2:3])
    weight = step.spare_tool.weight

    assert truth_for_only_value(weight + 1.0 > 2.0, step) is Truth.UNKNOWN
    assert truth_for_only_value(-weight > 2.0, step) is Truth.UNKNOWN


def test_a_predicate_is_not_called_with_an_unknown_argument():
    place = Place(distance=1.0)
    visits = [Visit(place=None), Visit(place=place)]
    visit = variable(Visit, visits)
    is_near = IsWithinReach(place=visit.place, reach=visit.place.distance)

    assert entity(visit).where(or_(is_near, visit.place == None)).tolist() == visits
    assert place.times_asked == 1


# %% what an unknown value does not change


def test_an_unknown_value_is_not_selected(inspections):
    step = variable(InspectionStep, inspections)
    weight = step.spare_tool.weight
    condition = or_(weight > 2.0, step.magnification > 2.0)

    assert entity(weight).where(condition).tolist() == [5.0]
    assert entity(sum_of(weight)).where(condition).tolist() == [5.0]


def test_a_row_without_a_value_to_order_by_is_left_out(inspections):
    step = variable(InspectionStep, inspections)
    weight = step.spare_tool.weight
    condition = or_(weight > 2.0, step.magnification >= 0.0)

    query = entity(step).where(condition).ordered_by(variable=weight)

    assert query.tolist() == [inspections[1], inspections[0]]


@pytest.mark.parametrize("reverses_operands", [False, True])
def test_rows_without_a_value_count_as_equal_in_a_distinct_query(
    inspections, reverses_operands
):
    step = variable(InspectionStep, [InspectionStep(), *inspections])
    weight = step.spare_tool.weight
    conditions = [weight > 2.0, step.magnification >= 0.0]
    if reverses_operands:
        conditions.reverse()
    query = entity(step).where(or_(*conditions)).distinct(weight)

    selected = query.tolist()

    assert [
        inspection.spare_tool.weight if inspection.spare_tool else None
        for inspection in selected
    ] == [None, 5.0, 1.0]


def test_a_filter_evaluates_no_condition_after_an_unknown_one():
    place = Place(distance=1.0)
    visit = variable(Visit, [Visit(place=None)])
    other_place = variable(Place, [place])
    condition = and_(
        visit.place.distance > 0.0, IsWithinReach(place=other_place, reach=2.0)
    )

    assert entity(visit).where(condition).tolist() == []
    assert place.times_asked == 0


def test_a_quantifier_evaluates_no_condition_after_an_unknown_one():
    place = Place(distance=1.0)
    visit = variable(Visit, [Visit(place=None)])
    other_place = variable(Place, [place])
    near_visit = exists(
        visit,
        and_(visit.place.distance > 0.0, IsWithinReach(place=other_place, reach=2.0)),
    )

    assert entity(other_place).where(not_(near_visit)).tolist() == [place]
    assert place.times_asked == 0


def test_a_condition_can_be_negated_in_another_query(inspections):
    step = variable(InspectionStep, inspections)
    condition = and_(step.spare_tool.weight > 2.0, step.magnification > 2.0)
    selecting_query = entity(step).where(condition)
    negated_query = entity(step).where(not_(condition))

    assert selecting_query.tolist() == []
    # The third has no tool and magnifies strongly, so nothing decides for it.
    assert negated_query.tolist() == [inspections[0], inspections[1], inspections[3]]


# %% rule trees


def test_an_alternative_concludes_for_every_object_its_rule_is_unknown_for():
    inspections = [InspectionStep(magnification=float(index)) for index in range(3)]
    step = variable(InspectionStep, inspections)
    found_tools = deduced_variable(Tool)
    query = entity(found_tools).where(has_heavy_spare_tool(step))

    with query:
        add(found_tools, inference(Tool)(weight=100.0))
        with refinement(step.magnification > 5.0):
            add(found_tools, inference(Tool)(weight=200.0))
        with alternative(step.magnification >= 0.0):
            add(found_tools, inference(Tool)(weight=step.magnification))

    assert [tool.weight for tool in query.tolist()] == [0.0, 1.0, 2.0]


def test_a_further_rule_keeps_the_guard_of_the_first_one():
    step = variable(InspectionStep, [InspectionStep(magnification=None)])
    found_tools = deduced_variable(Tool)
    query = entity(found_tools).where(
        and_(has_heavy_spare_tool(step), step.magnification > 0.0)
    )

    with query:
        add(found_tools, inference(Tool)(weight=1.0))
        with next_rule(step.spare_tool == None):
            add(found_tools, inference(Tool)(weight=2.0))

    assert [tool.weight for tool in query.tolist()] == [2.0]


def test_a_rule_concludes_nothing_from_a_missing_value(inspections):
    step = variable(InspectionStep, inspections)
    weight = step.spare_tool.weight
    found_tools = deduced_variable(Tool)
    query = entity(found_tools).where(or_(weight > 2.0, step.magnification >= 0.0))

    with query:
        add(found_tools, inference(Tool)(weight=weight))

    assert [tool.weight for tool in query.tolist()] == [5.0, 1.0]
