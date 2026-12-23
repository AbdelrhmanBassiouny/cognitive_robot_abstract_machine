"""
The questions a person has about the steps of a plan, put to the derived purposes with
the entity query language and, for comparison, with plain comprehensions.
"""

from __future__ import annotations

from dataclasses import dataclass

import krrood.entity_query_language.factories as eql
from experiments.plan_intent.purposes import (
    KeepsClear,
    PlanStep,
    Purpose,
    ServesLaterStep,
)
from krrood.entity_query_language.query.query import Entity
from semantic_digital_twin.world_description.world_entity import Body

# %% asking


@dataclass(kw_only=True)
class PurposeQueries:
    """
    The questions as entity queries, which can be read before they are answered.
    """

    steps: list[PlanStep]
    """
    The steps of the plan.
    """

    purposes: list[Purpose]
    """
    What the steps are there for.
    """

    def why_is_it_here(self, *, step: PlanStep) -> Entity[Purpose]:
        """
        :param step: A step of the plan.
        :return: The query for what the step is there for.
        """
        purpose = eql.variable(Purpose, domain=self.purposes)
        return eql.a(eql.entity(purpose).where(purpose.step == step))

    def what_keeps_clear_of(self, *, obstacle: Body) -> Entity[PlanStep]:
        """
        :param obstacle: A thing that should not be touched.
        :return: The query for the steps without which it would be touched.
        """
        purpose = eql.variable(KeepsClear, domain=self.purposes)
        return eql.a(eql.entity(purpose.step).where(purpose.obstacle == obstacle))

    def what_can_go(self) -> Entity[PlanStep]:
        """
        :return: The query for the steps without a purpose.
        """
        step = eql.variable(PlanStep, domain=self.steps)
        purpose = eql.variable(Purpose, domain=self.purposes)
        return eql.a(
            eql.entity(step).where(eql.not_(eql.exists(purpose, purpose.step == step)))
        )

    def what_does_it_rely_on(self, *, later_step: PlanStep) -> Entity[PlanStep]:
        """
        :param later_step: A step of the plan.
        :return: The query for the steps that are there for the sake of this one.
        """
        purpose = eql.variable(ServesLaterStep, domain=self.purposes)
        return eql.a(eql.entity(purpose.step).where(purpose.later_step == later_step))


@dataclass(kw_only=True)
class PurposeComprehensions:
    """
    The same questions answered by comprehensions.
    """

    steps: list[PlanStep]
    """
    The steps of the plan.
    """

    purposes: list[Purpose]
    """
    What the steps are there for.
    """

    def why_is_it_here(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: A step of the plan.
        :return: What the step is there for.
        """
        return [purpose for purpose in self.purposes if purpose.step == step]

    def what_keeps_clear_of(self, *, obstacle: Body) -> list[PlanStep]:
        """
        :param obstacle: A thing that should not be touched.
        :return: The steps without which it would be touched.
        """
        return [
            purpose.step
            for purpose in self.purposes
            if isinstance(purpose, KeepsClear) and purpose.obstacle == obstacle
        ]

    def what_can_go(self) -> list[PlanStep]:
        """
        :return: The steps without a purpose.
        """
        needed = [purpose.step for purpose in self.purposes]
        return [step for step in self.steps if step not in needed]

    def what_does_it_rely_on(self, *, later_step: PlanStep) -> list[PlanStep]:
        """
        :param later_step: A step of the plan.
        :return: The steps that are there for the sake of this one.
        """
        return [
            purpose.step
            for purpose in self.purposes
            if isinstance(purpose, ServesLaterStep) and purpose.later_step == later_step
        ]
