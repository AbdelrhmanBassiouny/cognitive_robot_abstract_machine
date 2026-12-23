"""
Conditions that have no value for some objects, since they read an attribute of ``None``
or range over an empty collection, inside conjunctions, disjunctions and implications.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import (
    and_,
    entity,
    implies,
    not_,
    or_,
    set_of,
    variable,
    variable_from,
)

from ...dataset.workshop_steps import InspectionStep, Tool, WorkPlan

# %% fixtures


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


# %% disjunctions


@pytest.mark.parametrize("tool_condition_comes_first", [True, False])
def test_a_disjunction_selects_an_object_by_the_condition_it_has_a_value_for(
    inspections, tool_condition_comes_first
):
    step = variable(InspectionStep, inspections)
    conditions = [step.spare_tool.weight > 2.0, step.magnification > 2.0]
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


def test_a_disjunction_selects_an_object_by_its_last_condition(inspections):
    step = variable(InspectionStep, inspections)
    weight = step.spare_tool.weight

    assert (
        entity(step)
        .where(
            or_(
                and_(weight > 2.0, step.magnification > 0.0),
                not_(weight > 2.0),
                step.magnification > 2.0,
            )
        )
        .tolist()
        == inspections[:3]
    )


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


# %% negations and implications


@pytest.mark.parametrize("operator", [and_, or_])
@pytest.mark.parametrize("tool_condition_comes_first", [True, False])
def test_a_negation_selects_exactly_what_the_negated_condition_does_not(
    inspections, operator, tool_condition_comes_first
):
    step = variable(InspectionStep, inspections)
    conditions = [step.spare_tool.weight > 2.0, step.magnification > 2.0]
    if not tool_condition_comes_first:
        conditions.reverse()
    condition = operator(*conditions)

    selected = entity(step).where(condition).tolist()
    assert entity(step).where(not_(condition)).tolist() == [
        inspection for inspection in inspections if inspection not in selected
    ]


def test_a_condition_can_be_negated_in_another_query(inspections):
    step = variable(InspectionStep, inspections)
    condition = and_(step.magnification > 2.0, step.spare_tool.weight > 2.0)
    selecting_query = entity(step).where(condition)
    negated_query = entity(step).where(not_(condition))

    assert selecting_query.tolist() == []
    assert negated_query.tolist() == inspections


def test_an_implication_holds_where_its_antecedent_has_no_value(inspections):
    step = variable(InspectionStep, inspections)

    assert (
        entity(step)
        .where(implies(step.spare_tool.weight > 2.0, step.magnification > 2.0))
        .tolist()
        == inspections[1:]
    )
