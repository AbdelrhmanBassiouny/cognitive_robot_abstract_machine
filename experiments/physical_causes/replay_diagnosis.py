"""
Feeds the recorded steps and finger openings of the physical runs to coraplex's
:class:`~coraplex.plans.failure_diagnosis.diagnosis.FailureDiagnoser`.

The plan of a run is rebuilt as a statechart whose steps last as long as they did, and
the hand of a robot model follows the recorded opening, so coraplex's own grasp monitors
decide whether the object was held. The only description of a two-finger robot that
could be had here is a PR2's, so its hand stands in for the Panda's; the monitors read
only how far its tips are apart.

Usage: python replay_diagnosis.py results_directory output_file pr2_urdf
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from coraplex.plans.failure_diagnosis.diagnosis import FailureDiagnoser
from coraplex.plans.failure_diagnosis.exceptions import GraspDidNotHoldObject
from coraplex.plans.failures import ObjectNotHeld
from cramph.composites import Sequence
from cramph.context import StatechartContext
from cramph.data_types import ObservationStateValue
from cramph.executor import StatechartExecutor
from cramph.monitors import CountTicks
from cramph.statechart import Statechart
from giskardpy.motion_statechart.exceptions import ObjectNotHeldError
from giskardpy.motion_statechart.monitors.grasp_monitors import StillGrasping
from semantic_digital_twin.adapters.urdf import URDFParser
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.robots.pr2 import PR2

# %% the recorded run


@dataclass(kw_only=True)
class RecordedStep:
    """
    One step of a trace that moved the arm or the fingers.
    """

    name: str
    """
    The step.
    """

    commanded_opening: float
    """
    The opening asked for at its end, in metres.
    """

    openings: list[float]
    """
    The measured openings during it, in metres.
    """

    @classmethod
    def from_trace(cls, *, text: str) -> list[RecordedStep]:
        """
        :param text: A trace written by :func:`evidence.describe_trace`.
        :return: Its steps that have readings.
        """
        steps = []
        for block in text.split("STEP ")[1:]:
            measured = re.findall(r"opening_measured=(-?[\d.]+)", block)
            commanded = re.findall(r"opening_commanded=(-?[\d.]+)", block)
            if measured:
                steps.append(
                    cls(
                        name=block.split(":")[0],
                        commanded_opening=float(commanded[-1]) / 100,
                        openings=[float(value) / 100 for value in measured],
                    )
                )
        return steps


# %% replaying


@dataclass(kw_only=True)
class Replay:
    """
    A statechart that relives a recorded run in a belief world.
    """

    steps: list[RecordedStep]
    """
    The steps of the run.
    """

    can_width: float = 0.05
    """
    How wide the robot takes the can to be, in metres.
    """

    ticks_per_reading: int = 3
    """
    How many ticks each recorded opening stands for.
    """

    robot: PR2
    """
    The robot whose hand follows the recorded opening.
    """

    def set_opening(self, *, opening: float) -> None:
        """
        Moves the hand between its closed and its open state until its tips stand
        ``opening`` apart.
        """
        gripper = self.robot.all_arms[0].end_effector
        closed, opened = (
            gripper.default_configuration(state_type=state).joint_state
            for state in (GripperState.CLOSE, GripperState.OPEN)
        )

        def separation_at(fraction: float) -> float:
            for connection, low, high in zip(
                closed.connections, closed.target_values, opened.target_values
            ):
                connection.position = low + fraction * (high - low)
            return gripper.fingertips.separation

        fractions = np.linspace(0, 1, 21)
        separations = [separation_at(fraction) for fraction in fractions]
        separation_at(float(np.interp(opening, separations, fractions)))

    def diagnose(self) -> dict[str, object]:
        """
        :return: What coraplex says about the run: whether its monitors noticed
            anything, and the diagnosis if they did.
        """
        gripper = self.robot.all_arms[0].end_effector
        context = StatechartContext.with_extensions(
            world=self.robot._world, extensions=[]
        )
        statechart = Statechart(context=context)
        nodes = [
            CountTicks(
                name=step.name,
                ticks=len(step.openings) * self.ticks_per_reading,
            )
            for step in self.steps
        ]
        statechart.add_node(node=Sequence(nodes=nodes))
        closing = [
            (step, node)
            for step, node in zip(self.steps, nodes)
            if step.name == "close_fingers"
        ]
        if not closing:
            return {"noticed": False, "why": "no closing step to watch"}
        [(closing_step, closing_node)] = closing
        still_grasping = StillGrasping(
            two_finger_gripper=gripper,
            object_width=self.can_width,
            closing_step=closing_node,
            empty_separation=max(
                closing_step.commanded_opening,
                gripper.separation_in(state_type=GripperState.CLOSE),
            ),
        )
        if not still_grasping.tells_holding_from_missing:
            return {
                "noticed": False,
                "why": "the fingers were sent wider than the object, so not watched",
            }
        statechart.add_nodes(
            nodes=[
                still_grasping,
                still_grasping.holding(),
            ]
        )
        executor = StatechartExecutor(context=context)
        executor.compile(statechart=statechart)
        names = [step.name for step in self.steps]
        letting_go = (
            names.index("open_fingers") if "open_fingers" in names else len(names)
        )
        for step in self.steps[:letting_go]:
            for opening in step.openings:
                self.set_opening(opening=opening)
                for _ in range(self.ticks_per_reading):
                    executor.tick()
                if still_grasping.observation_state == ObservationStateValue.FALSE:
                    return self.describe(
                        statechart=statechart,
                        failure=ObjectNotHeldError(
                            still_grasping=still_grasping,
                            fingertip_separation=gripper.fingertips.separation,
                        ),
                    )
        return {"noticed": False, "why": "the fingers never closed on nothing"}

    @staticmethod
    def describe(
        *, statechart: Statechart, failure: ObjectNotHeldError
    ) -> dict[str, object]:
        """
        :return: The diagnosis of ``failure`` as data.
        """
        [diagnosis] = FailureDiagnoser.from_statechart(
            statechart=statechart
        ).diagnose_failure(failure=ObjectNotHeld(not_held=failure))
        return {
            "noticed": True,
            "kind": type(diagnosis).__name__,
            "never_held": isinstance(diagnosis, GraspDidNotHoldObject)
            and diagnosis.never_held,
            "blamed_steps": [
                str(root.causing_run.node.name) for root in diagnosis.root_causes
            ],
            "text": diagnosis.error_message(),
        }


# %% all runs


if __name__ == "__main__":
    robot = PR2.from_world(
        world=URDFParser.from_file(file_path=sys.argv[3]).create_world()
    )
    diagnoses = {}
    for file in sorted(Path(sys.argv[1]).glob("[dfp][0-9]*.json")):
        if json.loads(file.read_text())["succeeded"]:
            continue
        trace = file.parent / "traces" / f"{file.stem}.txt"
        steps = RecordedStep.from_trace(text=trace.read_text())
        diagnoses[file.stem] = Replay(steps=steps, robot=robot).diagnose()
        print(file.stem, diagnoses[file.stem], flush=True)
    Path(sys.argv[2]).write_text(json.dumps(diagnoses, indent=1))
