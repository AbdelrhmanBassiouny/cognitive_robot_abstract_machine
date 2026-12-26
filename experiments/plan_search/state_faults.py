"""
Shows what a search meets in the states and queries it builds on, each on the smallest
example.
"""

from __future__ import annotations

import time

from krrood.entity_query_language.factories import (
    evaluate_condition,
    exists,
    literal,
    not_,
    variable,
)
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.state import State

from plan_search.planning_backend import PlanningBackend
from test.krrood_test.dataset import blocks_world
from test.krrood_test.dataset.stacking_blocks import (
    BuildBlock,
    MoveToTable,
    Stack,
    StackingWorld,
)

# %% examples


def after(*, state: State, action: AssertiveKnowledgeAction) -> State:
    """
    :param state: The state to act in.
    :param action: An applicable action.
    :return: The state after the action.
    """
    return State.apply_action(action=action).first(state=state)


def main() -> None:
    """
    Prints what each example gives next to what a search needs.
    """
    world = StackingWorld.build()
    there = after(state=State(), action=Stack(block=world.b, target=world.c))
    back = after(state=there, action=MoveToTable(block=world.b, table=world.table))
    print("a block moved away and back gives the start state:", back == State())

    built = [after(state=State(), action=BuildBlock(base=world.b)) for _ in range(2)]
    print("building the same block twice gives the same state:", built[0] == built[1])

    table = blocks_world.Table(name="table")
    top, first, second = (
        blocks_world.Block(name=name, support=table) for name in ("top", "twin", "twin")
    )
    on_first, on_second = (
        State().add_facts(literal(top).support == twin) for twin in (first, second)
    )
    print("resting on another block gives another state:", on_first != on_second)

    for number in (500, 1000, 2000):
        states = [
            State().add_facts(literal(world.b).name == f"name {position}")
            for position in range(number)
        ]
        start = time.perf_counter()
        set(states)
        own_hash = time.perf_counter() - start
        start = time.perf_counter()
        {PlanningBackend.identity_of_state(state=state) for state in states}
        print(
            f"{number} states with {len(set(map(hash, states)))} hash:",
            f"a set of them takes {own_hash:.2f} s,",
            f"of their identities {time.perf_counter() - start:.2f} s",
        )

    number = variable(int, [1, 2])
    print("some number is 2:", evaluate_condition(exists(number, number == 2)))
    number = variable(int, [1, 2])
    print("no number is 3:", evaluate_condition(not_(exists(number, number == 3))))


if __name__ == "__main__":
    main()
