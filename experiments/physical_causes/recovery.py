"""
What a robot can do after a failure, and which of it fits which source.
"""

from __future__ import annotations

from dataclasses import asdict
from enum import StrEnum

from attribution import ProbingRule
from faults import Source
from probes import Prober
from robot import Robot, Run, reference_plan

# %% recoveries


class Recovery(StrEnum):
    """
    The ways to do the task again.
    """

    RETRY = "retry"
    RETRY_THREE_TIMES = "retry_three_times"
    LOOK_CLOSER = "look_closer"
    SQUEEZE_HARDER = "squeeze_harder"
    SLOWER = "slower"
    RESET_PARAMETERS = "reset_parameters"
    CORRECT_PLAN = "correct_plan"
    CAREFUL = "careful"
    EVERYTHING = "everything"

    @classmethod
    def suited_to(cls, *, source: Source) -> Recovery | None:
        """
        :param source: What a failure is taken to come from.
        :return: The recovery for it, None if the robot had better ask for help.
        """
        return {
            Source.PERCEPTION: cls.LOOK_CLOSER,
            Source.OBJECT: cls.SQUEEZE_HARDER,
            Source.CAPABILITY: None,
            Source.CONTROL: cls.SLOWER,
            Source.EXTERNAL: cls.RETRY,
            Source.PARAMETER: cls.RESET_PARAMETERS,
            Source.PLAN: cls.CORRECT_PLAN,
            Source.NONE: cls.RETRY,
        }[source]

    def change_settings(self, *, robot: Robot) -> None:
        """
        Changes how ``robot`` acts from here on.
        """
        careful = self in (Recovery.CAREFUL, Recovery.EVERYTHING)
        if careful or self is Recovery.LOOK_CLOSER:
            robot.adapt(uses_wrist_camera=True)
        if careful or self is Recovery.SQUEEZE_HARDER:
            robot.adapt(grip_force=40.0)
        if careful or self is Recovery.SLOWER:
            robot.adapt(speed=0.1, settling_time=2.0)
        if self in (Recovery.EVERYTHING, Recovery.RESET_PARAMETERS):
            noise = robot.world.generator.normal(0, 0.0015, size=2)
            robot.adapt(
                closing_width=0.0,
                tool_offset_error=(float(noise[0]), float(noise[1]), 0.0),
            )
        if self in (Recovery.EVERYTHING, Recovery.CORRECT_PLAN):
            robot.adapt(plan=tuple(reference_plan()))

    def perform(self, *, run: Run) -> bool:
        """
        Does the task again from where things stand.

        :param run: A run that failed.
        :return: Whether the raw state says it now succeeded.
        """
        self.change_settings(robot=run.robot)
        attempts = 3 if self is Recovery.RETRY_THREE_TIMES else 1
        for _ in range(attempts):
            run.robot.go_to_ready_pose()
            run.robot.perform_plan()
            if run.wait_and_judge():
                return True
        return False


# %% finding out, then acting


def probe_then_recover(*, run: Run, evidence: dict[str, float]) -> dict[str, object]:
    """
    Attributes the failure with :class:`~attribution.ProbingRule`, really performing the
    probes it asks for, and goes on from where they leave the scene.

    :param run: A run that failed.
    :param evidence: The numbers of its :class:`~evidence.Evidence`.
    :return: The answer, how many probes it took, and whether the recovery succeeded.
    """
    rule = ProbingRule()
    unprobed = rule.effect_rule.attribute(evidence=evidence)
    attribution, probes = unprobed, 0
    if unprobed.answer is None:
        prober = Prober(robot=run.robot)
        comparison = asdict(prober.compare_cameras())
        attribution, probes = rule.attribute(
            evidence=evidence, compare_cameras=comparison, lift_test=None
        )
        if probes > 1:
            test = prober.lift_a_little(grip_force=run.robot.settings.grip_force)
            attribution, probes = rule.attribute(
                evidence=evidence,
                compare_cameras=comparison,
                lift_test=test and {**asdict(test), "held": test.held},
            )
    source = attribution.answer or Source.NONE
    recovery = Recovery.suited_to(source=source)
    return {
        "candidates": attribution.candidates,
        "probes": probes,
        "recovery": recovery,
        "succeeded": recovery is not None and recovery.perform(run=run),
    }
