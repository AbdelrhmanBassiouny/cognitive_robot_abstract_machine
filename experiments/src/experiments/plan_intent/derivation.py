"""
Derives what the steps of a plan are there for, by running the plan with and without
each step.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import radians
from time import perf_counter

import numpy as np

from cramph.statechart import Statechart
from experiments.plan_intent.cases import PlanCase
from experiments.plan_intent.purposes import (
    BringsToPlace,
    KeepsClear,
    KeepsUpright,
    MakesPossible,
    PlanStep,
    Purpose,
)
from experiments.plan_intent.scene import IntentScene
from experiments.plan_intent.watched_run import PlanRunner, RunRecord, Touch
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.world_description.world_entity import Body

# %% comparing two runs


@dataclass(kw_only=True)
class RunComparison:
    """
    A run of a plan next to a run of the same plan without one step.
    """

    steps: list[PlanStep]
    """
    The steps of the full plan.
    """

    scene: IntentScene
    """
    The scene of the full plan, whose bodies the purposes name.
    """

    with_step: RunRecord
    """
    What happened in the full plan.
    """

    without_step: RunRecord
    """
    What happened without the step.
    """

    least_added_tilt: float = radians(15)
    """
    How much further a held object has to tilt to count, in radians.
    """

    least_displacement: float = 0.05
    """
    How far from its place an object has to end to count, in meters.
    """

    def purposes_of(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: The step that was left out.
        :return: Everything that went differently without it, each once.
        """
        return [
            *self._failures(step=step),
            *self._touches(step=step),
            *self._tilts(step=step),
            *self._displacements(step=step),
        ]

    def _failures(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: The step that was left out.
        :return: The later step that did not come to its end only without it.
        """
        unfinished_position = self.without_step.unfinished_position
        if (
            unfinished_position is None
            or self.with_step.unfinished_position is not None
        ):
            return []
        return [MakesPossible(step=step, later_step=self.steps[unfinished_position])]

    def _touches(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: The step that was left out.
        :return: What was touched only without it, at the first later step it was.
        """
        first_touches: dict[tuple[str, str], Touch] = {}
        added = self.without_step.touches - self.with_step.touches
        for touch in sorted(added, key=lambda added_touch: added_touch.position):
            if touch.position > step.position:
                first_touches.setdefault((touch.moving, touch.obstacle), touch)
        return [
            KeepsClear(
                step=step,
                later_step=self.steps[touch.position],
                moving=self._find_moving(name=touch.moving),
                obstacle=self.scene.world.get_body_by_name(name=touch.obstacle),
            )
            for touch in first_touches.values()
        ]

    def _find_moving(self, *, name: str) -> AbstractRobot | Body:
        """
        :param name: The name of the robot or of a body.
        :return: What has that name in the scene of the full plan.
        """
        robot = self.scene.robot
        if name == robot.name.name:
            return robot
        return self.scene.world.get_body_by_name(name=name)

    def _tilts(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: The step that was left out.
        :return: What tilted further without it, at the first later step it did.
        """
        first_tilts: dict[str, KeepsUpright] = {}
        for held_during, tilt in sorted(
            self.without_step.largest_tilts.items(),
            key=lambda held_and_tilt: held_and_tilt[0].position,
        ):
            tilt_with_step = self.with_step.largest_tilts.get(held_during)
            if held_during.position <= step.position or tilt_with_step is None:
                continue
            if tilt - tilt_with_step < self.least_added_tilt:
                continue
            first_tilts.setdefault(
                held_during.held,
                KeepsUpright(
                    step=step,
                    later_step=self.steps[held_during.position],
                    held=self.scene.world.get_body_by_name(name=held_during.held),
                    added_tilt=tilt - tilt_with_step,
                ),
            )
        return list(first_tilts.values())

    def _displacements(self, *, step: PlanStep) -> list[Purpose]:
        """
        :param step: The step that was left out.
        :return: The objects that ended elsewhere without it, none if the plan did not
            come to its end.
        """
        if self.without_step.unfinished_position is not None:
            return []
        distances = {
            name: float(
                np.linalg.norm(final_position - self.with_step.final_positions[name])
            )
            for name, final_position in self.without_step.final_positions.items()
        }
        return [
            BringsToPlace(
                step=step,
                brought=self.scene.world.get_body_by_name(name=name),
                distance=distance,
            )
            for name, distance in distances.items()
            if distance >= self.least_displacement
        ]


# %% a plan and all its runs


@dataclass(kw_only=True)
class DerivedPurposes:
    """
    What the steps of one plan are there for, and the runs that show it.
    """

    steps: list[PlanStep]
    """
    The steps of the full plan.
    """

    scene: IntentScene
    """
    The scene the full plan ran in.
    """

    statechart: Statechart
    """
    The statechart the full plan ran in.
    """

    full_record: RunRecord
    """
    What happened in the full plan.
    """

    records_without: list[RunRecord]
    """
    What happened without each step, in the order of the steps.
    """

    seconds: float
    """
    How long all runs took together.
    """

    @property
    def purposes(self) -> list[Purpose]:
        """
        The purposes of all steps, in the order of the steps.
        """
        return self.compare(
            full_record=self.full_record, records_without=self.records_without
        )

    @property
    def purposes_seen_at_the_end(self) -> list[Purpose]:
        """
        The purposes found if one only looks at how each run ends.
        """
        return self.compare(
            full_record=self.full_record.without_the_way,
            records_without=[record.without_the_way for record in self.records_without],
        )

    @property
    def purposes_without_comparing_the_way(self) -> list[Purpose]:
        """
        The purposes found if everything touched or tilted without a step counts, though
        the full plan does the same.
        """
        upright = {
            held_during: 0.0
            for record in self.records_without
            for held_during in record.largest_tilts
        }
        return self.compare(
            full_record=RunRecord(
                largest_tilts=upright,
                unfinished_position=self.full_record.unfinished_position,
                final_positions=self.full_record.final_positions,
            ),
            records_without=self.records_without,
        )

    def compare(
        self, *, full_record: RunRecord, records_without: list[RunRecord]
    ) -> list[Purpose]:
        """
        :param full_record: What is taken to have happened in the full plan.
        :param records_without: What is taken to have happened without each step.
        :return: The purposes that follow from the differences.
        """
        return [
            purpose
            for step, record in zip(self.steps, records_without, strict=True)
            for purpose in RunComparison(
                steps=self.steps,
                scene=self.scene,
                with_step=full_record,
                without_step=record,
            ).purposes_of(step=step)
        ]

    @classmethod
    def from_case(cls, *, case: PlanCase) -> DerivedPurposes:
        """
        :param case: The plan and its scene.
        :return: The purposes of its steps, after running it once more than it has
            steps.
        """
        started = perf_counter()
        runner = PlanRunner()
        scene = case.create_scene()
        plan = case.build_plan(scene=scene, left_out=None)
        steps = [
            PlanStep(position=position, node=node)
            for position, node in enumerate(plan.nodes)
        ]
        positions = [step.position for step in steps]
        full_record, statechart = runner.run(
            scene=scene, plan=plan, positions=positions
        )
        records_without = []
        for left_out in positions:
            scene_without = case.create_scene()
            record, _ = runner.run(
                scene=scene_without,
                plan=case.build_plan(scene=scene_without, left_out=left_out),
                positions=[position for position in positions if position != left_out],
            )
            records_without.append(record)
        return cls(
            steps=steps,
            scene=scene,
            statechart=statechart,
            full_record=full_record,
            records_without=records_without,
            seconds=perf_counter() - started,
        )
