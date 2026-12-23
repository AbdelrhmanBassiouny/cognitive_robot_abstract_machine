"""
Tests that queries and comprehensions over the purposes of a plan answer the same.
"""

from __future__ import annotations

import pytest

from cramph.composites import Sequence
from experiments.plan_intent.purposes import (
    KeepsClear,
    MakesPossible,
    PlanStep,
    Purpose,
)
from experiments.plan_intent.queries import PurposeComprehensions, PurposeQueries
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world_description.world_entity import Body

# %% fixtures


@pytest.fixture
def pillar() -> Body:
    """
    What the robot is kept clear of.
    """
    return Body(name=PrefixedName(name="pillar"))


@pytest.fixture
def steps() -> list[PlanStep]:
    """
    Three steps, of which the last has no purpose.
    """
    return [
        PlanStep(position=position, node=Sequence(nodes=[])) for position in range(3)
    ]


@pytest.fixture
def purposes(steps: list[PlanStep], pillar: Body) -> list[Purpose]:
    """
    The first step keeps the robot clear, both of the first make the third possible.
    """
    return [
        KeepsClear(
            step=steps[0],
            later_step=steps[1],
            moving=Body(name=PrefixedName(name="milk")),
            obstacle=pillar,
        ),
        MakesPossible(step=steps[0], later_step=steps[2]),
        MakesPossible(step=steps[1], later_step=steps[2]),
    ]


# %% the four questions


def test_queries_and_comprehensions_agree(
    steps: list[PlanStep], purposes: list[Purpose], pillar: Body
) -> None:
    queries = PurposeQueries(steps=steps, purposes=purposes)
    comprehensions = PurposeComprehensions(steps=steps, purposes=purposes)
    assert queries.why_is_it_here(step=steps[0]).tolist() == purposes[:2]
    assert comprehensions.why_is_it_here(step=steps[0]) == purposes[:2]
    assert queries.what_keeps_clear_of(obstacle=pillar).tolist() == steps[:1]
    assert comprehensions.what_keeps_clear_of(obstacle=pillar) == steps[:1]
    assert queries.what_can_go().tolist() == steps[2:]
    assert comprehensions.what_can_go() == steps[2:]
    assert queries.what_does_it_rely_on(later_step=steps[2]).tolist() == steps[:2]
    assert comprehensions.what_does_it_rely_on(later_step=steps[2]) == steps[:2]
