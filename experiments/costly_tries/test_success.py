"""
Checks of the success and damage judgement on states built by hand, and of the case tree.
"""

from __future__ import annotations

import numpy as np
import pytest
from actions import Action, Probe, Repair
from case_tree import CaseTree
from cases import CaseDrawer, Source, Task
from cup_run import CupRun
from drawer_run import DrawerRun
from orders import Budget, Outcome

# %% states built by hand


def tree_without_problem(*, task: Task) -> CaseTree:
    drawer = CaseDrawer(task=task, seed=7, prefix="u")
    return CaseTree(case=drawer.draw(sources=(), attempt=0))


@pytest.fixture
def cup() -> CupRun:
    return tree_without_problem(task=Task.CUP).start()


@pytest.fixture
def drawer() -> DrawerRun:
    return tree_without_problem(task=Task.DRAWER).start()


def put_cup(*, run: CupRun, position: tuple[float, float, float], tilt: float) -> None:
    """
    Puts the cup somewhere at rest and lets half a second pass.
    """
    half = np.radians(tilt) / 2
    joint = run.data.joint("cup")
    joint.qpos[:] = [*position, np.cos(half), np.sin(half), 0, 0]
    joint.qvel[:] = 0
    run.wait(seconds=0.5)


def test_cup_standing_on_its_place_is_success(cup: CupRun) -> None:
    put_cup(run=cup, position=(0.62, 0.24, 0.0085), tilt=0)
    assert cup.judge_solved()
    assert not cup.damaged


def test_cup_lying_on_its_place_is_damage(cup: CupRun) -> None:
    put_cup(run=cup, position=(0.62, 0.24, 0.045), tilt=90)
    assert not cup.judge_solved()
    assert cup.damaged


def test_cup_beside_its_place_is_no_success(cup: CupRun) -> None:
    put_cup(run=cup, position=(0.62, 0.32, 0.0085), tilt=0)
    assert not cup.judge_solved()


def test_cup_on_the_worktop_is_no_success(cup: CupRun) -> None:
    assert not cup.judge_solved()


def test_cup_dropped_from_ten_centimetres_is_damage(cup: CupRun) -> None:
    put_cup(run=cup, position=(0.62, 0.24, 0.108), tilt=0)
    assert cup.damaged


def test_leaning_cup_is_no_success() -> None:
    sources = (Source.PLACE_NOT_FLAT,)
    drawer = CaseDrawer(task=Task.CUP, seed=7, prefix="u")
    run = CaseTree(case=drawer.draw(sources=sources, attempt=1)).start()
    lid = run.model.geom("lid")
    edge = 0.32 + lid.pos[1] - lid.size[1]
    put_cup(run=run, position=(0.62 + lid.pos[0], edge, 0.024), tilt=0)
    assert not run.judge_solved()


def test_closed_drawer_is_no_success(drawer: DrawerRun) -> None:
    assert not drawer.judge_solved()


def test_open_drawer_is_success(drawer: DrawerRun) -> None:
    drawer.data.joint("drawer").qpos[0] = 0.25
    drawer.wait(seconds=0.5)
    assert drawer.judge_solved()


# %% a whole try


@pytest.mark.parametrize("task", list(Task))
def test_try_without_problem_succeeds(task: Task) -> None:
    tree = tree_without_problem(task=task)
    assert tree.look_up(sequence=tree.first).solved


@pytest.mark.parametrize("task", list(Task))
def test_order_of_simulation_does_not_matter(task: Task) -> None:
    source = Source.SLIPPERY
    case = CaseDrawer(task=task, seed=7, prefix="u").draw(sources=(source,), attempt=0)
    one, other = CaseTree(case=case), CaseTree(case=case)
    first = one.first
    everything = Action(repairs=frozenset(Repair.available(task=task))).label
    left = first + (Action(test=Probe.TOUCH_POST).label, everything)
    right = first + (everything,)
    results = [one.look_up(sequence=left), one.look_up(sequence=right)]
    reverse = [other.look_up(sequence=right), other.look_up(sequence=left)]
    assert results == reverse[::-1]


# %% the budget


def test_expensive_wrong_try_leaves_one_try() -> None:
    task = Task.DRAWER
    drawer = CaseDrawer(task=task, seed=7, prefix="u")
    tree = CaseTree(case=drawer.draw(sources=(Source.LATCHED,), attempt=0))
    plain = Action(repairs=frozenset()).label
    push = Action(repairs=frozenset({Repair.PUSH_FIRST})).label
    reports = [
        tree.look_up(sequence=tree.first + (plain,)),
        tree.look_up(sequence=tree.first + (plain, push)),
    ]
    assert reports[1].solved
    free = Outcome.from_reports(reports=reports, budget=Budget(cost_of_wrong_try=0.0))
    dear = Outcome.from_reports(reports=reports, budget=Budget(cost_of_wrong_try=600.0))
    assert free.solved
    assert not dear.solved
    assert dear.tries == 1
