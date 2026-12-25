import itertools
import math
import unittest
import pytest

from krrood.random_events.set import SetElement

from krrood.adapters.json_serializer import to_json, from_json
from krrood.random_events.interval import *


class SimpleIntervalTestCase(unittest.TestCase):
    def test_intersection(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = SimpleInterval.from_data(lower=0.5, upper=2)
        c = SimpleInterval.from_data(
            lower=0.5, upper=0.75, left=Bound.OPEN, right=Bound.CLOSED
        )

        intersection_a_b = a.intersection_with(other=b)
        intersection_a_b_ = SimpleInterval.from_data(
            lower=0.5, upper=1, left=Bound.OPEN, right=Bound.OPEN
        )
        self.assertEqual(intersection_a_b, intersection_a_b_)

        intersection_a_c = a.intersection_with(other=c)
        self.assertEqual(intersection_a_c, c)

    def test_is_empty(self):
        a = SimpleInterval.from_data()
        b = SimpleInterval.from_data(lower=3, upper=1)
        c = SimpleInterval.from_data(lower=0, upper=1)
        self.assertTrue(a.is_empty())
        self.assertTrue(b.is_empty())
        self.assertFalse(c.is_empty())

    def test_complement(self):
        a = SimpleInterval.from_data()
        complement_a = a.complement()
        self.assertEqual(
            complement_a[0],
            SimpleInterval.from_data(
                lower=-float("inf"),
                upper=float("inf"),
                left=Bound.OPEN,
                right=Bound.OPEN,
            ),
        )
        b = SimpleInterval.from_data(lower=0, upper=1)
        complement_b = b.complement()
        self.assertSetEqual(
            {*complement_b},
            {
                SimpleInterval.from_data(
                    lower=-float("inf"), upper=0, left=Bound.OPEN, right=Bound.CLOSED
                ),
                SimpleInterval.from_data(
                    lower=1, upper=float("inf"), left=Bound.CLOSED, right=Bound.OPEN
                ),
            },
        )

    def test_contains(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        self.assertFalse(a.contains(item=0))
        self.assertTrue(a.contains(item=0.5))
        self.assertFalse(a.contains(item=1))
        self.assertFalse(a.contains(item=-1))
        self.assertFalse(a.contains(item=1.1))

    def test_to_json(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = from_json(to_json(a))
        self.assertIsInstance(b, SimpleInterval)
        self.assertEqual(a, b)

    def test_setter(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        a.lower = 0.5
        self.assertEqual(a.lower, 0.5)

    def test_eq(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = SimpleInterval.from_data(lower=0, upper=1)
        self.assertEqual(a, b)

    def test_size(self):
        self.assertEqual(SimpleInterval.from_data(lower=0, upper=2.5).size, 2.5)
        self.assertEqual(
            SimpleInterval.from_data(
                lower=1, upper=1, left=Bound.CLOSED, right=Bound.CLOSED
            ).size,
            0,
        )

    def test_size_of_empty_interval(self):
        self.assertEqual(SimpleInterval.from_data().size, 0)
        self.assertEqual(SimpleInterval.from_data(lower=3, upper=1).size, 0)

    def test_size_of_unbounded_interval(self):
        self.assertEqual(
            SimpleInterval.from_data(lower=0, upper=float("inf")).size, float("inf")
        )


class NearestContainedValueTestCase(unittest.TestCase):
    interval = SimpleInterval.from_data(
        lower=0, upper=1, left=Bound.OPEN, right=Bound.CLOSED
    )

    def test_a_contained_value_is_its_own_nearest(self):
        self.assertEqual(self.interval.nearest_contained_value(value=0.5), 0.5)

    def test_a_value_beyond_an_included_end_is_moved_onto_it(self):
        self.assertEqual(self.interval.nearest_contained_value(value=2.0), 1.0)

    def test_a_value_beyond_an_excluded_end_is_moved_just_inside_it(self):
        nearest = self.interval.nearest_contained_value(value=-1.0)
        self.assertEqual(nearest, math.nextafter(0.0, math.inf))
        self.assertTrue(self.interval.contains(item=nearest))


class IntervalTestCase(unittest.TestCase):
    def test_simplify(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = SimpleInterval.from_data(lower=0.5, upper=1.5)
        c = SimpleInterval.from_data(lower=1.5, upper=2, left=Bound.CLOSED)
        d = SimpleInterval.from_data(lower=3, upper=4)
        a_b = Interval.from_simple_sets(d, a, b, c)
        a_b_simplified = a_b.simplify()
        a_b_simplified_ = Interval.from_simple_sets(
            SimpleInterval.from_data(lower=0, upper=2),
            SimpleInterval.from_data(lower=3, upper=4),
        )
        self.assertEqual(a_b_simplified, a_b_simplified_)

    def test_intersection_with_self(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = SimpleInterval.from_data(lower=0.5, upper=1.5)
        c = SimpleInterval.from_data(lower=1.5, upper=2, left=Bound.CLOSED)
        d = SimpleInterval.from_data(lower=3, upper=4)
        a_d = Interval.from_simple_sets(a, d)
        b_c = Interval.from_simple_sets(b, c)

        intersection_a_d_b_c = a_d.intersection_with(other=b_c)
        intersection_expected = Interval.from_simple_sets(
            SimpleInterval.from_data(lower=0.5, upper=1)
        )
        self.assertEqual(intersection_a_d_b_c, intersection_expected)

    def test_complement(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        d = SimpleInterval.from_data(lower=3, upper=4)
        a_d = Interval.from_simple_sets(a, d)

        complement_a_d = a_d.complement()
        complement_a_d_ = Interval.from_simple_sets(
            SimpleInterval.from_data(
                lower=-float("inf"), upper=0, left=Bound.OPEN, right=Bound.CLOSED
            ),
            SimpleInterval.from_data(
                lower=1, upper=3, left=Bound.CLOSED, right=Bound.CLOSED
            ),
            SimpleInterval.from_data(
                lower=4, upper=float("inf"), left=Bound.CLOSED, right=Bound.OPEN
            ),
        )
        self.assertEqual(complement_a_d, complement_a_d_)

    def test_make_disjoint(self):
        a = SimpleInterval.from_data(
            lower=0, upper=1, left=Bound.CLOSED, right=Bound.CLOSED
        )
        b = SimpleInterval.from_data(
            lower=0.5, upper=1.5, left=Bound.CLOSED, right=Bound.CLOSED
        )
        c = SimpleInterval.from_data(
            lower=1.5, upper=2, left=Bound.CLOSED, right=Bound.CLOSED
        )
        d = SimpleInterval.from_data(
            lower=2, upper=3, left=Bound.CLOSED, right=Bound.CLOSED
        )
        a_b_c_d = Interval.from_simple_sets(a, b, c, d)

        disjoint = a_b_c_d.make_disjoint()

        a_b_c_d_expected = Interval.from_simple_sets(
            SimpleInterval.from_data(
                lower=0, upper=3, left=Bound.CLOSED, right=Bound.CLOSED
            )
        )
        self.assertEqual(disjoint, a_b_c_d_expected)

    def test_union(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = SimpleInterval.from_data(lower=0.5, upper=1.5)
        c = SimpleInterval.from_data(lower=1.5, upper=2, left=Bound.CLOSED)
        d = SimpleInterval.from_data(lower=3, upper=4)
        a_d = Interval.from_simple_sets(a, d)
        b_c = Interval.from_simple_sets(b, c)

        union_a_d_b_c = a_d.union_with(other=b_c)
        union_a_d_b_c_ = Interval.from_simple_sets(
            SimpleInterval.from_data(lower=0, upper=2),
            SimpleInterval.from_data(lower=3, upper=4),
        )
        self.assertSetEqual({*union_a_d_b_c}, {*union_a_d_b_c_})
        self.assertTrue(union_a_d_b_c.is_disjoint())

    def test_to_json(self):
        a = SimpleInterval.from_data(lower=0, upper=1)
        b = Interval.from_simple_sets(a)
        c = from_json(to_json(b))
        self.assertIsInstance(c, Interval)
        self.assertEqual(b, c)

    def test_contained_integers(self):
        a = open(2, 4) | closed_open(4.5, 6)
        self.assertEqual(list(a.contained_integers()), [3, 5])

    def test_size_sums_the_simple_intervals(self):
        a = closed(0, 1) | closed(3, 4.5)
        self.assertEqual(a.size, 2.5)

    def test_size_counts_overlapping_intervals_once(self):
        a = Interval.from_simple_sets(
            SimpleInterval.from_data(lower=0, upper=2),
            SimpleInterval.from_data(lower=1, upper=3),
        )
        self.assertEqual(a.size, 3)

    def test_size_of_the_reals(self):
        self.assertEqual(reals().size, float("inf"))


# %% order of the simple sets


def test_simple_sets_of_an_interval_are_sorted():
    interval = closed(10, 11) | closed(-3, -2) | closed(4, 5) | closed(0, 1)

    lower_bounds = [simple_interval.lower for simple_interval in interval.simple_sets]
    assert lower_bounds == sorted(lower_bounds)


# %% describing an interval in words


def test_an_interval_verbalizes_as_its_bounds_and_unit():
    assert (
        SimpleInterval.from_data(lower=1027.0, upper=1033.0).verbalize(unit="kg/m³")
        == "1027 to 1033 kg/m³"
    )


def test_a_singleton_verbalizes_as_its_value_without_a_unit():
    assert SimpleInterval.from_data(lower=0.24, upper=0.24).verbalize() == "0.24"


# %% bounds keep their precision


def test_a_simple_interval_keeps_the_precision_of_its_bounds():
    simple_interval = SimpleInterval.from_data(lower=0.1, upper=0.3)
    assert (simple_interval.lower, simple_interval.upper) == (0.1, 0.3)


def test_an_interval_keeps_the_precision_of_its_bounds_through_operations():
    interval = closed(0.1, 0.3)
    assert [
        (simple_set.lower, simple_set.upper) for simple_set in (~interval).simple_sets
    ] == [(-math.inf, 0.1), (0.3, math.inf)]


# %% simple intervals are values


def test_setting_a_bound_leaves_an_interval_it_came_from_unchanged():
    interval = closed(0.0, 1.0)
    union = interval | closed(5.0, 6.0)
    union.simple_sets[0].lower = -1.0
    assert interval == closed(0.0, 1.0)


def test_the_difference_of_simple_intervals_is_a_tuple_of_simple_intervals():
    difference = SimpleInterval.from_data(
        lower=0.0, upper=2.0, left=Bound.CLOSED, right=Bound.CLOSED
    ).difference_with(
        other=SimpleInterval.from_data(
            lower=0.5, upper=1.0, left=Bound.CLOSED, right=Bound.CLOSED
        )
    )
    assert difference == (
        SimpleInterval.from_data(
            lower=0.0, upper=0.5, left=Bound.CLOSED, right=Bound.OPEN
        ),
        SimpleInterval.from_data(
            lower=1.0, upper=2.0, left=Bound.OPEN, right=Bound.CLOSED
        ),
    )


def test_simple_intervals_that_differ_only_in_their_borders_hash_differently():
    assert hash(
        SimpleInterval.from_data(
            lower=0.0, upper=1.0, left=Bound.CLOSED, right=Bound.OPEN
        )
    ) != hash(
        SimpleInterval.from_data(
            lower=0.0, upper=1.0, left=Bound.OPEN, right=Bound.CLOSED
        )
    )


def test_a_simple_interval_cannot_be_intersected_with_a_set_element():
    with pytest.raises(ValueError):
        SimpleInterval.from_data(lower=0.0, upper=1.0).intersection_with(
            other=SetElement.from_data(element="red", all_elements=("red",))
        )


if __name__ == "__main__":
    unittest.main()


# %% singletons


def test_a_closed_interval_of_one_value_is_a_singleton():
    assert SimpleInterval.from_data(
        lower=1.0, upper=1.0, left=Bound.CLOSED, right=Bound.CLOSED
    ).is_singleton()


@pytest.mark.parametrize(
    "simple_interval",
    [
        SimpleInterval.from_data(
            lower=1.0, upper=2.0, left=Bound.CLOSED, right=Bound.CLOSED
        ),
        SimpleInterval.from_data(
            lower=1.0, upper=1.0, left=Bound.OPEN, right=Bound.CLOSED
        ),
        SimpleInterval.from_data(
            lower=1.0, upper=1.0, left=Bound.CLOSED, right=Bound.OPEN
        ),
    ],
)
def test_an_interval_of_more_or_no_values_is_not_a_singleton(simple_interval):
    assert not simple_interval.is_singleton()


# %% simple intervals that differ only in their borders


def non_empty_simple_intervals(*, bounds: tuple[float, ...]) -> list[SimpleInterval]:
    """
    :param bounds: The values the intervals may start and end at.
    :return: Every non-empty simple interval between two of the values, with every
        combination of borders.
    """
    simple_intervals = [
        SimpleInterval.from_data(lower=lower, upper=upper, left=left, right=right)
        for lower, upper in itertools.combinations_with_replacement(bounds, 2)
        for left, right in itertools.product(Bound, repeat=2)
    ]
    return [
        simple_interval
        for simple_interval in simple_intervals
        if not simple_interval.is_empty()
    ]


def test_of_two_different_simple_intervals_exactly_one_is_less():
    for first, second in itertools.combinations(
        non_empty_simple_intervals(bounds=(0, 1, 2)), 2
    ):
        assert (first < second) != (second < first), (first, second)


def test_an_interval_holds_simple_intervals_that_differ_only_in_their_borders():
    simple_intervals = non_empty_simple_intervals(bounds=(0, 1))
    assert set(Interval.from_simple_sets(*simple_intervals)) == set(simple_intervals)


def test_operations_on_two_simple_intervals_hold_the_values_they_stand_for():
    values = (0, 0.5, 1, 1.5, 2)
    for first, second in itertools.product(
        non_empty_simple_intervals(bounds=(0, 1, 2)), repeat=2
    ):
        left, right = first.as_composite_set(), second.as_composite_set()
        for value in values:
            in_left, in_right = value in left, value in right
            assert (value in left | right) == (in_left or in_right), (left, right)
            assert (value in left & right) == (in_left and in_right), (left, right)
            assert (value in left - right) == (in_left and not in_right), (left, right)


# %% simplifying simple intervals that lie inside another


@pytest.mark.parametrize(
    "outer, inner",
    [
        (closed_open(0, 4), singleton(2)),
        (closed(0, 4), open(1, 3)),
        (reals(), closed(0, 1)),
        (closed(0, 2), closed_open(1, 2)),
    ],
)
def test_simplifying_drops_a_simple_interval_inside_another(
    outer: Interval, inner: Interval
):
    assert Interval.from_simple_sets(*outer, *inner).simplify() == outer


def test_simplifying_overlapping_simple_intervals_ends_at_the_later_end():
    assert Interval.from_simple_sets(
        *closed_open(0, 2), *closed(1, 2)
    ).simplify() == closed(0, 2)


def test_simplifying_three_simple_intervals_keeps_every_value():
    simple_intervals = [
        simple_interval
        for lower, upper in itertools.combinations(range(5), 2)
        for simple_interval in closed(lower, upper)
    ]
    values = [half_steps / 2 for half_steps in range(9)]
    for chosen in itertools.combinations(simple_intervals, 3):
        interval = Interval.from_simple_sets(*chosen)
        simplified = interval.simplify()
        assert [value in simplified for value in values] == [
            value in interval for value in values
        ], interval
        assert simplified.is_disjoint(), interval


# %% closed ends of nested simple intervals


def test_simplifying_keeps_a_closed_end_beside_an_open_one():
    assert Interval.from_simple_sets(*closed(0, 1), *open(0, 1)).simplify() == closed(
        0, 1
    )


def test_a_union_keeps_the_closed_end_of_a_nested_simple_interval():
    nested = Interval.from_simple_sets(
        *closed_open(0, 4), *closed_open(2, 4), *closed(2, 4)
    )
    assert nested | closed(0, 2) == closed(0, 4)


# %% overlapping simple intervals


def test_the_union_of_overlapping_intervals_keeps_every_value():
    first = Interval.from_simple_sets(*closed(0, 1), *closed(0, 4))
    second = Interval.from_simple_sets(*closed(1, 4), *closed(2, 3))
    assert first | second == closed(0, 4)


def test_a_union_keeps_a_value_where_another_part_ends():
    first = Interval.from_simple_sets(*open(0, 2), *open_closed(1, 4))
    second = Interval.from_simple_sets(*open_closed(1, 2), *singleton(2))
    assert first | second == open_closed(0, 4)
