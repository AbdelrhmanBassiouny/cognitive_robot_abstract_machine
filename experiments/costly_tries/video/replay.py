"""
Simulates counted runs of costly tries again from their seeds and records them for
drawing.

A replay only counts when every report equals the one saved in the counted run.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path

import numpy as np
from actions import Report, Symptom
from case_tree import CaseTree
from cases import Task
from cup_run import CupRun
from drawer_run import DrawerRun
from experiment_videos.recording import (
    RecordedAction,
    RecordedMeasurement,
    RunRecording,
)
from orders import Aim, Budget
from robot import HandPose
from score import Scoreboard
from study import SetName
from task_run import Manner, TaskRun

# %% what is recorded


class Reading(StrEnum):
    """
    The signals recorded all the time, by the name they are saved under.
    """

    WRIST_FORCE = "wrist_force_n"
    """
    The size of the force the robot read last at its wrist.
    """

    FINGER_OPENING = "finger_opening_mm"
    """
    The opening the robot read last.
    """

    FORCE_ON_OBJECT = "force_on_object_n"
    """
    The force that can damage the object, which only the simulation knows.
    """


class DamageCause(StrEnum):
    """
    What the simulation counted as damage.
    """

    TOO_MUCH_FORCE = "too much force"
    TIPPED_OVER = "tipped over"
    FELL = "fell"


class ObjectPlace(StrEnum):
    """
    Where the object is when it is damaged.
    """

    IN_THE_HAND = "in the hand"
    OUT_OF_THE_HAND = "out of the hand"


@dataclass(kw_only=True)
class RecordedRun(TaskRun, ABC):
    """
    A run that notes its states and readings while it goes on, without changing it.
    """

    recording: RunRecording = field(
        default_factory=lambda: RunRecording(case_name="", method_name="")
    )
    """
    What was noted so far.
    """

    steps_per_sample: int = 4
    """
    How many commands to the servos lie between two samples.
    """

    steps_done: int = field(init=False, default=0)
    """
    How many commands were sent.
    """

    last_force: float = field(init=False, default=0.0)
    """
    The size of the force read last, in newtons.
    """

    last_opening: float = field(init=False, default=0.085)
    """
    The opening read last, in metres.
    """

    open_report: Report | None = field(init=False, default=None)
    """
    The report of the try that is going on.
    """

    def step(self) -> None:
        super().step()
        self.steps_done += 1
        self.note_measurements()
        if self.steps_done % self.steps_per_sample == 0:
            self.note_sample()

    def note_sample(self) -> None:
        """
        Adds the present state and readings to the recording.
        """
        self.recording.seconds.append(float(self.data.time))
        self.recording.positions.append(self.data.qpos.tolist())
        for reading, value in {
            Reading.WRIST_FORCE: self.last_force,
            Reading.FINGER_OPENING: self.last_opening * 1000,
            Reading.FORCE_ON_OBJECT: self.force_on_object,
        }.items():
            self.recording.readings.setdefault(reading, []).append(float(value))

    def note_measurements(self) -> None:
        """
        Adds what the open report gained since the last step to the recording.
        """
        if self.open_report is None:
            return
        start = self.recording.actions[-1].start if self.recording.actions else 0.0
        known = {
            item.measurement_name
            for item in self.recording.measurements
            if item.second > start
        }
        for name, value in self.open_report.measurements.items():
            if name not in known:
                self.recording.measurements.append(
                    RecordedMeasurement(
                        second=float(self.data.time), measurement_name=name, value=value
                    )
                )

    def read_force(self) -> np.ndarray:
        force = super().read_force()
        self.last_force = float(np.linalg.norm(force))
        return force

    def read_opening(self) -> float:
        self.last_opening = super().read_opening()
        return self.last_opening

    def try_task(self, *, manner: Manner, report: Report) -> Symptom:
        self.open_report = report
        return super().try_task(manner=manner, report=report)

    def watch(self) -> None:
        was_damaged = self.damaged
        super().watch()
        if self.damaged and not was_damaged:
            self.recording.damage_second = float(self.data.time)
            self.recording.damage_cause = self.find_damage_cause()
            self.recording.damage_place = (
                ObjectPlace.IN_THE_HAND
                if self.robot_touches_object
                else ObjectPlace.OUT_OF_THE_HAND
            )

    def find_damage_cause(self) -> DamageCause:
        """
        :return: Which limit is passed at this moment.
        """
        return DamageCause.TOO_MUCH_FORCE


@dataclass(kw_only=True)
class RecordedCupRun(RecordedRun, CupRun):
    """
    A recorded run of the cup task.
    """

    def find_damage_cause(self) -> DamageCause:
        if self.force_on_object > self.case.damage_limit:
            return DamageCause.TOO_MUCH_FORCE
        upright = float(self.data.xmat[self.cup_body, 8])
        if upright < self.spill_uprightness:
            return DamageCause.TIPPED_OVER
        return DamageCause.FELL


@dataclass(kw_only=True)
class RecordedDrawerRun(RecordedRun, DrawerRun):
    """
    A recorded run of the drawer task.
    """


# %% one counted run again


@dataclass(kw_only=True)
class RecordedCaseTree(CaseTree):
    """
    A case whose simulation is recorded.
    """

    def start(self) -> TaskRun:
        scenes = Path(__file__).parent.parent / "scenes"
        if self.case.task is Task.CUP:
            return RecordedCupRun(
                scene=scenes / "cup.xml",
                case=self.case,
                hand_pose=HandPose.pointing_down(),
            )
        return RecordedDrawerRun(
            scene=scenes / "drawer.xml",
            case=self.case,
            hand_pose=HandPose.pointing_forward(),
        )


@dataclass(kw_only=True)
class Replay:
    """
    One counted run, simulated again.
    """

    counted: CaseTree
    """
    The case with the reports saved when it was counted.
    """

    case_name: str
    """
    The name of the case.
    """

    method_name: str
    """
    The name of the method.
    """

    action_labels: tuple[str, ...]
    """
    What the method did after the failed first try, as saved.
    """

    reports: list[Report] = field(init=False, default_factory=list)
    """
    The reports of the replay, the first try included.
    """

    recording: RunRecording = field(init=False)
    """
    The replay as it is drawn.
    """

    run: RecordedRun = field(init=False)
    """
    The simulation, with everything that was wrong in the case built in.
    """

    def __post_init__(self) -> None:
        tree = RecordedCaseTree(case=self.counted.case)
        sequence: tuple[str, ...] = ()
        for label in self.sequence:
            begin = tree.run.data.time if tree.run is not None else 0.0
            sequence += (label,)
            if tree.run is None:
                tree.restore(sequence=())
                begin = tree.run.data.time
            tree.run.open_report = None
            tree.run.recording.actions.append(
                RecordedAction(label=label, start=float(begin), end=float("nan"))
            )
            report = tree.look_up(sequence=sequence)
            self.reports.append(report)
            tree.run.open_report = report
            tree.run.note_measurements()
            tree.run.recording.actions[-1] = RecordedAction(
                label=label, start=float(begin), end=float(tree.run.data.time)
            )
        self.run = tree.run
        self.recording = tree.run.recording
        self.recording.case_name = self.case_name
        self.recording.method_name = self.method_name

    @property
    def sequence(self) -> tuple[str, ...]:
        """
        :return: The labels of all actions, the failed first try included.
        """
        return (*self.counted.first, *self.action_labels)

    @property
    def counted_reports(self) -> list[Report]:
        """
        :return: The saved reports of the same actions.
        """
        return [
            self.counted.reports[self.sequence[: end + 1]]
            for end in range(len(self.sequence))
        ]

    @property
    def equals_counted_run(self) -> bool:
        """
        :return: Whether every report, each measured value included, is the saved one.
        """
        return [asdict(item) for item in self.reports] == [
            asdict(item) for item in self.counted_reports
        ]


# %% finding the counted run


@dataclass(kw_only=True)
class CountedRuns:
    """
    The counted runs of costly tries with one try left and orders tuned for solving.
    """

    scoreboard: Scoreboard = field(
        default_factory=lambda: Scoreboard(set_name=SetName.COUNTED)
    )
    """
    The saved results.
    """

    aim: Aim = field(default=Aim(budget=Budget(cost_of_wrong_try=600.0)))
    """
    What the methods were tuned for, and the budget.
    """

    def find_tree(self, *, case_name: str) -> CaseTree:
        """
        :param case_name: The name of a case.
        :return: The counted case.
        """
        return next(
            tree
            for tree in self.scoreboard.trees
            if self.name_tree(tree=tree) == case_name
        )

    def name_tree(self, *, tree: CaseTree) -> str:
        """
        :param tree: A counted case.
        :return: Its name.
        """
        return self.scoreboard.name_case(
            task=tree.case.task, identifier=tree.case.identifier
        )

    def replay(self, *, case_name: str, method_name: str) -> Replay:
        """
        :param case_name: The name of a case.
        :param method_name: The name of a method.
        :return: What the method did there, simulated again.
        """
        tree = self.find_tree(case_name=case_name)
        decision = self.scoreboard.find_decision(
            tree=tree, aim=self.aim, method=method_name
        )
        return Replay(
            counted=tree,
            case_name=case_name,
            method_name=method_name,
            action_labels=tuple(decision["actions"]),
        )
