"""
Tests of :mod:`krrood.random_events.product_algebra`.
"""

from __future__ import annotations

import unittest

import pytest

from sortedcontainers import SortedSet

from krrood.adapters.json_serializer import to_json, from_json
from krrood.random_events.interval import *
from krrood.random_events.product_algebra import SimpleEvent, Event
from krrood.random_events.set import SetElement, Set
from krrood.random_events.sigma_algebra import AbstractSimpleSet
from krrood.random_events.variable import Continuous, Symbolic, Variable

str_set = {"a", "c", "b"}
str_set_domain = Set.from_iterable(iterable=str_set)


class EventTestCase(unittest.TestCase):
    x = Continuous(name="x")
    y = Continuous(name="y")
    z = Continuous(name="z")
    a = Symbolic(name="a", domain=str_set_domain)
    b = Symbolic(name="b", domain=str_set_domain)

    # def setUp(self):
    #     print("=" * 80)
    #     print(str_set)
    #     print(str_set_domain)
    #
    # def tearDown(self):
    #     print(str_set)
    #     print(str_set_domain)
    #     print("=" * 80)

    def test_constructor(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        event = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )

        self.assertEqual(
            event[self.x],
            Interval.from_simple_sets(SimpleInterval.from_data(lower=0, upper=1)),
        )
        self.assertEqual(
            event[self.y],
            Interval.from_simple_sets(SimpleInterval.from_data(lower=0, upper=1)),
        )
        self.assertEqual(event[self.a], Set.from_simple_sets(sa))

        self.assertFalse(event.is_empty())

    def test_intersection_with(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        sc = SetElement.from_data(element="c", all_elements=str_set)
        event_1 = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa, sb),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )
        event_2 = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0.5, upper=1)
                ),
            }
        )
        event_3 = SimpleEvent.from_data({self.a: Set.from_simple_sets(sc)})
        intersection = event_1.intersection_with(other=event_2)

        intersection_ = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0.5, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )

        self.assertEqual(intersection, intersection_)
        self.assertNotEqual(intersection, event_1)

        second_intersection = event_1.intersection_with(other=event_3)
        self.assertTrue(second_intersection.is_empty())

    def test_complement(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        sc = SetElement.from_data(element="c", all_elements=str_set)
        event = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa, sb),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: self.y.domain,
            }
        )
        complement = event.complement()
        self.assertEqual(len(complement), 2)
        complement_1 = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sc),
                self.x: self.x.domain,
                self.y: self.y.domain,
            }
        )
        complement_2 = SimpleEvent.from_data(
            {
                self.a: event[self.a],
                self.x: event[self.x].complement(),
                self.y: self.y.domain,
            }
        )
        e_c = Event.from_simple_sets(complement_1, complement_2)
        self.assertEqual(e_c, Event.from_simple_sets(*complement))

    def test_simplify(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        sc = SetElement.from_data(element="c", all_elements=str_set)
        event_1 = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa, sb),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )
        event_2 = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sc),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )
        event = Event.from_simple_sets(event_1, event_2)
        simplified = event.simplify()
        self.assertEqual(len(simplified.simple_sets), 1)

        result = Event.from_simple_sets(
            SimpleEvent.from_data(
                {
                    self.a: self.a.domain,
                    self.x: Interval.from_simple_sets(
                        SimpleInterval.from_data(lower=0, upper=1)
                    ),
                    self.y: Interval.from_simple_sets(
                        SimpleInterval.from_data(lower=0, upper=1)
                    ),
                }
            )
        )
        self.assertEqual(simplified, result)

    def test_to_json(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        event = SimpleEvent.from_data(
            {
                self.a: Set.from_simple_sets(sa, sb),
                self.x: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )
        event_ = from_json(to_json(event))
        self.assertEqual(event_, event)

    def test_union(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        sc = SetElement.from_data(element="c", all_elements=str_set)
        event = Event.from_simple_sets(
            SimpleEvent.from_data({self.a: sa, self.x: open(-float("inf"), 2)})
        )
        second_event = SimpleEvent.from_data(
            {self.a: Set.from_simple_sets(sa, sb), self.x: open(1, 4)}
        ).as_composite_set()
        union = event | second_event
        result = Event.from_simple_sets(
            SimpleEvent.from_data({self.a: sa, self.x: open(-float("inf"), 4)}),
            SimpleEvent.from_data({self.a: sb, self.x: open(1, 4)}),
        )
        self.assertEqual(union, result)

    def test_marginal_event(self):
        event_1 = SimpleEvent.from_data(
            {
                self.x: closed(0, 1),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=0, upper=1)
                ),
            }
        )
        event_2 = SimpleEvent.from_data(
            {
                self.x: closed(1, 2),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=3, upper=4)
                ),
            }
        )
        event_3 = SimpleEvent.from_data(
            {
                self.x: closed(5, 6),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=5, upper=6)
                ),
            }
        )
        event = Event.from_simple_sets(event_1, event_2, event_3)
        marginal = event.marginal(variables={self.x})
        self.assertEqual(
            marginal,
            SimpleEvent.from_data(
                {self.x: closed(0, 2) | closed(5, 6)}
            ).as_composite_set(),
        )

    def test_marginal_event_symbolic(self):
        a = Symbolic(name="a", domain=str_set_domain)
        event = (
            SimpleEvent.from_data({self.a: "a", self.b: "b"}).as_composite_set()
            | SimpleEvent.from_data({self.a: "b", self.b: "b"}).as_composite_set()
        )
        e_a = event.marginal(variables={a})
        self.assertEqual(
            e_a, SimpleEvent.from_data({self.a: ("a", "b")}).as_composite_set()
        )

    def test_variable_comparison(self):
        a1 = Symbolic(name="a", domain=str_set_domain)
        a2 = Symbolic(name="a", domain=str_set_domain)
        self.assertEqual(a1, a2)
        self.assertEqual(a1.cpp_object, a2.cpp_object)

    def test_to_json_multiple_events(self):
        sa = SetElement.from_data(element="a", all_elements=str_set)
        sb = SetElement.from_data(element="b", all_elements=str_set)
        # sc = SetElement.from_data("c", str_set)
        event = SimpleEvent.from_data(
            {
                self.x: closed(0, 1),
                self.y: SimpleInterval.from_data(lower=3, upper=5),
                self.a: Set.from_simple_sets(sa, sb),
            }
        ).as_composite_set()
        event_ = from_json(to_json(event))
        self.assertEqual(event_, event)

    def test_bounding_box(self):
        event_1 = SimpleEvent.from_data(
            {self.x: closed(0, 1), self.y: SimpleInterval.from_data(lower=0, upper=1)}
        ).as_composite_set()
        event_2 = SimpleEvent.from_data(
            {
                self.x: closed(1, 2),
                self.y: Interval.from_simple_sets(
                    SimpleInterval.from_data(lower=3, upper=4)
                ),
            }
        ).as_composite_set()
        event = event_1 | event_2

        event_before_bounding_box = event.__deepcopy__()
        bounding_box = event.bounding_box()
        result = SimpleEvent.from_data(
            {
                self.x: closed(0, 2),
                self.y: SimpleInterval.from_data(lower=0, upper=1).as_composite_set()
                | SimpleInterval.from_data(lower=3, upper=4).as_composite_set(),
            }
        )
        self.assertEqual(bounding_box, result)
        self.assertEqual(event, event_before_bounding_box)

    def test_one_simple_interval_per_variable_is_a_box(self):
        event = SimpleEvent.from_data(
            {self.x: closed(0, 1), self.y: closed(2, 3)}
        ).as_composite_set()
        self.assertTrue(event.is_box())

    def test_a_variable_on_several_simple_intervals_is_not_a_box(self):
        event = SimpleEvent.from_data(
            {self.x: closed(0, 1) | closed(2, 3), self.y: closed(2, 3)}
        ).as_composite_set()
        self.assertFalse(event.is_box())

    def test_several_simple_events_are_not_a_box(self):
        event = (
            SimpleEvent.from_data({self.x: closed(0, 1)}).as_composite_set()
            | SimpleEvent.from_data({self.x: closed(2, 3)}).as_composite_set()
        )
        self.assertFalse(event.is_box())

    def test_one_value_per_variable_is_a_singleton(self):
        a_set = Set.from_simple_sets(
            SetElement.from_data(element="a", all_elements=str_set)
        )
        event = SimpleEvent.from_data(
            {self.x: singleton(1), self.a: a_set}
        ).as_composite_set()
        self.assertTrue(event.is_singleton())

    def test_a_variable_with_several_values_is_not_a_singleton(self):
        event = SimpleEvent.from_data(
            {self.x: singleton(1), self.y: closed(2, 3)}
        ).as_composite_set()
        self.assertFalse(event.is_singleton())

    def test_several_points_are_not_a_singleton(self):
        event = (
            SimpleEvent.from_data({self.x: singleton(0)}).as_composite_set()
            | SimpleEvent.from_data({self.x: singleton(1)}).as_composite_set()
        )
        self.assertFalse(event.is_singleton())

    def test_complex_event_bounding_box_with_references(self):
        event1 = SimpleEvent.from_data(
            {self.x: closed(0, 1) | closed(2, 3), self.y: closed(0, 1) | closed(2, 3)}
        ).as_composite_set()
        event2 = SimpleEvent.from_data(
            {self.x: closed(1, 2) | closed(3, 4), self.y: closed(1, 2) | closed(3, 4)}
        ).as_composite_set()
        event = event1 | event2
        event_before_bb = event.__deepcopy__()
        bb = event.bounding_box()
        self.assertEqual(event, event_before_bb)

    def test_setitem(self):
        event = SimpleEvent.from_data()
        event[self.a] = "a"
        self.assertEqual(
            event[self.a],
            SetElement.from_data(element="a", all_elements=str_set).as_composite_set(),
        )
        event[self.a] = ("a", "b")
        self.assertEqual(
            event[self.a],
            SetElement.from_data(element="a", all_elements=str_set).as_composite_set()
            | SetElement.from_data(
                element="b", all_elements=str_set
            ).as_composite_set(),
        )

        with self.assertRaises(ValueError):
            event[self.a] = 1

    def test_fill_missing_variables(self):
        e = SimpleEvent.from_data(
            {self.x: closed(0, 1) | closed(3, 4)}
        ).as_composite_set()
        y = Continuous(name="y")
        e.fill_missing_variables(variables=(y,))
        self.assertTrue(y in e.variables)

    def test_fill_missing_variables_pure(self):
        e = SimpleEvent.from_data(
            {self.x: closed(0, 1) | closed(3, 4)}
        ).as_composite_set()
        y = Continuous(name="y")
        e = e.fill_missing_variables_pure(variables=(y,))
        self.assertTrue(y in e.variables)

    def test_update_variables(self):
        e = (
            SimpleEvent.from_data({self.x: closed(0, 1), self.y: closed(3, 4)})
            .as_composite_set()
            .complement()
        )
        y2 = Continuous(name="y2")
        e2 = e.update_variables(new_variables={self.y: y2})
        self.assertEqual(e2.variables, SortedSet([self.x, y2]))

    def test_size_multiplies_the_assignments(self):
        box = SimpleEvent.from_data(
            {self.x: closed(0, 2), self.y: closed(0, 3), self.z: closed(0, 0.5)}
        )
        self.assertEqual(box.size, 3)

    def test_size_counts_the_states_of_a_symbolic_variable(self):
        slab = SimpleEvent.from_data({self.x: closed(0, 2), self.a: str_set_domain})
        self.assertEqual(slab.size, 6)

    def test_size_of_an_event_without_extent(self):
        singleton_in_x = SimpleEvent.from_data(
            {self.x: singleton(1), self.y: closed(0, 3)}
        )
        self.assertEqual(singleton_in_x.size, 0)

    def test_size_of_an_event_constraining_no_variable(self):
        nothing = SimpleEvent.from_data({})
        self.assertTrue(nothing.is_empty())
        self.assertEqual(nothing.size, 0)

    def test_size_of_an_event_assigning_a_variable_nothing(self):
        nothing_in_x = SimpleEvent.from_data({self.x: Interval(), self.y: closed(0, 3)})
        self.assertTrue(nothing_in_x.is_empty())
        self.assertEqual(nothing_in_x.size, 0)

    def test_size_of_an_unbounded_event(self):
        slab = SimpleEvent.from_data({self.x: closed(0, 2), self.y: reals()})
        self.assertEqual(slab.size, float("inf"))

    def test_size_counts_overlapping_simple_events_once(self):
        left = SimpleEvent.from_data({self.x: closed(0, 2), self.y: closed(0, 1)})
        right = SimpleEvent.from_data({self.x: closed(1, 3), self.y: closed(0, 1)})
        self.assertEqual(Event.from_simple_sets(left, right).size, 3)

    def test_size_survives_being_made_disjoint(self):
        left = SimpleEvent.from_data({self.x: closed(0, 2), self.y: closed(0, 1)})
        right = SimpleEvent.from_data({self.x: closed(1, 3), self.y: closed(0, 1)})
        event = Event.from_simple_sets(left, right)
        self.assertEqual(event.make_disjoint().size, event.size)

    def test_size_of_a_complement_is_unbounded(self):
        box = SimpleEvent.from_data(
            {self.x: closed(0, 1), self.y: closed(0, 1)}
        ).as_composite_set()
        self.assertEqual(box.complement().size, float("inf"))


class OperationsWithEmptySetsTestCase(unittest.TestCase):
    x: Continuous = Continuous(name="x")
    y: Continuous = Continuous(name="y")

    def test_empty_union(self):
        empty_event = SimpleEvent.from_data(
            {
                self.x: SimpleInterval.from_data(lower=0, upper=0),
                self.y: SimpleInterval.from_data(lower=0, upper=0),
            }
        ).as_composite_set()
        event = SimpleEvent.from_data(
            {
                self.x: SimpleInterval.from_data(lower=0, upper=1),
                self.y: SimpleInterval.from_data(lower=0, upper=1),
            }
        ).as_composite_set()
        union = empty_event.union_with(other=event)
        union2 = event.union_with(other=empty_event)
        self.assertEqual(union, event)
        self.assertEqual(union2, event)

    def test_union_different_variables(self):
        simple_event1 = SimpleEvent.from_data({self.x: closed(0, 1)})
        simple_event2 = SimpleEvent.from_data({self.y: closed(3, 4)})
        event_1 = Event.from_simple_sets(simple_event1)
        event_2 = Event.from_simple_sets(simple_event2)

        event_1.fill_missing_variables(variables=event_2.variables)
        event_2.fill_missing_variables(variables=event_1.variables)

        union = event_1.union_with(other=event_2)

        exp_se1 = SimpleEvent.from_data(
            {self.x: closed(0, 1), self.y: open(float("-inf"), float("inf"))}
        )
        exp_se2 = SimpleEvent.from_data(
            {self.x: open(float("-inf"), float("inf")), self.y: closed(3, 4)}
        )
        exp_result = Event.from_simple_sets(exp_se1, exp_se2).make_disjoint()

        self.assertEqual(union, exp_result)

    def test_difference_with_empty_set(self):
        event = SimpleEvent.from_data(
            {
                self.x: SimpleInterval.from_data(lower=0, upper=1),
                self.y: SimpleInterval.from_data(lower=0, upper=1),
            }
        ).as_composite_set()
        empty_event = Event()
        diff = event.difference_with(other=empty_event)
        self.assertEqual(diff, event)


# %% filling missing variables after the simple sets were read


def test_fill_missing_variables_updates_simple_sets_read_before():
    """
    Filling missing variables reaches simple sets that were read before the fill.
    """
    x = Continuous(name="x")
    y = Continuous(name="y")
    event = SimpleEvent.from_data({x: closed(0, 1)}).as_composite_set()
    event.simple_sets
    event.fill_missing_variables(variables=(y,))
    assert event.simple_sets[0][y] == y.domain


# %% hashes of equal events


def test_equal_simple_events_hash_alike():
    x = Continuous(name="x")
    assert hash(SimpleEvent.from_data({x: closed(0, 1)})) == hash(
        SimpleEvent.from_data({x: closed(0, 1)})
    )


def test_an_event_finds_an_equal_event_in_a_dictionary():
    x = Continuous(name="x")
    events = {SimpleEvent.from_data({x: closed(0, 1)}).as_composite_set(): "unit"}
    assert events[SimpleEvent.from_data({x: closed(0, 1)}).as_composite_set()] == "unit"


# %% combining events over different variables


@pytest.fixture
def x() -> Continuous:
    """
    A continuous variable.
    """
    return Continuous(name="x")


@pytest.fixture
def y() -> Continuous:
    """
    A second continuous variable.
    """
    return Continuous(name="y")


@pytest.fixture
def unit_interval_of_x(x) -> Event:
    """
    The event that constrains only x.
    """
    return SimpleEvent.from_data({x: closed(0, 1)}).as_composite_set()


@pytest.fixture
def unit_interval_of_y(y) -> Event:
    """
    The event that constrains only y.
    """
    return SimpleEvent.from_data({y: closed(0, 1)}).as_composite_set()


def assignments_per_simple_set(event: Event) -> list[dict[Variable, Interval]]:
    """
    :param event: An event over continuous variables.
    :return: What each simple set of the event assigns to its variables.
    """
    return [dict(simple_set.items()) for simple_set in event.simple_sets]


def test_intersection_constrains_the_variables_of_both_events(
    unit_interval_of_x, unit_interval_of_y, x, y
):
    intersection = unit_interval_of_x & unit_interval_of_y

    assert intersection.variables == SortedSet([x, y])
    assert assignments_per_simple_set(intersection) == [
        {x: closed(0, 1), y: closed(0, 1)}
    ]


def test_intersection_of_simple_events_constrains_the_variables_of_both(x, y):
    first = SimpleEvent.from_data({x: closed(0, 1)})
    second = SimpleEvent.from_data({y: closed(0, 1)})

    assert dict(first.intersection_with(other=second).items()) == {
        x: closed(0, 1),
        y: closed(0, 1),
    }


@pytest.mark.parametrize(
    "subtraction", [Event.difference_with, Event.subtract_disjoint]
)
def test_difference_constrains_the_variables_of_both_events(
    subtraction, unit_interval_of_x, unit_interval_of_y, x, y
):
    difference = subtraction(unit_interval_of_x, other=unit_interval_of_y)

    assert assignments_per_simple_set(difference) == [
        {x: closed(0, 1), y: closed(0, 1).complement()}
    ]


def test_union_contains_the_points_of_both_events(
    unit_interval_of_x, unit_interval_of_y
):
    union = unit_interval_of_x | unit_interval_of_y

    assert union.contains(item=(0.5, 5))
    assert union.contains(item=(5, 0.5))
    assert not union.contains(item=(5, 5))


def test_union_with_an_event_without_simple_sets_is_the_other_event(unit_interval_of_x):
    union = Event.from_simple_sets() | unit_interval_of_x

    assert assignments_per_simple_set(union) == assignments_per_simple_set(
        unit_interval_of_x
    )


@pytest.fixture
def letter() -> Symbolic:
    """
    A symbolic variable over two letters.
    """
    return Symbolic(name="letter", domain=Set.from_iterable(iterable=["a", "b"]))


@pytest.fixture
def letter_a(letter) -> Event:
    """
    The event that the letter is an a.
    """
    return SimpleEvent.from_data({letter: "a"}).as_composite_set()


@pytest.fixture
def no_letter(letter, x) -> Event:
    """
    An event over the letter and x that allows no letter.
    """
    return SimpleEvent.from_data({letter: (), x: closed(0, 1)}).as_composite_set()


@pytest.mark.parametrize("combination", [Event.union_with, Event.difference_with])
def test_combining_with_an_event_that_allows_no_element_keeps_the_elements(
    combination, letter_a, no_letter, letter, x
):
    combined = combination(letter_a, other=no_letter)

    assert assignments_per_simple_set(combined) == [
        {letter: letter.make_value(value="a"), x: x.domain}
    ]


def test_difference_of_simple_events_keeps_the_elements(letter_a, no_letter, letter):
    [first], [second] = letter_a.simple_sets, no_letter.simple_sets

    [difference] = first.difference_with(other=second)

    assert dict(difference.items()) == {letter: letter.make_value(value="a")}


def test_adding_a_simple_event_that_allows_no_element_keeps_the_elements(
    letter_a, letter
):
    letter_a.add_simple_set(simple_set=SimpleEvent.from_data({letter: ()}))

    assert {letter: letter.make_value(value="a")} in assignments_per_simple_set(
        letter_a
    )


# %% complement of an impossible event


def test_complement_of_an_impossible_event_leaves_its_variables_unconstrained(
    unit_interval_of_x, x
):
    impossible = unit_interval_of_x & unit_interval_of_x.complement()

    assert impossible.is_empty()
    assert assignments_per_simple_set(impossible.complement()) == [{x: x.domain}]


# %% adding a simple set after the simple sets were read


def test_adding_a_simple_set_updates_simple_sets_read_before():
    interval = closed(0, 1)
    assert len(interval.simple_sets) == 1

    interval.add_simple_set(simple_set=closed(3, 4).simple_sets[0])

    assert interval.simple_sets == (
        *closed(0, 1).simple_sets,
        *closed(3, 4).simple_sets,
    )


def test_adding_a_simple_event_adds_its_variables(unit_interval_of_x, x, y):
    assert len(unit_interval_of_x.simple_sets) == 1

    unit_interval_of_x.add_simple_set(
        simple_set=SimpleEvent.from_data({y: closed(0, 1)})
    )

    assert unit_interval_of_x.variables == SortedSet([x, y])
    assert unit_interval_of_x.contains(item=(5, 0.5))


def test_adding_a_simple_event_to_an_event_without_simple_sets(x):
    event = Event.from_simple_sets()

    event.add_simple_set(simple_set=SimpleEvent.from_data({x: closed(0, 1)}))

    assert assignments_per_simple_set(event) == [{x: closed(0, 1)}]


if __name__ == "__main__":
    unittest.main()
