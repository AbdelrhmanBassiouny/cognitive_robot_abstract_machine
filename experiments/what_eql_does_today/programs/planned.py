"""
Actions with a precondition and effects: trying a plan without doing it, and changing
it.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.factories import (
    ConditionType,
    a,
    and_,
    entity,
    get_false_statements,
    not_,
    variable,
)
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.effect import Assignment, Effect
from krrood.planning.state import State

from showing import Shown
from workshop import Machine, Part

# %% two actions


@dataclass(kw_only=True)
class Cool(AssertiveKnowledgeAction):
    """
    Cool a hot part down to twenty degrees.
    """

    part: Part
    """
    The part.
    """

    def precondition(self) -> ConditionType:
        return self.part.temperature > 70

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.part.temperature == 20.0)]


@dataclass(kw_only=True)
class Check(AssertiveKnowledgeAction):
    """
    Look at a part, which must not be hot.
    """

    part: Part
    """
    The part.
    """

    def precondition(self) -> ConditionType:
        return and_(self.part.temperature <= 70, not_(self.part.checked))

    def effects(self) -> list[Effect]:
        return [Assignment(fact=self.part.checked == True)]


def _hot_part() -> Part:
    """
    :return: A part of 90 degrees that nobody has looked at.
    """
    return Part(
        name="hot",
        temperature=90.0,
        weight=1.0,
        checked=False,
        made_by=Machine(name="one", limit=60.0, age=1),
    )


def _holds(*, action: AssertiveKnowledgeAction, state: State) -> bool:
    """
    :param action: An action on a real part.
    :param state: What is supposed to be true.
    :return: Whether the action may be done then.
    """
    return bool(
        a(entity(variable(Part)).where(action.to_symbolic().precondition())).tolist(
            state=state
        )
    )


def _first_that_fails(*, plan: list[AssertiveKnowledgeAction]) -> str | None:
    """
    :param plan: Actions in order.
    :return: The first one that may not be done when its turn comes, or ``None``.
    """
    state = State()
    for action in plan:
        if not _holds(action=action, state=state):
            return type(action).__name__
        state = state.apply_action(action=action)
    return None


# %% trying


def tried_without_doing_it() -> Shown:
    """
    After cooling and checking, the part is cold and checked in the plan, not really.
    """
    part = _hot_part()
    state = (
        State()
        .apply_action(action=Cool(part=part))
        .apply_action(action=Check(part=part))
    )
    question = a(entity(one := variable(Part)).where(one.checked))
    return Shown(
        should_be=(["hot"], False, 90.0),
        came_out=(
            [found.name for found in question.tolist(state=state)],
            part.checked,
            part.temperature,
        ),
    )


def what_can_be_done_now() -> Shown:
    """
    The hot part can be cooled but not checked.
    """
    part = _hot_part()
    return Shown(
        should_be=([part], []),
        came_out=(
            [one.part for one in Cool.applicable_actions().tolist(state=State())],
            [one.part for one in Check.applicable_actions().tolist(state=State())],
        ),
    )


def why_a_step_cannot_be_done() -> Shown:
    """
    The condition of "check" that fails for the hot part.
    """
    part = _hot_part()
    [false] = get_false_statements(Check(part=part).to_symbolic().precondition())
    return Shown(should_be=70, came_out=false.right._value_, detail=false)


# %% changing


def a_plan_changed_and_checked_again() -> Shown:
    """
    Checking first fails; the program puts cooling in front, tries again, takes it out
    again and is back at the first plan.
    """
    part = _hot_part()
    plan: list[AssertiveKnowledgeAction] = [Check(part=part)]
    tries = [_first_that_fails(plan=plan)]
    plan.insert(0, Cool(part=part))
    tries.append(_first_that_fails(plan=plan))
    plan.pop(0)
    tries.append(_first_that_fails(plan=plan))
    return Shown(should_be=["Check", None, "Check"], came_out=tries)


def a_step_added_because_a_condition_failed() -> Shown:
    """
    The program looks for an action whose effect makes the failed condition true.

    The search is ten lines of Python here; no part of the planning package does it.
    """
    part = _hot_part()
    plan: list[AssertiveKnowledgeAction] = [Check(part=part)]
    for kind in (Check, Cool):
        for candidate in kind.applicable_actions().tolist(state=State()):
            if _first_that_fails(plan=[candidate, *plan]) is None:
                plan.insert(0, candidate)
                break
    return Shown(
        should_be=["Cool", "Check"], came_out=[type(one).__name__ for one in plan]
    )


def effects_changed_while_the_program_runs() -> Shown:
    """
    An effect added to one action on its way: cooling also marks the part as checked.
    """
    part = _hot_part()
    effects = Cool(part=part).to_symbolic().effects()
    looked_at = Assignment(fact=variable(Part).checked == True)
    question = a(entity(one := variable(Part)).where(one.checked))
    return Shown(
        should_be=(0, 1),
        came_out=tuple(
            len(question.tolist(state=State().apply_effects(*chosen)))
            for chosen in (effects, [*effects, looked_at])
        ),
    )
