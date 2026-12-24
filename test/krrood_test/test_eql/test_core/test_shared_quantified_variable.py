"""
What happens today when one variable is quantified twice in the same condition.

The second quantifier sees only the value the first one stopped at, so rows that match
are dropped. It is the reason the condition language of the rules has no quantifiers.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from krrood.entity_query_language.factories import and_, entity, exists, not_, variable


@dataclass(kw_only=True)
class Shelf:
    """
    Something that holds boxes.
    """

    label: str
    """
    The name of the shelf.
    """


@dataclass(kw_only=True)
class Box:
    """
    Something that stands on a shelf.
    """

    shelf: Shelf
    """
    Where it stands.
    """

    size: int
    """
    How big it is.
    """


@pytest.fixture
def shelves() -> list[Shelf]:
    """
    A shelf with a small and a big box, and one with a big box only.
    """
    return [Shelf(label="both"), Shelf(label="big")]


@pytest.fixture
def boxes(shelves) -> list[Box]:
    """
    The boxes on the shelves.
    """
    both, big = shelves
    return [Box(shelf=both, size=1), Box(shelf=both, size=2), Box(shelf=big, size=2)]


def test_two_quantifiers_with_their_own_variables_find_every_match(shelves, boxes):
    shelf = variable(Shelf, domain=shelves)
    small, big = variable(Box, domain=boxes), variable(Box, domain=boxes)
    condition = and_(
        exists(small, and_(small.shelf.label == shelf.label, small.size == 1)),
        exists(big, and_(big.shelf.label == shelf.label, big.size == 2)),
    )
    assert entity(shelf).where(condition).tolist() == [shelves[0]]


def test_negated_quantifier_with_its_own_variable_finds_every_match(shelves, boxes):
    shelf, small = variable(Shelf, domain=shelves), variable(Box, domain=boxes)
    condition = not_(
        exists(small, and_(small.shelf.label == shelf.label, small.size == 1))
    )
    assert entity(shelf).where(condition).tolist() == [shelves[1]]


def test_two_quantifiers_over_one_variable_drop_a_match(shelves, boxes):
    shelf, box = variable(Shelf, domain=shelves), variable(Box, domain=boxes)
    condition = and_(
        exists(box, and_(box.shelf.label == shelf.label, box.size == 1)),
        exists(box, and_(box.shelf.label == shelf.label, box.size == 2)),
    )
    # The shelf with both boxes matches the condition and is missing.
    assert entity(shelf).where(condition).tolist() == []
