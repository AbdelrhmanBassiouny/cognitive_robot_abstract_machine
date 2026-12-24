"""
The two tasks of ``experiments/costly_tries`` in the changing workshop.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from actions import Action, Probe, Report
from cases import Task
from cup_run import CupRun
from drawer_run import DrawerRun
from failures import Failure, Outcome, Plan
from robot import HandPose
from task_run import TaskRun
from workshop import Workshop, WorkshopCase

# %% the runs


@dataclass(kw_only=True)
class WorkshopRun(TaskRun, ABC):
    """
    A case in the workshop.
    """

    circumstances: WorkshopCase
    """
    What holds for the case.
    """

    frames: list[np.ndarray] = field(init=False, default_factory=list)
    """
    The positions of all joints, ten times a second, for drawing a film.
    """

    seconds_per_frame: float = 0.1
    """
    The time between two frames.
    """

    next_frame_at: float = field(init=False, default=0.0)
    """
    When the next frame is due, in seconds of the simulation.
    """

    def put_wrist_camera_out_of_place(self, *, axes: tuple[int, int]) -> None:
        """
        :param axes: The two world axes in whose plane the camera is shifted.
        """
        size = self.circumstances.period.equipment.wrist_camera_off
        direction = self.circumstances.wrist_camera_direction
        self.wrist_camera_shift[axes[0]] += size * np.cos(direction)
        self.wrist_camera_shift[axes[1]] += size * np.sin(direction)

    def step(self) -> None:
        super().step()
        if self.data.time >= self.next_frame_at:
            self.frames.append(self.data.qpos.astype(np.float32))
            self.next_frame_at = self.data.time + self.seconds_per_frame

    def cut_film(self) -> np.ndarray:
        """
        End the film and begin a new one at the current moment.

        :return: The frames of the film that ended, one per row.
        """
        film = np.array(self.frames, dtype=np.float32)
        self.frames = []
        self.next_frame_at = self.data.time
        return film


@dataclass(kw_only=True)
class WorkshopCupRun(WorkshopRun, CupRun):
    """
    A cup in the workshop.
    """

    def set_up_scene(self, *, generator: np.random.Generator) -> None:
        super().set_up_scene(generator=generator)
        self.put_wrist_camera_out_of_place(axes=(0, 1))


@dataclass(kw_only=True)
class WorkshopDrawerRun(WorkshopRun, DrawerRun):
    """
    A drawer in the workshop.
    """

    def set_up_scene(self, *, generator: np.random.Generator) -> None:
        super().set_up_scene(generator=generator)
        self.put_wrist_camera_out_of_place(axes=(2, 0))


# %% a failure and everything that could come of it


@dataclass(kw_only=True)
class SimulatedFailure:
    """
    A failure, and what each plan makes of it.

    Every plan starts from the same moment, right after the first try and the tests: a
    person puts everything back when a plan did not work.
    """

    circumstances: WorkshopCase
    """
    What is really the case, which no solution sees.
    """

    failure: Failure
    """
    What the robot measured.
    """

    outcomes: dict[Plan, Outcome]
    """
    What each plan leads to.
    """

    seconds: dict[Plan, float]
    """
    How long each plan takes, in seconds of the robot's time.
    """

    @classmethod
    def start(cls, *, circumstances: WorkshopCase) -> WorkshopRun:
        """
        :param circumstances: A case.
        :return: Its simulation before the first try.
        """
        scenes = Path(__file__).parents[2] / "costly_tries" / "scenes"
        equipment = circumstances.period.equipment
        if circumstances.case.task is Task.CUP:
            return WorkshopCupRun(
                scene=scenes / "cup.xml",
                case=circumstances.case,
                hand_pose=HandPose.pointing_down(),
                circumstances=circumstances,
                hard_grip_force=equipment.hard_grip_force,
            )
        return WorkshopDrawerRun(
            scene=scenes / "drawer.xml",
            case=circumstances.case,
            hand_pose=HandPose.pointing_forward(),
            circumstances=circumstances,
            hard_pull=equipment.hard_pull,
        )

    @classmethod
    def simulate(cls, *, circumstances: WorkshopCase) -> SimulatedFailure | None:
        """
        :param circumstances: A drawn case.
        :return: The failure, or ``None`` when the first try works or something breaks
            before the robot decides.
        """
        run = cls.start(circumstances=circumstances)
        first = run.perform(action=Action(repairs=frozenset()))
        if first.solved or first.damaged:
            return None
        measurements = dict(first.measurements)
        task = circumstances.case.task
        for probe in Probe.available(task=task):
            report = run.perform(action=Action(test=probe))
            measurements |= report.measurements
        if run.damaged or run.solved:
            return None
        moment = run.save()
        reports: dict[Plan, Report] = {}
        for plan in Plan.available(task=task):
            if plan is Plan.CALL_A_PERSON:
                continue
            run.return_to(checkpoint=moment)
            reports[plan] = run.perform(action=Action.from_label(label=plan.value))
        return cls(
            circumstances=circumstances,
            failure=Failure.from_measurements(
                number=circumstances.number,
                task=task,
                colour=circumstances.colour,
                symptom=first.symptom,
                measurements=measurements,
            ),
            outcomes={Plan.CALL_A_PERSON: Outcome.CALLED}
            | {
                plan: Outcome.from_report(report=report)
                for plan, report in reports.items()
            },
            seconds={
                plan: round(report.seconds, 1) for plan, report in reports.items()
            },
        )

    @classmethod
    def draw(
        cls, *, workshop: Workshop, number: int, is_exam: bool
    ) -> SimulatedFailure:
        """
        :param workshop: Where it happens.
        :param number: How many failures came before.
        :param is_exam: Whether it belongs to the exam and not to the stream.
        :return: The first drawn case that fails without damage.
        """
        attempt = 0
        while True:
            found = cls.simulate(
                circumstances=workshop.draw(
                    number=number, is_exam=is_exam, attempt=attempt
                )
            )
            if found is not None:
                return found
            attempt += 1
