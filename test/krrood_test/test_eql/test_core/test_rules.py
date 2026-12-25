"""
Tests of rule trees: conclusions attached to conditions, refinements, alternatives and
next rules.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor

import pytest

from krrood.entity_query_language.factories import (
    count,
    count_all,
    entity,
    in_,
    variable,
    variable_from,
    and_,
    not_,
    inference,
    an,
    refinement,
    alternative,
    next_rule,
    deduced_variable,
    add,
    set_of,
)
from krrood.entity_query_language.core.variable import Literal
from krrood.entity_query_language.core.base_expressions import (
    OperationResult,
    Selectable,
    SymbolicExpression,
)
from krrood.entity_query_language.evaluation import create_default_evaluation_context
from krrood.entity_query_language.evaluation_context import (
    _evaluation_context_var,
    get_evaluation_context,
    set_evaluation_context,
)
from krrood.entity_query_language.exceptions import (
    LiteralConditionError,
)
from krrood.entity_query_language.predicate import HasType
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rules.conclusion import Add
from krrood.entity_query_language.rules.conclusion_selector import (
    Alternative,
    Refinement,
)
from ...dataset.eql_rule_tree_doc_example import (
    ExampleConnection,
    ExampleView,
    ExampleFixedView,
    ExampleRevoluteView,
)
from ...dataset.semantic_world_like_classes import (
    Container,
    Handle,
    FixedConnection,
    PrismaticConnection,
    Drawer,
    View,
    Door,
    Body,
    RevoluteConnection,
    Wardrobe,
    Cabinet,
)
from ...dataset.stacking_blocks import Surface


def test_generate_drawers_from_direct_condition(handles_and_containers_world):
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    drawers = variable(Drawer, domain=[])
    condition = and_(
        container == fixed_connection.parent,
        handle == fixed_connection.child,
        container == prismatic_connection.child,
    )

    with condition:
        Add(left=drawers, right=inference(Drawer)(handle=handle, container=container))

    assert condition._conditions_root_ is condition

    solutions_gen = condition.evaluate()
    all_solutions = list(solutions_gen)

    assert len(all_solutions) == 2, (
        "Should generate components for two possible drawer."
    )
    assert all(isinstance(d[drawers], Drawer) for d in all_solutions)
    assert all_solutions[0][drawers].handle.name == "Handle3"
    assert all_solutions[0][drawers].container.name == "Container3"
    assert all_solutions[1][drawers].handle.name == "Handle1"
    assert all_solutions[1][drawers].container.name == "Container1"


def test_conditions_root_resolves_for_a_condition_shared_by_two_queries():
    container = variable(Container, domain=[])
    fixed_connection = variable(FixedConnection, domain=[])
    shared_condition = container == fixed_connection.parent

    first_drawers = deduced_variable(Drawer)
    first_query = an(entity(first_drawers).where(shared_condition))
    first_query.build()

    second_drawers = deduced_variable(Drawer)
    second_query = an(entity(second_drawers).where(shared_condition))
    second_query.build()

    assert len(shared_condition._parents_) == 2, (
        "the condition must be a direct child of both queries' Where filters for this "
        "to exercise conditions-root resolution on a genuinely shared node"
    )
    assert shared_condition._conditions_root_ is shared_condition


def test_conditions_root_resolves_for_a_subexpression_shared_by_two_compound_conditions():
    body = variable(Body, domain=[])
    handle = variable(Handle, domain=[])
    fixed_connection = variable(FixedConnection, domain=[])
    shared_subexpression = handle == fixed_connection.child

    first_drawers = deduced_variable(Drawer)
    first_compound = and_(body == fixed_connection.parent, shared_subexpression)
    first_query = an(entity(first_drawers).where(first_compound))
    first_query.build()

    second_drawers = deduced_variable(Drawer)
    second_query = an(
        entity(second_drawers).where(and_(body.size > 1, shared_subexpression))
    )
    second_query.build()

    assert len(shared_subexpression._parents_) == 2, (
        "the subexpression must be a direct child of both queries' AND compounds for "
        "this to exercise conditions-root resolution on a node shared two hops below "
        "its owning filters"
    )
    assert shared_subexpression._conditions_root_ is first_compound, (
        "the subexpression's primary parent was fixed at its first attachment (to "
        "first_compound), so resolution must land on first_query's own AND compound, "
        "never second_query's"
    )


def test_conditions_root_resolves_for_a_rule_condition_reused_as_another_querys_filter():
    body = variable(Body, domain=[])
    handle = variable(Handle, domain=[])
    fixed_connection = variable(FixedConnection, domain=[])
    views = deduced_variable(View)
    query = an(entity(views).where(body == fixed_connection.parent))

    with query:
        Add(left=views, right=inference(Door)(handle=handle, body=body))
        refinement_condition = body.size > 1
        with refinement(refinement_condition):
            Add(left=views, right=inference(Door)(handle=handle, body=body))

    assert len(refinement_condition._parents_) == 1

    other_views = deduced_variable(View)
    other_query = an(entity(other_views).where(refinement_condition))
    other_query.build()

    assert len(refinement_condition._parents_) == 2, (
        "the refinement's condition must also be a direct child of the second query's "
        "Where filter for this to exercise conditions-root resolution on a rule "
        "condition reused outside its own rule tree"
    )
    assert refinement_condition._conditions_root_ is query._conditions_root_, (
        "the refinement condition's primary parent chain was fixed at its first "
        "attachment inside query's own rule tree, so resolution must land on query's "
        "own conditions root (its rule tree's Refinement), never other_query's"
    )


def test_conditions_root_resolves_after_insert_at_clones_an_already_parented_condition():
    body = variable(Body, domain=[])
    handle = variable(Handle, domain=[])
    fixed_connection = variable(FixedConnection, domain=[])

    views = deduced_variable(View)
    query = an(entity(views).where(body == fixed_connection.parent))
    with query:
        Add(left=views, right=inference(Door)(handle=handle, body=body))
    anchor = query._conditions_root_

    other_views = deduced_variable(View)
    other_query = an(entity(other_views).where(handle == fixed_connection.child))
    with other_query:
        Add(left=other_views, right=inference(Door)(handle=handle, body=body))
    already_parented_condition = other_query._conditions_root_

    # This is the live-growth API (the one insert_refinement/insert_alternative call) rather
    # than the with-refinement(...) DSL, so it exercises _node_for_new_position_'s cloning
    # branch directly: already_parented_condition already has a parent (other_query's Where),
    # so insert_at must splice in a clone rather than reusing the node in place.
    new_condition = Refinement.insert_at(already_parented_condition, anchor=anchor)

    assert new_condition is not already_parented_condition
    assert already_parented_condition._conditions_root_ is already_parented_condition, (
        "the original condition must be unaffected by the splice and still resolve "
        "within its own, untouched query"
    )
    assert new_condition._conditions_root_ is query._conditions_root_, (
        "the splice attaches new_condition into query's (the anchor's) own rule tree, "
        "so its primary parent chain must resolve to query's own (now-grown) "
        "conditions root"
    )


def parent_chain_of(expression):
    """
    Walk an expression's primary parents until nothing is left, or until one repeats.

    :param expression: The node to walk up from.
    :return: The nodes walked through, ending either at the graph's root or at the first
        node reached twice, which is what a cycle looks like from here.
    """
    walked = []
    while expression is not None and not any(seen is expression for seen in walked):
        walked.append(expression)
        expression = expression._parent_
    return walked


def test_splicing_beside_a_condition_the_new_branch_wraps_leaves_the_branch_alone():
    """
    A rule's condition can be the very node another rule's condition wraps, since
    reading an attribute answers with the same node every time.

    The anchor then has a parent inside the branch being spliced in, and re-pointing
    that parent at the splice is what would make the branch hold what holds it.
    """
    drawer = variable(Drawer, domain=[])
    correct = drawer.correct
    incorrect = not_(drawer.correct)
    drawers = deduced_variable(Drawer)
    query = an(entity(drawers).where(correct))
    query.build()

    Alternative.insert_at(incorrect, anchor=query._conditions_root_)

    assert any(child is correct for child in incorrect._children_), (
        "the branch being spliced in still reads the attribute it was written over, "
        "rather than the node it was spliced beside"
    )


def test_a_rule_whose_condition_the_next_rule_wraps_is_still_answered():
    """
    Both rules are reachable and answer, which is the whole point of splicing the second
    one in beside the first.
    """
    handle = Handle(name="Handle1")
    container = Container(name="Container1")
    drawer = variable(
        Drawer,
        domain=[
            Drawer(handle=handle, container=container, correct=True),
            Drawer(handle=handle, container=container, correct=False),
        ],
    )
    cupboard = variable(Container, domain=[container])
    correct = drawer.correct
    # Written before the query, so the attribute's first parent is this branch rather
    # than the rule tree -- which is what the splice must not mistake for its own edge.
    incorrect = not_(drawer.correct)
    views = deduced_variable(View)
    query = an(entity(views).where(correct))
    with query:
        add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
    query.build()

    spliced = Alternative.insert_at(incorrect, anchor=query._conditions_root_)
    with spliced:
        add(
            views,
            inference(Wardrobe)(
                handle=drawer.handle, body=drawer.container, container=cupboard
            ),
        )

    assert parent_chain_of(correct)[-1]._parent_ is None, (
        "the splice must leave a graph whose parents run out at a root, rather than "
        "one where walking up from a rule's condition comes back to it"
    )
    assert {type(view) for view in query.tolist()} == {Door, Wardrobe}


def test_generate_drawers_from_query(handles_and_containers_world):
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    drawers = deduced_variable(Drawer)
    query = an(
        entity(drawers).where(
            container == fixed_connection.parent,
            handle == fixed_connection.child,
            container == prismatic_connection.child,
        )
    )

    with query:
        Add(left=drawers, right=inference(Drawer)(handle=handle, container=container))

    solutions = query.evaluate()
    all_solutions = list(solutions)

    assert len(all_solutions) == 2, (
        "Should generate components for two possible drawer."
    )
    assert all(isinstance(d, Drawer) for d in all_solutions)
    assert all_solutions[0].handle.name == "Handle3"
    assert all_solutions[0].container.name == "Container3"
    assert all_solutions[1].handle.name == "Handle1"
    assert all_solutions[1].container.name == "Container1"


def test_rule_tree_with_a_refinement(doors_and_drawers_world):
    world = doors_and_drawers_world
    body = variable(Body, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    drawers_and_doors = deduced_variable(View)
    query = an(
        entity(drawers_and_doors).where(
            body == fixed_connection.parent,
            handle == fixed_connection.child,
        )
    )

    with query:
        Add(
            left=drawers_and_doors,
            right=inference(Drawer)(handle=handle, container=body),
        )
        with refinement(body.size > 1):
            Add(left=drawers_and_doors, right=inference(Door)(handle=handle, body=body))

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer and 1 door."
    assert isinstance(all_solutions[0], Door)
    assert all_solutions[0].handle.name == "Handle2"
    assert all_solutions[0].body.name == "Body2"
    assert isinstance(all_solutions[1], Drawer)
    assert all_solutions[1].handle.name == "Handle4"
    assert all_solutions[1].container.name == "Body4"
    assert isinstance(all_solutions[2], Drawer)
    assert all_solutions[2].handle.name == "Handle1"
    assert all_solutions[2].container.name == "Container1"


def test_rule_tree_with_multiple_refinements(doors_and_drawers_world):
    world = doors_and_drawers_world
    body = variable(Body, domain=world.bodies)
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views).where(
            body == fixed_connection.parent,
            handle == fixed_connection.child,
        )
    )

    with query:
        Add(left=views, right=inference(Drawer)(handle=handle, container=body))
        with refinement(body.size > 1):
            Add(left=views, right=inference(Door)(handle=handle, body=body))
            with alternative(
                body == revolute_connection.child,
                container == revolute_connection.parent,
            ):
                Add(
                    left=views,
                    right=inference(Wardrobe)(
                        handle=handle, body=body, container=container
                    ),
                )

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer, 1 door and 1 wardrobe."
    assert isinstance(all_solutions[0], Door)
    assert all_solutions[0].handle.name == "Handle2"
    assert all_solutions[0].body.name == "Body2"
    assert isinstance(all_solutions[1], Wardrobe)
    assert all_solutions[1].handle.name == "Handle4"
    assert all_solutions[1].container.name == "Container2"
    assert all_solutions[1].body.name == "Body4"
    assert isinstance(all_solutions[2], Drawer)
    assert all_solutions[2].handle.name == "Handle1"
    assert all_solutions[2].container.name == "Container1"


def test_rule_tree_with_an_alternative(doors_and_drawers_world):
    """
    An alternative concludes a door for the handle and body pairs the drawer rule does
    not hold for.
    """
    world = doors_and_drawers_world
    body = variable(Body, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views)
        .where(
            body == fixed_connection.parent,
            handle == fixed_connection.child,
        )
        .distinct()
    )

    with query:
        Add(left=views, right=inference(Drawer)(handle=handle, container=body))
        with alternative(
            body == revolute_connection.parent, handle == revolute_connection.child
        ):
            Add(left=views, right=inference(Door)(handle=handle, body=body))

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 4, "Should generate 3 drawers, 1 door"
    solution_set = {
        (
            type(solution),
            solution.handle.name,
            (solution.body if isinstance(solution, Door) else solution.container).name,
        )
        for solution in all_solutions
    }
    assert solution_set == {
        (Drawer, "Handle2", "Body2"),
        (Door, "Handle3", "Body3"),
        (Drawer, "Handle4", "Body4"),
        (Drawer, "Handle1", "Container1"),
    }


def test_rule_tree_with_multiple_alternatives(doors_and_drawers_world):
    world = doors_and_drawers_world
    body = variable(Body, domain=world.bodies)
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views)
        .where(
            body == fixed_connection.parent,
            handle == fixed_connection.child,
            body == prismatic_connection.child,
        )
        .distinct()
    )

    with query:
        Add(left=views, right=inference(Drawer)(handle=handle, container=body))
        with alternative(
            revolute_connection.parent == body, revolute_connection.child == handle
        ):
            Add(left=views, right=inference(Door)(handle=handle, body=body))
        with alternative(
            fixed_connection.parent == body,
            fixed_connection.child == handle,
            body == revolute_connection.child,
            container == revolute_connection.parent,
        ):
            Add(
                left=views,
                right=inference(Wardrobe)(
                    handle=handle, body=body, container=container
                ),
            )

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer, 1 door and 1 wardrobe."
    expected_solution_set = {
        (Door, "Handle3", "Body3"),
        (Drawer, "Handle1", "Container1"),
        (Wardrobe, "Handle4", "Body4", "Container2"),
    }
    solution_set = set()
    for s in all_solutions:
        if isinstance(s, Door):
            solution_set.add((Door, s.handle.name, s.body.name))
        elif isinstance(s, Drawer):
            solution_set.add((Drawer, s.handle.name, s.container.name))
        elif isinstance(s, Wardrobe):
            solution_set.add((Wardrobe, s.handle.name, s.body.name, s.container.name))
    assert expected_solution_set == solution_set


def test_rule_tree_with_multiple_alternatives_optimized(doors_and_drawers_world):
    world = doors_and_drawers_world
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views)
        .where(
            HasType(variable=fixed_connection.child, types_=Handle),
            fixed_connection.parent == prismatic_connection.child,
        )
        .distinct()
    )

    with query:
        Add(
            left=views,
            right=inference(Drawer)(
                handle=fixed_connection.child, container=fixed_connection.parent
            ),
        )
        with alternative(HasType(variable=revolute_connection.child, types_=Handle)):
            Add(
                left=views,
                right=inference(Door)(
                    handle=revolute_connection.child, body=revolute_connection.parent
                ),
            )
        with alternative(
            fixed_connection,
            fixed_connection.parent == revolute_connection.child,
            HasType(variable=revolute_connection.parent, types_=Container),
        ):
            Add(
                left=views,
                right=inference(Wardrobe)(
                    handle=fixed_connection.child,
                    body=fixed_connection.parent,
                    container=revolute_connection.parent,
                ),
            )

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer, 1 door and 1 wardrobe."
    expected_solution_set = {
        (Door, "Handle3", "Body3"),
        (Drawer, "Handle1", "Container1"),
        (Wardrobe, "Handle4", "Body4", "Container2"),
    }
    solution_set = set()
    for s in all_solutions:
        if isinstance(s, Door):
            solution_set.add((Door, s.handle.name, s.body.name))
        elif isinstance(s, Drawer):
            solution_set.add((Drawer, s.handle.name, s.container.name))
        elif isinstance(s, Wardrobe):
            solution_set.add((Wardrobe, s.handle.name, s.body.name, s.container.name))
    assert expected_solution_set == solution_set


def test_rule_tree_with_multiple_alternatives_better_rule_tree(doors_and_drawers_world):
    world = doors_and_drawers_world
    body = variable(Body, domain=world.bodies)
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views)
        .where(
            body == fixed_connection.parent,
            handle == fixed_connection.child,
        )
        .distinct()
    )

    with query:
        with refinement(prismatic_connection.child == body):
            Add(left=views, right=inference(Drawer)(handle=handle, container=body))
            with alternative(
                body == revolute_connection.child,
                container == revolute_connection.parent,
            ):
                Add(
                    left=views,
                    right=inference(Wardrobe)(
                        handle=handle, body=body, container=container
                    ),
                )
        with alternative(
            revolute_connection.parent == body, revolute_connection.child == handle
        ):
            Add(left=views, right=inference(Door)(handle=handle, body=body))

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer, 1 door and 1 wardrobe."
    expected_solution_set = {
        (Door, "Handle3", "Body3"),
        (Drawer, "Handle1", "Container1"),
        (Wardrobe, "Handle4", "Body4", "Container2"),
    }
    solution_set = set()
    for s in all_solutions:
        if isinstance(s, Door):
            solution_set.add((Door, s.handle.name, s.body.name))
        elif isinstance(s, Drawer):
            solution_set.add((Drawer, s.handle.name, s.container.name))
        elif isinstance(s, Wardrobe):
            solution_set.add((Wardrobe, s.handle.name, s.body.name, s.container.name))
    assert expected_solution_set == solution_set


def test_rule_tree_with_multiple_alternatives_better_rule_tree_optimized(
    doors_and_drawers_world,
):
    world = doors_and_drawers_world
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    revolute_connection = variable(RevoluteConnection, domain=world.connections)
    views = deduced_variable(View)
    query = an(
        entity(views)
        .where(
            HasType(variable=fixed_connection.child, types_=Handle),
        )
        .distinct()
    )

    with query:
        with refinement(prismatic_connection.child == fixed_connection.parent):
            Add(
                left=views,
                right=inference(Drawer)(
                    handle=fixed_connection.child, container=fixed_connection.parent
                ),
            )
            with alternative(
                fixed_connection.parent == revolute_connection.child,
                HasType(variable=revolute_connection.parent, types_=Container),
            ):
                Add(
                    left=views,
                    right=inference(Wardrobe)(
                        handle=fixed_connection.child,
                        body=fixed_connection.parent,
                        container=revolute_connection.parent,
                    ),
                )
        with next_rule(HasType(variable=revolute_connection.child, types_=Handle)):
            Add(
                left=views,
                right=inference(Door)(
                    handle=revolute_connection.child, body=revolute_connection.parent
                ),
            )

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 3, "Should generate 1 drawer, 1 door and 1 wardrobe."
    expected_solution_set = {
        (Door, "Handle3", "Body3"),
        (Drawer, "Handle1", "Container1"),
        (Wardrobe, "Handle4", "Body4", "Container2"),
    }
    solution_set = set()
    for s in all_solutions:
        if isinstance(s, Door):
            solution_set.add((Door, s.handle.name, s.body.name))
        elif isinstance(s, Drawer):
            solution_set.add((Drawer, s.handle.name, s.container.name))
        elif isinstance(s, Wardrobe):
            solution_set.add((Wardrobe, s.handle.name, s.body.name, s.container.name))
    assert expected_solution_set == solution_set


def test_rule_with_grouped_by(inferred_cabinets_world):
    world = inferred_cabinets_world
    drawer = variable(Drawer, world.views)
    prismatic_connection = variable(PrismaticConnection, world.connections)
    cabinets = (
        entity(
            inference(Cabinet)(
                container=prismatic_connection.parent,
                drawers=drawer,
            )
        )
        .where(prismatic_connection.child == drawer.container)
        .grouped_by(prismatic_connection.parent)
        .tolist()
    )
    assert len(cabinets) == 2
    assert cabinets[0].container.name == "Container2"
    assert len(cabinets[0].drawers) == 2
    assert {d.handle.name for d in cabinets[0].drawers} == {"Handle1", "Handle3"}
    assert cabinets[1].container.name == "Container4"
    assert len(cabinets[1].drawers) == 1
    assert cabinets[1].drawers[0].handle.name == "Handle3"


@pytest.fixture
def rule_tree_doc_example_connections():
    return [
        ExampleConnection(type_code=1, name="c1"),
        ExampleConnection(type_code=2, name="c2"),
        ExampleConnection(type_code=3, name="c3"),
        ExampleConnection(type_code=4, name="m4"),
    ]


@pytest.mark.parametrize(
    ["alternative_code", "result_set"],
    [
        (
            2,
            og_set := {
                ExampleFixedView(connection=ExampleConnection(type_code=1, name="c1")),
                ExampleView(connection=ExampleConnection(type_code=2, name="c2")),
                ExampleView(connection=ExampleConnection(type_code=3, name="c3")),
            },
        ),
        (
            4,
            og_set
            | {
                ExampleRevoluteView(
                    connection=ExampleConnection(type_code=4, name="m4")
                )
            },
        ),
    ],
)
def test_doc_example(rule_tree_doc_example_connections, alternative_code, result_set):
    c = variable(ExampleConnection, domain=rule_tree_doc_example_connections)
    view = deduced_variable(ExampleView)

    # 1. Base query
    query = entity(view).where(c.name.startswith("c"))

    # 2. Rule Tree definition
    with query:
        # Default case:
        add(view, inference(ExampleView)(connection=c))

        # If type_code is 1, it's a ExampleFixedView
        with refinement(c.type_code == 1):
            add(view, inference(ExampleFixedView)(connection=c))

        # Otherwise, if type_code is 'alternative_code`, it's a ExampleRevoluteView
        with alternative(c.type_code == alternative_code):
            add(view, inference(ExampleRevoluteView)(connection=c))

    # 3. Execution
    results = query.tolist()
    assert len(results) == len(result_set)
    assert set(results) == result_set


def test_conclusions_of_type_returns_matching_conclusions(handles_and_containers_world):
    """
    ``conclusions_of_type`` returns the attached conclusions of the requested subtype.
    """
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    prismatic_connection = variable(PrismaticConnection, domain=world.connections)
    drawers = variable(Drawer, domain=[])
    condition = and_(
        container == fixed_connection.parent,
        handle == fixed_connection.child,
        container == prismatic_connection.child,
    )

    with condition:
        added = Add(
            left=drawers, right=inference(Drawer)(handle=handle, container=container)
        )

    assert condition.conclusions_of_type(conclusion_type=Add) == [added]


def test_conclusions_of_type_is_empty_without_matching_conclusions(
    handles_and_containers_world,
):
    """
    ``conclusions_of_type`` returns an empty list on an expression with no such
    conclusions.
    """
    world = handles_and_containers_world
    fixed_connection = variable(FixedConnection, domain=world.connections)

    assert fixed_connection.conclusions_of_type(conclusion_type=Add) == []


def test_unwrapped_value_strips_literal_wrapper(handles_and_containers_world):
    """
    ``unwrapped_value`` returns the raw value behind a :class:`Literal` right-hand side.
    """
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    drawers = variable(Drawer, domain=[])
    literal = Literal(_value_="drawer-value")
    condition = container == container

    with condition:
        added = Add(left=drawers, right=literal)

    assert added.unwrapped_value == "drawer-value"


def test_unwrapped_value_returns_non_literal_right_unchanged(
    handles_and_containers_world,
):
    """
    ``unwrapped_value`` returns the right-hand expression unchanged when it is not a
    literal.
    """
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    drawers = variable(Drawer, domain=[])
    condition = container == container

    with condition:
        conclusion_value = inference(Drawer)(handle=handle, container=container)
        added = Add(left=drawers, right=conclusion_value)

    assert added.unwrapped_value is conclusion_value


def test_rule_tree_anchors_when_where_condition_is_reused_in_a_sibling():
    """
    A node used as the bare WHERE condition and reused inside a sibling branch must
    still anchor.

    ``drawer.correct`` is a shared node: it is the WHERE condition and also appears in
    the ``alternative`` condition ``drawer.correct == False``. Building that comparator
    adds it as an extra parent of the shared node. Its primary ``_parent_`` must stay
    the structural (WHERE) parent so rule-tree splicing still finds the anchor; when the
    reuse overwrote ``_parent_`` the splice navigated from the comparator instead and
    failed.
    """
    correct_drawer = Drawer(
        handle=Handle(name="Handle1"),
        container=Container(name="Container1"),
        correct=True,
    )
    incorrect_drawer = Drawer(
        handle=Handle(name="Handle2"),
        container=Container(name="Container2"),
        correct=False,
    )
    drawer = variable(Drawer, domain=[correct_drawer, incorrect_drawer])
    views = deduced_variable(View)
    query = an(entity(views).where(drawer.correct))

    with query:
        add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
        with alternative(drawer.correct == False):
            add(views, inference(Door)(handle=drawer.handle, body=drawer.container))

    all_solutions = list(query.evaluate())
    assert len(all_solutions) == 2, (
        "The base branch and its reused-condition alternative must both fire."
    )
    assert {(door.handle.name, door.body.name) for door in all_solutions} == {
        ("Handle1", "Container1"),
        ("Handle2", "Container2"),
    }


# %% shared-anchor splice parentage


def test_splice_keeps_an_earlier_branchs_comparator_operand_intact():
    """
    Splicing under a shared anchor must not rewire an unrelated earlier operand.

    ``drawer.correct`` is a shared-identity singleton. Using it first inside
    ``alternative(drawer.correct == False)`` makes that ``Comparator`` its primary
    ``_parent_``, so a nested refinement anchored on the later bare
    ``refinement(drawer.correct)`` must splice above the parent that branch owns it by,
    not above the comparator.
    """
    drawer = variable(Drawer, domain=[])
    views = deduced_variable(View)
    query = an(entity(views).where(drawer.container))

    with query:
        add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
        with alternative(drawer.correct == False) as earlier_comparator:
            add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
        with refinement(drawer.correct):
            add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
            with refinement(drawer.handle):
                add(views, inference(Door)(handle=drawer.handle, body=drawer.container))

    assert earlier_comparator.left is drawer.correct


def test_nested_refinement_fires_when_its_anchor_was_attached_in_an_earlier_branch():
    """
    A refinement nested under a reused anchor must stay in the rule tree and fire.

    The splice that drags the nested branch above an earlier sibling's comparator
    detaches it from the rule tree, so its conclusion never replaces the one it refines.
    """
    correct_drawer = Drawer(
        handle=Handle(name="Handle1"),
        container=Container(name="Container1"),
        correct=True,
    )
    incorrect_drawer = Drawer(
        handle=Handle(name="Handle2"),
        container=Container(name="Container2"),
        correct=False,
    )
    drawer = variable(Drawer, domain=[correct_drawer, incorrect_drawer])
    views = deduced_variable(View)
    query = an(entity(views).where(drawer.container))

    with query:
        add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
        with alternative(drawer.correct == False):
            add(views, inference(Door)(handle=drawer.handle, body=drawer.container))
        with refinement(drawer.correct):
            add(
                views,
                inference(Drawer)(handle=drawer.handle, container=drawer.container),
            )
            with refinement(drawer.handle.name == "Handle1"):
                add(views, inference(Cabinet)(container=drawer.container))

    all_solutions = list(query.evaluate())

    assert any(isinstance(view, Cabinet) for view in all_solutions)


def test_conclusions_fire_without_an_active_evaluation_context(
    handles_and_containers_world,
):
    """
    A conclusion must still fire when no ``EvaluationContext`` is active.

    ``_evaluate_conclusions_and_update_bindings_`` is normally only reached from inside
    ``_evaluate_``, which has already set one up. But real-world callers can drive
    evaluation from a code path where no context was ever created for the current thread
    (for example, resuming a query from a thread that does not share the caller's
    ``contextvars.Context`` -- Python's ``ContextVar`` values do not propagate into a
    plain ``threading.Thread`` by default). This calls the raw, double-underscore
    ``_evaluate__`` directly (bypassing ``_evaluate_``'s context setup entirely) to
    prove the conclusion-firing check falls back to a purely structural one instead of
    assuming a context always exists.
    """
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    drawers = variable(Drawer, domain=[])
    condition = and_(
        container == fixed_connection.parent,
        handle == fixed_connection.child,
    )

    with condition:
        Add(left=drawers, right=inference(Drawer)(handle=handle, container=container))

    assert condition._conditions_root_ is condition

    raw_result = next(
        result
        for result in condition._evaluate__(sources=OperationResult(bindings={}))
        if not result.is_false
    )

    processed_result = condition._evaluate_conclusions_and_update_bindings_(
        current_result=raw_result
    )

    assert drawers._id_ in processed_result.bindings
    assert isinstance(processed_result.bindings[drawers._id_], Drawer)


# %% evaluation stopped before its end


def build_rule_tree_of_two_rules(
    *, add_rule: Callable[..., Query], second_rule_shares_the_variable: bool
) -> Query:
    """
    :param add_rule: Adds the second rule to the rule tree.
    :param second_rule_shares_the_variable: Whether the second rule concludes for the
        variable the first one concludes for, instead of for one of its own.
    :return: A rule tree over two connections, whose second rule holds for the second
        of them only.
    """
    connections = [
        ExampleConnection(type_code=type_code, name=f"c{type_code}")
        for type_code in range(1, 3)
    ]
    connection = variable(ExampleConnection, domain=connections)
    connection_of_second_rule = (
        connection
        if second_rule_shares_the_variable
        else variable(ExampleConnection, domain=connections)
    )
    view = deduced_variable(ExampleView)
    first_condition = (
        connection.type_code <= 2
        if add_rule is refinement
        else connection.type_code == 1
    )
    rule_tree = entity(view).where(first_condition)
    with rule_tree:
        add(view, inference(ExampleView)(connection=connection))
        with add_rule(connection_of_second_rule.type_code == 2):
            add(
                view,
                inference(ExampleFixedView)(connection=connection_of_second_rule),
            )
    return rule_tree


@pytest.mark.parametrize("number_of_results_read", [1, 2])
@pytest.mark.parametrize(
    ["add_rule", "second_rule_shares_the_variable"],
    [(refinement, True), (alternative, True), (alternative, False), (next_rule, True)],
    ids=["refinement", "alternative", "alternative_over_another_variable", "next_rule"],
)
def test_rule_tree_stopped_before_its_end_concludes_the_same_afterwards(
    add_rule: Callable[..., Query],
    second_rule_shares_the_variable: bool,
    number_of_results_read: int,
):
    """
    Reading only some results of a rule tree changes nothing for its next evaluation.
    """
    rule_tree = build_rule_tree_of_two_rules(
        add_rule=add_rule,
        second_rule_shares_the_variable=second_rule_shares_the_variable,
    )
    expected = [
        ExampleView(connection=ExampleConnection(type_code=1, name="c1")),
        ExampleFixedView(connection=ExampleConnection(type_code=2, name="c2")),
    ]

    stopped_evaluation = rule_tree.evaluate()
    results_read = list(itertools.islice(stopped_evaluation, number_of_results_read))
    stopped_evaluation.close()

    assert results_read == expected[:number_of_results_read]
    assert rule_tree.tolist() == expected


@pytest.mark.parametrize("add_rule", [refinement, next_rule])
def test_conclusion_equal_to_one_concluded_before_can_be_added_later(
    add_rule: Callable[..., Query],
):
    """
    A conclusion added to a rule tree counts the same whether the rule tree, which has
    another rule with an equal conclusion, was evaluated before or not.
    """
    connections = [
        ExampleConnection(type_code=type_code, name=f"c{type_code}")
        for type_code in range(1, 3)
    ]
    concluded_view = ExampleView(connection=connections[0])
    results = []
    for is_evaluated_before in (False, True):
        connection = variable(ExampleConnection, domain=connections)
        view = deduced_variable(ExampleView)
        rule_tree = entity(view).where(connection.type_code > 0)
        with rule_tree:
            with add_rule(connection.type_code > 1):
                add(view, concluded_view)
        if is_evaluated_before:
            rule_tree.tolist()
        with rule_tree:
            add(view, concluded_view)
        results.append(rule_tree.tolist())

    expected_result, result_after_an_evaluation = results
    assert concluded_view in expected_result
    assert result_after_an_evaluation == expected_result


# %% several evaluations of one rule tree at the same time


def build_rule_tree_over_numbers(
    *, add_rule: Callable[..., Query], numbers: Iterable[int]
) -> Query:
    """
    :param add_rule: Adds the second rule to the rule tree.
    :param numbers: The numbers the rule tree concludes for.
    :return: A rule tree whose second rule holds for the even numbers and whose first
        rule holds for all numbers, or for the odd ones if the second is an alternative.
    """
    number = variable(int, domain=list(numbers))
    view = deduced_variable(ExampleView)
    is_even = number % 2 == 0
    rule_tree = entity(view).where(
        number % 2 == 1 if add_rule is alternative else number > 0
    )
    with rule_tree:
        add(view, inference(ExampleView)(connection=number))
        with add_rule(is_even):
            add(view, inference(ExampleFixedView)(connection=number))
    return rule_tree


@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
def test_evaluations_read_in_turn_conclude_the_same_as_one_alone(
    add_rule: Callable[..., Query],
):
    """
    Reading two evaluations of one rule tree in turn gives each the results it has when
    read alone.
    """
    rule_tree = build_rule_tree_over_numbers(add_rule=add_rule, numbers=range(1, 6))
    expected = rule_tree.tolist()

    pairs = list(itertools.zip_longest(rule_tree.evaluate(), rule_tree.evaluate()))

    assert ExampleFixedView(connection=2) in expected
    assert pairs == list(zip(expected, expected))


@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
def test_threads_evaluating_one_rule_tree_conclude_the_same_as_one_alone(
    add_rule: Callable[..., Query], frequent_thread_switches: None
):
    """
    Threads that evaluate one rule tree at the same time all get the results of a single
    evaluation.
    """
    number_of_threads = 4
    rule_tree = build_rule_tree_over_numbers(add_rule=add_rule, numbers=range(1, 101))
    expected = rule_tree.tolist()

    with ThreadPoolExecutor(max_workers=number_of_threads) as executor:
        evaluations = [
            executor.submit(rule_tree.tolist) for _ in range(number_of_threads)
        ]

    assert [evaluation.result() for evaluation in evaluations] == (
        [expected] * number_of_threads
    )


# %% rule tree written in several blocks


@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
def test_base_conclusion_can_be_added_after_the_other_rules(
    add_rule: Callable[..., Query],
):
    """
    A conclusion added in a second block over the query is that of its first rule, as if
    it had been written in the first block, before the other rules.
    """
    numbers = variable(int, domain=[1, 2, 3])
    rule_trees = []
    for base_conclusion_is_added_later in (False, True):
        view = deduced_variable(ExampleView)
        base_condition = numbers < 3 if add_rule is alternative else numbers > 0
        rule_tree = entity(view).where(base_condition)
        base_conclusion = inference(ExampleView)(connection=numbers)
        with rule_tree:
            if not base_conclusion_is_added_later:
                add(view, base_conclusion)
            with add_rule(numbers >= 2):
                add(view, inference(ExampleFixedView)(connection=numbers))
        if base_conclusion_is_added_later:
            with rule_tree:
                add(view, base_conclusion)
        rule_trees.append(rule_tree)
    written_in_one_block, written_in_two_blocks = rule_trees

    expected = written_in_one_block.tolist()

    assert ExampleView(connection=1) in expected
    assert ExampleFixedView(connection=3) in expected
    assert written_in_two_blocks.tolist() == expected
    assert written_in_two_blocks.tolist() == expected


# %% several refinements of one rule


def test_rule_with_two_refinements_concludes_once_for_each_object():
    """
    An object gets one conclusion, whichever of the refinements of a rule hold for it.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(numbers > 0)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with refinement(numbers == 2):
            add(view, inference(ExampleFixedView)(connection=numbers))
        with refinement(numbers == 3):
            add(view, inference(ExampleRevoluteView)(connection=numbers))

    assert rule_tree.tolist() == [
        ExampleView(connection=1),
        ExampleFixedView(connection=2),
        ExampleRevoluteView(connection=3),
    ]


def test_rule_refined_twice_after_evaluations_gives_each_selected_object_once():
    """
    Each refinement is inserted at the first rule after the rules so far were evaluated,
    and changes what is concluded for an object but not how often it is selected.
    """
    connections = [
        ExampleConnection(type_code=type_code, name=f"c{type_code}")
        for type_code in range(1, 5)
    ]
    connection = variable(ExampleConnection, domain=connections)
    label = deduced_variable(str)
    first_rule = connection.type_code > 0
    rule_tree = set_of(connection, label).where(first_rule)
    with rule_tree:
        add(label, "general")

    labels = [[row[label] for row in rule_tree.tolist()]]
    for refined_type_codes, refined_label in (([3, 4], "high"), ([2, 3], "middle")):
        condition = in_(connection.type_code, refined_type_codes)
        with Refinement.insert_at(condition, anchor=first_rule):
            add(label, refined_label)
        labels.append([row[label] for row in rule_tree.tolist()])

    assert labels == [
        ["general", "general", "general", "general"],
        ["general", "general", "high", "high"],
        ["general", "middle", "high", "high"],
    ]


def test_rule_with_a_refinement_gives_each_selected_object_once():
    """
    An object the refinement does not hold for is selected once, with what the refined
    rule concludes for it.
    """
    connections = [
        ExampleConnection(type_code=type_code, name=f"c{type_code}")
        for type_code in range(1, 4)
    ]
    connection = variable(ExampleConnection, domain=connections)
    rule_tree = set_of(connection, connection.name).where(connection.type_code > 0)
    with rule_tree:
        add(connection.name, "general")
        with refinement(connection.type_code == 2):
            add(connection.name, "special")

    assert [
        (row[connection].type_code, row[connection.name]) for row in rule_tree.tolist()
    ] == [(1, "general"), (2, "special"), (3, "general")]


def test_alternative_to_a_refined_rule_concludes_only_where_the_rule_does_not_hold():
    """
    A refinement that does not hold for an object leaves the refined rule in place, so
    an alternative to that rule does not apply to the object, also when the conclusions
    do not name it.
    """
    numbers = variable(int, domain=[1, 2, 3])
    concluded = deduced_variable(str)
    rule_tree = set_of(numbers, concluded).where(numbers > 1)
    with rule_tree:
        add(concluded, "general")
        with refinement(numbers == 2):
            add(concluded, "special")
        with alternative(numbers <= 3):
            add(concluded, "other")

    assert sorted((row[numbers], row[concluded]) for row in rule_tree.tolist()) == [
        (1, "other"),
        (2, "special"),
        (3, "general"),
    ]


# %% refinement of a variable the refined rule's condition does not mention


def test_refinement_keeps_the_objects_it_does_not_hold_for():
    """
    A refinement replaces the refined conclusion only for the objects it holds for, also
    when the refined rule's own condition does not mention them.
    """
    numbers = variable(int, domain=[1, 2, 3])
    switch = variable(bool, domain=[True])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(switch == True)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with refinement(numbers > 1):
            add(view, inference(ExampleFixedView)(connection=numbers))

    assert rule_tree.tolist() == [
        ExampleView(connection=1),
        ExampleFixedView(connection=2),
        ExampleFixedView(connection=3),
    ]


def test_refinement_by_an_unrelated_variable_concludes_once_for_each_of_its_values():
    """
    A refinement whose condition and conclusion do not mention the object the refined
    rule concludes for is not repeated for each of those objects.
    """
    numbers = variable(int, domain=[1, 2, 3])
    other_numbers = variable(int, domain=[7, 8])
    switch = variable(bool, domain=[True])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(switch == True)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with refinement(other_numbers > 1):
            add(view, inference(ExampleFixedView)(connection=other_numbers))

    assert rule_tree.tolist() == [
        ExampleFixedView(connection=7),
        ExampleFixedView(connection=8),
    ]


@pytest.mark.parametrize("target", ["attribute", "deduced_variable"])
def test_refinement_keeps_the_selected_objects_no_conclusion_value_names(target: str):
    """
    A selected object keeps the refined conclusion where the refinement does not hold
    for it, also when the concluded value is the same for all objects.
    """
    connections = [
        ExampleConnection(type_code=type_code, name="unnamed")
        for type_code in range(1, 4)
    ]
    connection = variable(ExampleConnection, domain=connections)
    switch = variable(bool, domain=[True])
    concluded = connection.name if target == "attribute" else deduced_variable(str)
    rule_tree = set_of(connection, concluded).where(switch == True)
    with rule_tree:
        add(concluded, "general")
        with refinement(connection.type_code == 2):
            add(concluded, "special")

    assert [
        (row[connection].type_code, row[concluded]) for row in rule_tree.tolist()
    ] == [(1, "general"), (2, "special"), (3, "general")]


def test_refinement_keeps_the_objects_a_query_only_groups_by():
    """
    An object the query groups by without selecting it keeps the refined conclusion
    where the refinement does not hold for it.
    """
    numbers = variable(int, domain=[1, 2, 3])
    switch = variable(bool, domain=[True])
    concluded = deduced_variable(str)
    rule_tree = entity(concluded).where(switch == True).grouped_by(numbers)
    with rule_tree:
        add(concluded, "general")
        with refinement(numbers == 2):
            add(concluded, "special")

    assert rule_tree.tolist() == [["general"], ["special"], ["general"]]


# %% rule tree of a query without a condition


@pytest.mark.parametrize("add_rule", [None, refinement, alternative, next_rule])
def test_rule_tree_of_a_query_without_a_condition(
    add_rule: Callable[..., Query] | None,
):
    """
    The first rule of a query without a condition holds for every object, as if the
    query had a condition that is always true.
    """
    numbers = variable(int, domain=[1, 2, 3])
    results = []
    for has_condition in (True, False):
        view = deduced_variable(ExampleView)
        rule_tree = entity(view)
        if has_condition:
            rule_tree = rule_tree.where(numbers > 0)
        with rule_tree:
            add(view, inference(ExampleView)(connection=numbers))
            if add_rule is not None:
                with add_rule(numbers >= 2):
                    add(view, inference(ExampleFixedView)(connection=numbers))
        results.append(rule_tree.tolist())
    with_condition, without_condition = results

    assert ExampleView(connection=1) in with_condition
    assert without_condition == with_condition


def test_attribute_concluded_by_a_query_without_a_condition():
    """
    A value concluded for an attribute reaches every row of a query without a condition,
    except where a refinement holds.
    """
    connections = [
        ExampleConnection(type_code=type_code, name="unnamed")
        for type_code in range(1, 4)
    ]
    connection = variable(ExampleConnection, domain=connections)
    rule_tree = set_of(connection, connection.name)
    with rule_tree:
        add(connection.name, "general")
        with refinement(connection.type_code == 2):
            add(connection.name, "special")

    assert [
        (row[connection].type_code, row[connection.name]) for row in rule_tree.tolist()
    ] == [(1, "general"), (2, "special"), (3, "general")]


def test_refinement_without_conclusion_keeps_every_object_without_a_condition():
    """
    A refinement that concludes nothing leaves the objects of a query without a
    condition as they are.
    """
    numbers = variable(int, domain=[1, 2, 3])
    rule_tree = entity(numbers)
    with rule_tree:
        with refinement(numbers == 2):
            pass

    assert rule_tree.tolist() == [1, 2, 3]


def test_condition_stated_after_opening_an_empty_rule_tree_filters_the_query():
    """
    A condition stated after a rule tree was opened without writing a rule is the only
    condition of the query.
    """
    numbers = variable(int, domain=[1, 2, 3])
    query = entity(numbers)
    with query:
        pass
    condition = numbers > 1
    query.where(condition)

    assert query.tolist() == [2, 3]
    assert query._where_expression_.conjuncts == [condition]


@pytest.mark.parametrize("is_grouped", [False, True])
def test_rules_reach_what_refers_to_a_query_without_a_condition(is_grouped: bool):
    """
    What was derived from a query before its rule tree was opened follows its rules.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view)
    if is_grouped:
        rule_tree.grouped_by(view)
    connection = rule_tree.connection
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with refinement(numbers == 2):
            add(view, inference(ExampleFixedView)(connection=numbers * 10))

    assert entity(connection).tolist() == [1, 20, 3]


# %% query changed after its rules were written


def limit_to_ten(query: Query, selected: Selectable) -> None:
    """
    Limit *query* to more rows than it has.
    """
    query.limit(n=10)


def make_distinct(query: Query, selected: Selectable) -> None:
    """
    Make the rows of *query* distinct, which they already are.
    """
    query.distinct()


def order_by_connection(query: Query, selected: Selectable) -> None:
    """
    Order *query* in the order its rows already have.
    """
    query.ordered_by(variable=selected.connection)


def quantify(query: Query, selected: Selectable) -> None:
    """
    Quantify *query* the way it already is.
    """
    an(query)


def group_by_selection(query: Query, selected: Selectable) -> None:
    """
    Group *query* by what it selects, which gives a row for each group.
    """
    query.grouped_by(selected)


def change_twice(query: Query, selected: Selectable) -> None:
    """
    Change *query* a second time after it was evaluated with the first change.
    """
    query.limit(n=10)
    query.tolist()
    query.distinct()


@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
@pytest.mark.parametrize(
    "change",
    [
        limit_to_ten,
        make_distinct,
        order_by_connection,
        quantify,
        group_by_selection,
        change_twice,
    ],
)
def test_changed_query_keeps_its_rules(
    change: Callable[[Query, Selectable], None], add_rule: Callable[..., Query]
):
    """
    A change that leaves every row of a query as it is leaves its rules as they are.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(numbers < 3, numbers > 0)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with add_rule(numbers >= 2):
            add(view, inference(ExampleFixedView)(connection=numbers))
    expected = sorted(rule_tree.tolist(), key=lambda concluded: concluded.connection)

    change(rule_tree, view)

    assert ExampleFixedView(connection=2 if add_rule is not alternative else 3) in (
        expected
    )
    assert rule_tree.tolist() == expected


@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
def test_rules_can_be_added_to_a_changed_query(add_rule: Callable[..., Query]):
    """
    A rule written after a query was evaluated and changed applies to the changed query.
    """
    numbers = variable(int, domain=[1, 2, 3])
    results = []
    for is_changed in (False, True):
        view = deduced_variable(ExampleView)
        rule_tree = entity(view).where(numbers < 3)
        with rule_tree:
            add(view, inference(ExampleView)(connection=numbers))
        if is_changed:
            rule_tree.tolist()
            rule_tree.limit(n=10)
        with rule_tree:
            with add_rule(numbers >= 2):
                add(view, inference(ExampleFixedView)(connection=numbers))
        results.append(rule_tree.tolist())
    unchanged, changed = results

    assert any(isinstance(concluded, ExampleFixedView) for concluded in unchanged)
    assert changed == unchanged


def general_or_special_rule_tree(
    number: Selectable, *conditions: SymbolicExpression
) -> Query:
    """
    :param number: A variable that takes numbers.
    :param conditions: The conditions of the first rule.
    :return: A rule tree that concludes "general" for the first rule, or else "special"
        for the number 3.
    """
    concluded = deduced_variable(str)
    rule_tree = set_of(number, concluded)
    if conditions:
        rule_tree.where(*conditions)
    with rule_tree:
        add(concluded, "general")
        with alternative(number == 3):
            add(concluded, "special")
    return rule_tree


@pytest.mark.parametrize("is_evaluated_before", [False, True])
def test_condition_added_after_the_rules_belongs_to_the_first_rule(
    is_evaluated_before: bool,
):
    """
    A condition added once the rules are written counts as if it had been stated at the
    start, so the alternative concludes where it does not hold.
    """
    number = variable(int, domain=[1, 2, 3])
    rule_tree = general_or_special_rule_tree(number, number > 1)
    if is_evaluated_before:
        rule_tree.build()

    rule_tree.where(number < 3)

    assert [tuple(row.values()) for row in rule_tree.tolist()] == [
        (2, "general"),
        (3, "special"),
    ]


def test_condition_added_to_rules_without_one_belongs_to_the_first_rule():
    number = variable(int, domain=[1, 2, 3])
    rule_tree = general_or_special_rule_tree(number)

    rule_tree.where(number < 3)

    assert [tuple(row.values()) for row in rule_tree.tolist()] == [
        (1, "general"),
        (2, "general"),
        (3, "special"),
    ]


@pytest.mark.parametrize("add_rule", [refinement, alternative])
def test_condition_added_after_a_rule_without_conclusion_keeps_that_rule(
    add_rule: Callable[..., Query],
):
    """
    A rule that concludes nothing still decides which numbers get no label, whether the
    condition is added before or after it.
    """
    number = variable(int, domain=[1, 2, 3, 4])
    label = deduced_variable(str)
    answers = []
    for condition_is_added_late in (False, True):
        rule_tree = set_of(number, label).where(number > 1)
        if not condition_is_added_late:
            rule_tree.where(number < 4)
        with rule_tree:
            with add_rule(in_(number, [1, 2])):
                pass
        if condition_is_added_late:
            rule_tree.where(number < 4)
        with rule_tree:
            add(label, "general")
            with alternative(number > 0):
                add(label, "special")
        answers.append([tuple(row.values()) for row in rule_tree.tolist()])

    stated_first, added_late = answers
    assert added_late == stated_first


def test_threads_reading_after_a_late_condition_find_the_rules_in_place(
    frequent_thread_switches: None,
):
    """
    The first evaluations after a condition was added start at the same time, and none
    of them loses the rules, nor does a later one.

    The values of every variable and literal were read before.
    """
    with ThreadPoolExecutor(max_workers=2) as executor:
        for _ in range(200):
            number = variable(int, domain=[1, 2, 3])
            rule_tree = general_or_special_rule_tree(number, number > 2)
            is_large = number > 1
            for query in (rule_tree, entity(number).where(is_large)):
                query.tolist()
            rule_tree.where(is_large)

            readings = [executor.submit(rule_tree.tolist) for _ in range(2)]

            for rows in (
                *(reading.result() for reading in readings),
                rule_tree.tolist(),
            ):
                assert [tuple(row.values()) for row in rows] == [(3, "general")]


def test_condition_added_after_the_rules_can_already_belong_to_other_rules():
    """
    The rules a later condition already carries elsewhere stay apart from those of the
    query it is added to.
    """
    number = variable(int, domain=[1, 2, 3])
    is_small = number < 3
    label = deduced_variable(str)
    other_rule_tree = set_of(number, label).where(is_small)
    with other_rule_tree:
        add(label, "small")
    rule_tree = general_or_special_rule_tree(number)

    rule_tree.where(is_small)

    assert [row[label] for row in other_rule_tree.tolist()] == ["small", "small"]
    assert [tuple(row.values()) for row in rule_tree.tolist()] == [
        (1, "general"),
        (2, "general"),
        (3, "special"),
    ]


def test_condition_added_after_the_rules_does_not_reach_an_earlier_use_of_the_query():
    """
    A variable over a query keeps the conditions the query had when it was used.
    """
    number = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(number > 1)
    with rule_tree:
        add(view, inference(ExampleView)(connection=number))
    use = entity(variable_from(rule_tree))
    before = use.tolist()

    rule_tree.where(number < 3)

    assert use.tolist() == before
    assert rule_tree.tolist() == [ExampleView(connection=2)]


def test_condition_can_be_added_after_a_block_without_rules():
    """
    Opening the rule tree of a query without writing a rule changes nothing.
    """
    numbers = variable(int, domain=[1, 2, 3])
    rule_tree = entity(numbers).where(numbers > 1)
    with rule_tree:
        pass

    assert rule_tree.where(numbers < 3).tolist() == [2]


def test_rule_written_in_an_open_block_after_the_query_changed_is_kept():
    """
    A rule reaches the query also when the query was changed and evaluated since its
    rule tree was opened.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(numbers > 0, numbers < 3)
    with rule_tree:
        rule_tree.limit(n=10)
        rule_tree.tolist()
        add(view, inference(ExampleView)(connection=numbers))
        rule_tree.limit(n=9)
        rule_tree.tolist()
        with refinement(numbers == 2):
            add(view, inference(ExampleFixedView)(connection=numbers))

    assert rule_tree.tolist() == [
        ExampleView(connection=1),
        ExampleFixedView(connection=2),
    ]


@pytest.mark.parametrize("has_changed_before", [False, True])
def test_condition_can_be_added_while_another_query_has_rules_on_a_shared_one(
    has_changed_before: bool,
):
    """
    The rules of one query do not keep another query that shares its condition from
    being given a further condition.
    """
    numbers = variable(int, domain=[1, 2, 3])
    positive = numbers > 0
    query = entity(numbers).where(positive, numbers < 3)
    if has_changed_before:
        query.build()
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(positive)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
    query.build()

    assert query.where(numbers > 1).tolist() == [2]


def test_condition_can_be_added_to_a_query_that_filters_by_a_query_with_rules():
    """
    The rules of a query that is the condition of another one are not rules of the
    latter.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(numbers == 1)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
    other_numbers = variable(int, domain=[1, 2, 3])
    query = entity(other_numbers).where(rule_tree)
    with query:
        pass

    assert query.where(other_numbers > 1).tolist() == [2, 3]


@pytest.mark.parametrize("change", [limit_to_ten, make_distinct, quantify])
def test_changed_query_with_a_having_clause_keeps_its_rules(
    change: Callable[[Query, Selectable], None],
):
    """
    The rules of a query with a ``having`` clause survive a later change, also when they
    use values that are not aggregated, which the clause itself may not.
    """
    connections = [
        ExampleConnection(type_code=type_code, name=name)
        for name, type_code in [("a", 1), ("a", 2), ("b", 3)]
    ]
    connection = variable(ExampleConnection, domain=connections)
    number_of_connections = count(connection.type_code)
    view = deduced_variable(ExampleView)
    rule_tree = (
        set_of(connection.name, view)
        .grouped_by(connection.name)
        .having(number_of_connections >= 1)
    )
    with rule_tree:
        add(view, inference(ExampleView)(connection=connection.name))
        with refinement(connection.name == "b"):
            add(view, inference(ExampleFixedView)(connection=connection.name))

    change(rule_tree, view)

    assert [row[view] for row in rule_tree.tolist()] == [
        ExampleView(connection="a"),
        ExampleFixedView(connection="b"),
    ]


@pytest.mark.parametrize("change", [limit_to_ten, make_distinct, quantify])
@pytest.mark.parametrize("add_rule", [refinement, alternative, next_rule])
def test_every_rule_reaches_what_was_derived_from_a_query_before_it_changed(
    add_rule: Callable[..., Query], change: Callable[[Query, Selectable], None]
):
    """
    What was derived from a query before it was changed follows the rules written
    afterwards, exactly as the query itself does.
    """
    numbers = variable(int, domain=[1, 2, 3])
    view = deduced_variable(ExampleView)
    rule_tree = entity(view).where(numbers < 3)
    connection = rule_tree.connection
    change(rule_tree, view)
    with rule_tree:
        add(view, inference(ExampleView)(connection=numbers))
        with add_rule(numbers >= 2):
            add(view, inference(ExampleFixedView)(connection=numbers * 10))

    concluded_connections = [concluded.connection for concluded in rule_tree.tolist()]
    assert any(connection >= 20 for connection in concluded_connections)
    assert entity(connection).tolist() == concluded_connections


def test_condition_can_be_added_while_the_rule_tree_is_open():
    """
    The rules written after a condition was added within their block belong to the same
    rule tree as those written before.
    """
    number = variable(int, domain=[1, 2, 3])
    concluded = deduced_variable(str)
    rule_tree = set_of(number, concluded).where(number > 1)
    with rule_tree:
        add(concluded, "general")
        rule_tree.where(number < 3)
        rule_tree.build()
        with alternative(number == 3):
            add(concluded, "special")

    assert [tuple(row.values()) for row in rule_tree.tolist()] == [
        (2, "general"),
        (3, "special"),
    ]


def test_changes_of_the_groups_after_the_rules_count_as_stated_at_the_start():
    """
    The groups and the ``having`` conditions of a query can be stated before or after
    its rules.
    """
    results = []
    for is_stated_first in (True, False):
        number = variable(int, domain=[1, 2, 2, 3])
        occurrences = count(number)
        concluded = deduced_variable(str)
        rule_tree = set_of(number, concluded).where(number > 1)
        if is_stated_first:
            rule_tree.grouped_by(number).having(occurrences > 1)
        with rule_tree:
            add(concluded, "repeated")
            with alternative(number == 3):
                add(concluded, "special")
        if not is_stated_first:
            rule_tree.grouped_by(number).having(occurrences > 1)
        results.append([tuple(row.values()) for row in rule_tree.tolist()])
    stated_first, stated_last = results

    assert stated_first == [(2, "repeated"), (3, "special")]
    assert stated_last == stated_first


def test_groups_filtered_by_a_having_clause_can_be_ordered_by_a_new_aggregate():
    """
    A ``having`` query that was built can afterwards be ordered by an aggregate it did
    not compute before.
    """
    numbers = variable(int, domain=[3, 1, 1])
    query = entity(numbers).grouped_by(numbers).having(count(numbers) >= 1)
    query.build()

    query.ordered_by(variable=count_all())

    assert query.tolist() == [3, 1]


def test_rule_tree_left_without_a_rule_does_not_hinder_a_new_aggregate():
    """
    Opening the rule tree of a ``having`` query without writing a rule leaves the query
    as it was, so it can still be ordered by an aggregate it did not know.
    """
    numbers = variable(int, domain=[3, 1, 1])
    query = entity(numbers).grouped_by(numbers).having(count(numbers) >= 1)
    with query:
        pass

    query.ordered_by(variable=count_all())

    assert query.tolist() == [3, 1]


@pytest.mark.parametrize("add_condition", [Query.where, Query.having])
def test_refused_condition_does_not_lose_the_rules(
    add_condition: Callable[..., Query],
):
    """
    A condition that is refused leaves the query as it was, so the rules written next
    survive a later change.
    """
    numbers = variable(int, domain=[1, 2, 3])
    concluded = deduced_variable(str)
    rule_tree = set_of(numbers, concluded)
    rule_tree.build()
    with pytest.raises(LiteralConditionError):
        add_condition(rule_tree, True)
    with rule_tree:
        add(concluded, "general")
        with refinement(numbers == 2):
            add(concluded, "special")

    rule_tree.limit(n=10)

    assert [row[concluded] for row in rule_tree.tolist()] == [
        "general",
        "special",
        "general",
    ]


# %% one condition used for several rules


def test_queries_with_one_condition_conclude_their_own_values():
    """
    A condition two queries share carries the rules of each query for that query alone.
    """
    numbers = variable(int, domain=[1, 2, 3])
    is_large = numbers > 1
    concluded = deduced_variable(str)
    first = set_of(numbers, concluded).where(is_large)
    second = set_of(numbers, concluded).where(is_large)
    with first:
        add(concluded, "first")
    with second:
        add(concluded, "second")

    assert [tuple(row.values()) for row in first.tolist()] == [
        (2, "first"),
        (3, "first"),
    ]
    assert [tuple(row.values()) for row in second.tolist()] == [
        (2, "second"),
        (3, "second"),
    ]


def test_boolean_attribute_as_the_condition_of_two_rules_keeps_their_conclusions():
    """
    An attribute is one expression wherever it is written, yet each rule it is the
    condition of concludes its own value.
    """
    clear_block = Surface(name="clear", clear=True)
    covered_block = Surface(name="covered", clear=False)
    clear_top_block = Surface(name="top", clear=True)
    block = variable(Surface, domain=[clear_block, covered_block, clear_top_block])
    concluded = deduced_variable(str)
    query = set_of(block, concluded).where(block.name == "top")
    with query:
        add(concluded, "top")
        with refinement(block.clear):
            add(concluded, "clear top")
        with alternative(block.clear):
            add(concluded, "clear")

    assert [tuple(row.values()) for row in query.tolist()] == [
        (clear_block, "clear"),
        (clear_top_block, "clear top"),
    ]


def test_conclusions_fire_with_a_pre_installed_evaluation_context(
    handles_and_containers_world,
):
    """
    A conclusion fires when an ``EvaluationContext`` is already active before the
    evaluation starts, as RDR's ``classify_case`` installs one.
    """
    world = handles_and_containers_world
    container = variable(Container, domain=world.bodies)
    handle = variable(Handle, domain=world.bodies)
    fixed_connection = variable(FixedConnection, domain=world.connections)
    drawers = variable(Drawer, domain=[])
    condition = and_(
        container == fixed_connection.parent,
        handle == fixed_connection.child,
    )

    with condition:
        Add(left=drawers, right=inference(Drawer)(handle=handle, container=container))

    pre_installed_context = create_default_evaluation_context()
    token = set_evaluation_context(pre_installed_context)
    try:
        assert get_evaluation_context() is pre_installed_context
        results = list(condition._evaluate_(sources=OperationResult(bindings={})))
    finally:
        _evaluation_context_var.reset(token)

    fired = [result for result in results if drawers._id_ in result.bindings]
    assert len(fired) >= 1
    assert all(isinstance(result.bindings[drawers._id_], Drawer) for result in fired)


def test_conclusions_respect_a_bare_attribute_conditions_root_truthiness():
    """
    A conclusion gated on a bare-attribute conditions root fires only for the cases
    where that attribute is true.
    """
    milk_true = Body(name="milk_true")
    milk_false = Body(name="milk_false")
    body = variable(Body, domain=[milk_true, milk_false])
    condition = body.name == "milk_true"

    conclusion = variable(Body, domain=[])
    with condition:
        Add(left=conclusion, right=inference(Body)(name="conclusion_fired"))

    results = list(condition._evaluate_(sources=OperationResult(bindings={})))

    fired = [result for result in results if conclusion._id_ in result.bindings]
    assert len(fired) == 1
    assert fired[0].bindings[conclusion._id_] == Body(name="conclusion_fired")
