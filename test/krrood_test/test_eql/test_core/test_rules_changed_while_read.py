"""
Tests of programs that are changed while an evaluation of them is under way, which has
to end with the answers of the program it was started on.
"""

from __future__ import annotations

import gc
import weakref
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import islice

import pytest

from krrood.entity_query_language.core.variable import ExternallySetVariable, Variable
from krrood.entity_query_language.explanation.explanation import explain_inference
from krrood.entity_query_language.factories import (
    add,
    alternative,
    deduced_variable,
    entity,
    inference,
    next_rule,
    or_,
    refinement,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.predicate import symbolic_function
from krrood.entity_query_language.query.query import Query
from krrood.symbol_graph.symbol_graph import Symbol

# %% the program and its changes


@dataclass(kw_only=True)
class LabelledNumbers:
    """
    A program that labels the numbers one to four, all of them as general at first.
    """

    number: Variable[int]
    """
    The number to label.
    """

    label: ExternallySetVariable[str]
    """
    What the rules conclude for the number.
    """

    query: Query
    """
    The query that holds the rules.
    """

    pending_changes: list[Callable[[LabelledNumbers], None]] = field(
        default_factory=list
    )
    """
    The changes that :func:`changes_program` makes when it is called next.
    """

    @classmethod
    def all_general(cls) -> LabelledNumbers:
        """
        :return: The program with its first rule only.
        """
        number = variable(int, domain=[1, 2, 3, 4])
        label = deduced_variable(str)
        query = set_of(number, label).where(number > 0)
        with query:
            add(label, "general")
        return cls(number=number, label=label, query=query)

    def read_labels(self, *, answers: Iterator) -> list[tuple[int, str]]:
        """
        :param answers: Answers of :attr:`query`.
        :return: The number and the label of each.
        """
        return [(answer[self.number], answer[self.label]) for answer in answers]

    def add_rule_for_even_numbers(self, *, add_rule: Callable[..., Query]) -> None:
        """
        :param add_rule: Adds the rule to the rule tree.
        """
        with self.query:
            with add_rule(self.number % 2 == 0):
                add(self.label, "even")


def refine_even_numbers(program: LabelledNumbers) -> None:
    """
    Label the even numbers differently.
    """
    program.add_rule_for_even_numbers(add_rule=refinement)


def add_alternative_and_condition(program: LabelledNumbers) -> None:
    """
    Label the even numbers differently where a new condition of the first rule fails.
    """
    program.add_rule_for_even_numbers(add_rule=alternative)
    program.query.where(program.number > 2)


def add_next_rule(program: LabelledNumbers) -> None:
    """
    Give the even numbers a second label.
    """
    program.add_rule_for_even_numbers(add_rule=next_rule)


def add_condition(program: LabelledNumbers) -> None:
    """
    Label the first three numbers only.
    """
    program.query.where(program.number < 4)


def reverse_order(program: LabelledNumbers) -> None:
    """
    Give the greatest number first.
    """
    program.query.ordered_by(variable=program.number, descending=True)


def limit_to_three(program: LabelledNumbers) -> None:
    """
    Give three answers only.
    """
    program.query.limit(n=3)


@symbolic_function
def changes_program(*, number: int, program: LabelledNumbers) -> bool:
    """
    Make the pending changes of a program.

    :param number: The number that is checked.
    :param program: The program to change.
    :return:``True``, so that this condition holds for every number.
    """
    while program.pending_changes:
        program.pending_changes.pop()(program)
    return True


# %% one evaluation


@pytest.mark.parametrize("number_of_answers_before", [0, 2])
@pytest.mark.parametrize(
    "change",
    [
        refine_even_numbers,
        add_alternative_and_condition,
        add_next_rule,
        add_condition,
        reverse_order,
        limit_to_three,
    ],
)
def test_change_reaches_the_next_evaluation_only(
    change: Callable[[LabelledNumbers], None], number_of_answers_before: int
):
    """
    An evaluation keeps the program it was started on, whether or not an answer was read
    before the change, and the next one gives what the changed program always would.
    """
    program = LabelledNumbers.all_general()
    unchanged_answers = program.read_labels(answers=program.query.evaluate())
    changed_program = LabelledNumbers.all_general()
    change(changed_program)
    changed_answers = changed_program.read_labels(
        answers=changed_program.query.evaluate()
    )

    evaluation = program.query.evaluate()
    answers = list(islice(evaluation, number_of_answers_before))
    change(program)
    answers.extend(evaluation)

    assert program.read_labels(answers=answers) == unchanged_answers
    assert program.read_labels(answers=program.query.evaluate()) == changed_answers
    assert changed_answers != unchanged_answers


@pytest.mark.parametrize("number_of_answers_before", [0, 1])
def test_conclusion_added_to_a_rule_reaches_the_next_evaluation_only(
    number_of_answers_before: int,
):
    """
    A refinement that concludes nothing yet leaves out the numbers it holds for, in an
    evaluation started before its conclusion was written as well.
    """
    program = LabelledNumbers.all_general()
    with program.query:
        with refinement(program.number == 3) as is_three:
            pass
    evaluation = program.query.evaluate()
    answers = list(islice(evaluation, number_of_answers_before))

    with is_three:
        add(program.label, "three")
    answers.extend(evaluation)

    general_answers = [(1, "general"), (2, "general"), (4, "general")]
    assert program.read_labels(answers=answers) == general_answers
    assert (3, "three") in program.read_labels(answers=program.query.evaluate())


def test_rules_of_a_query_without_a_condition_reach_the_next_evaluation_only():
    """
    The first rule of a query that states no condition gives no answers to an evaluation
    under way, also when that one is of a query around it.
    """
    number = variable(int, domain=[1, 2])
    label = deduced_variable(int)
    labels = entity(label)
    labels_of_other_query = entity(variable_from(labels))
    evaluations = [labels.evaluate(), labels_of_other_query.evaluate()]

    with labels:
        add(label, number)

    assert [list(evaluation) for evaluation in evaluations] == [[], []]
    assert labels.tolist() == labels_of_other_query.tolist() == [1, 2]


# %% several evaluations


def test_each_evaluation_under_way_keeps_its_own_version():
    """
    Evaluations started before, between and after two changes, read in turn, each give
    the answers of the program they were started on.
    """
    program = LabelledNumbers.all_general()
    evaluations, expected = [], []
    for change in (add_next_rule, refine_even_numbers, add_condition, limit_to_three):
        expected.append(program.read_labels(answers=program.query.evaluate()))
        evaluations.append(program.query.evaluate())
        change(program)

    answers = [
        [next(evaluation) for evaluation in evaluations],
        *(list(evaluation) for evaluation in evaluations),
    ]

    assert [
        program.read_labels(answers=[first, *others])
        for first, others in zip(answers[0], answers[1:])
    ] == expected


def test_nested_query_reached_after_a_change_has_the_version_of_the_outer_one():
    """
    A query within the condition of another one is first evaluated for the third number,
    and still with the rules it had when the outer evaluation was started.
    """
    source = variable(int, domain=[3, 4])
    target = deduced_variable(int)
    targets = entity(target).where(source > 0)
    with targets:
        add(target, source)
    number = variable(int, domain=[1, 2, 3, 4])
    numbers = entity(number).where(or_(number < 3, number == variable_from(targets)))
    evaluation = numbers.evaluate()
    answers = [next(evaluation)]

    with targets:
        with refinement(source == 4):
            add(target, 0)
    answers.extend(evaluation)

    assert answers == [1, 2, 3, 4]
    assert numbers.tolist() == [1, 2, 3]


def test_threads_keep_the_version_they_started_with(
    frequent_thread_switches: None,
):
    """
    Evaluations read by threads while rules are added each give the answers of the
    program they were started on.
    """
    number_of_rules = 40
    number = variable(int, domain=range(number_of_rules))
    label = deduced_variable(str)
    query = set_of(number, label).where(number >= 0)
    with query:
        add(label, "general")

    with ThreadPoolExecutor(max_workers=4) as executor:
        readings = []
        for refined_number in range(number_of_rules):
            evaluation = query.evaluate()
            readings.append(executor.submit(list, evaluation))
            with query:
                with refinement(number == refined_number):
                    add(label, "refined")

    for number_of_refined, reading in enumerate(readings):
        assert [answer[label] for answer in reading.result()] == [
            "refined" if refined_number < number_of_refined else "general"
            for refined_number in range(number_of_rules)
        ]


# %% programs that change themselves


def test_program_that_changes_itself_for_each_answer_ends_as_it_was_started():
    """
    A rule written for each answer that is read changes none of the answers after it.
    """
    program = LabelledNumbers.all_general()
    labels = []

    for answer in program.query.evaluate():
        labels.append(answer[program.label])
        with program.query:
            with refinement(program.number == answer[program.number] + 1):
                add(program.label, f"after {answer[program.number]}")

    assert labels == ["general"] * 4
    assert program.read_labels(answers=program.query.evaluate()) == [
        (1, "general"),
        (2, "after 1"),
        (3, "after 2"),
        (4, "after 3"),
    ]


def test_condition_that_adds_a_rule_changes_the_next_evaluation_only():
    """
    A rule that is written while a condition of the program itself is being checked
    leaves the evaluation that checks it as it was.
    """
    program = LabelledNumbers.all_general()
    program.pending_changes.append(refine_even_numbers)
    program.query.where(changes_program(number=program.number, program=program))

    labels = [
        [label for _, label in program.read_labels(answers=program.query.evaluate())]
        for _ in range(2)
    ]

    assert labels == [["general"] * 4, ["general", "even", "general", "even"]]


def test_evaluation_started_within_another_one_sees_the_changes_so_far():
    """
    An evaluation of the changed program gives its answers while one of the program
    before the change is under way.
    """
    program = LabelledNumbers.all_general()
    evaluation = program.query.evaluate()
    next(evaluation)
    refine_even_numbers(program)

    changed_answers = program.read_labels(answers=program.query.evaluate())

    assert changed_answers == [(1, "general"), (2, "even"), (3, "general"), (4, "even")]
    assert program.read_labels(answers=evaluation) == [
        (2, "general"),
        (3, "general"),
        (4, "general"),
    ]


# %% explanations


@dataclass(kw_only=True, eq=False)
class Label(Symbol):
    """
    An instance that rules conclude, which can be explained.
    """

    value: int
    """
    The number it is concluded for.
    """


def test_explanation_names_the_rules_of_the_version_that_gave_the_answer():
    """
    An answer is explained by the conditions of its own evaluation, not by the ones the
    rule tree has when it is asked for.
    """
    number = variable(int, domain=[1, 2])
    label = deduced_variable(Label)
    is_positive = number > 0
    labels = entity(label).where(is_positive)
    with labels:
        add(label, inference(Label)(value=number))
    evaluation = labels.evaluate()
    first_label = next(evaluation)

    is_even = number % 2 == 0
    with labels:
        with refinement(is_even):
            add(label, inference(Label)(value=number))
    [second_label] = evaluation
    [_, refined_label] = labels.tolist()

    explained_conditions = [
        [
            condition.condition._id_
            for condition in explanation.get_satisfied_conditions_and_their_bindings()
        ]
        for explanation in map(
            explain_inference, (first_label, second_label, refined_label)
        )
    ]
    assert explained_conditions == [
        [is_positive._id_],
        [is_positive._id_],
        [is_positive._id_, is_even._id_],
    ]


def test_condition_graph_of_an_answer_holds_no_later_rule():
    """
    The graph that explains an answer is of the rules its evaluation read, and that of a
    later answer holds the refinement written in between.
    """
    number = variable(int, domain=[1])
    label = deduced_variable(Label)
    is_even = number % 2 == 0
    labels = entity(label).where(number > 0)
    with labels:
        add(label, inference(Label)(value=number))
    [earlier_label] = labels.tolist()
    with labels:
        with refinement(is_even):
            add(label, inference(Label)(value=number))
    [later_label] = labels.tolist()

    has_refinement = [
        is_even._id_
        in {
            node.data._id_
            for node in explain_inference(answer)
            .condition_graph()
            .expression_node_map.values()
        }
        for answer in (earlier_label, later_label)
    ]

    assert has_refinement == [False, True]


# %% what an evaluation leaves behind


@dataclass(kw_only=True)
class Box:
    """
    An object that a program labels.
    """

    size: int
    """
    How large the box is.
    """


def write_program_and_drop_it() -> weakref.ref[Box]:
    """
    Write a program with two rules that nothing refers to afterwards.

    :return: A reference to the object that the program labels.
    """
    box = Box(size=1)
    labelled_box = variable(Box, domain=[box])
    label = deduced_variable(str)
    labels = set_of(labelled_box, label).where(labelled_box.size > 0)
    with labels:
        add(label, "general")
        with refinement(labelled_box.size > 1):
            add(label, "large")
    return weakref.ref(box)


def test_evaluation_under_way_does_not_keep_the_data_of_a_dropped_program():
    """
    A program written and dropped while another one is read frees its objects.
    """
    evaluation = LabelledNumbers.all_general().query.evaluate()
    next(evaluation)

    reference_to_box = write_program_and_drop_it()
    gc.collect()

    assert reference_to_box() is None


def test_copy_of_an_evaluated_program_gives_the_same_answers():
    """
    What a query keeps for its evaluations is not part of what is copied, neither for
    one that has ended nor for one under way that a change has overtaken.
    """
    number = variable(int, domain=[1, 2])
    label, size = deduced_variable(str), deduced_variable(str)
    labels = set_of(number, label, size).where(number > 0)
    with labels:
        add(label, "general")
    labels.tolist()
    evaluation = labels.evaluate()
    next(evaluation, None)
    with labels:
        add(size, "small")
    labels.tolist()

    duplicate = deepcopy(labels)

    assert [tuple(row.values()) for row in duplicate.tolist()] == [
        (1, "general", "small"),
        (2, "general", "small"),
    ]
