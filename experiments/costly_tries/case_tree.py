"""
Every sequence of actions on one case, each simulated once.

All methods meet the same case with the same noise: two methods that do the same after the
first failure get the same result.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from actions import Action, Report, Symptom
from cases import Case, Problem, Source, Task
from cup_run import CupRun
from drawer_run import DrawerRun
from robot import HandPose
from task_run import Checkpoint, TaskRun

# %% the tree of one case


@dataclass(kw_only=True)
class CaseTree:
    """
    One case with the reports of all action sequences asked for so far.
    """

    case: Case
    """
    The case.
    """

    reports: dict[tuple[str, ...], Report] = field(default_factory=dict)
    """
    The report of the last action of each sequence, by the labels of the sequence. Every
    sequence starts with the first plain try.
    """

    run: TaskRun | None = None
    """
    The simulation, made when first needed.
    """

    checkpoints: dict[tuple[str, ...], Checkpoint] = field(default_factory=dict)
    """
    The state after each sequence simulated by this object.
    """

    @property
    def first(self) -> tuple[str, ...]:
        """
        :return: The sequence of only the first plain try.
        """
        return (Action(repairs=frozenset()).label,)

    def start(self) -> TaskRun:
        """
        :return: The simulation of the case before anything was done.
        """
        scenes = Path(__file__).parent / "scenes"
        if self.case.task is Task.CUP:
            return CupRun(
                scene=scenes / "cup.xml",
                case=self.case,
                hand_pose=HandPose.pointing_down(),
            )
        return DrawerRun(
            scene=scenes / "drawer.xml",
            case=self.case,
            hand_pose=HandPose.pointing_forward(),
        )

    def restore(self, *, sequence: tuple[str, ...]) -> None:
        """
        Brings the simulation to the state after a sequence.

        :param sequence: The labels of the actions.
        """
        if self.run is None:
            self.run = self.start()
            self.checkpoints[()] = self.run.save()
        if sequence not in self.checkpoints:
            self.restore(sequence=sequence[:-1])
            self.reports[sequence] = self.run.perform(
                action=Action.from_label(label=sequence[-1])
            )
            self.checkpoints[sequence] = self.run.save()
        self.run.return_to(checkpoint=self.checkpoints[sequence])

    def look_up(self, *, sequence: tuple[str, ...]) -> Report:
        """
        :param sequence: The labels of the actions from the first try on.
        :return: The report of its last action, simulated if it was not yet.
        """
        if sequence not in self.reports:
            self.restore(sequence=sequence)
        return self.reports[sequence]

    @property
    def is_recoverable_failure(self) -> bool:
        """
        :return: Whether the first try failed without damage, so that there is something to
            repair.
        """
        report = self.look_up(sequence=self.first)
        return not report.solved and not report.damaged

    # %% saving

    def to_json(self) -> dict[str, object]:
        """
        :return: The case and its reports as plain values.
        """
        return {
            "case": asdict(self.case),
            "reports": [
                {"sequence": list(sequence), **asdict(report)}
                for sequence, report in self.reports.items()
            ],
        }

    @classmethod
    def from_json(cls, *, data: dict[str, object]) -> CaseTree:
        """
        :param data: What :meth:`to_json` returned.
        :return: The case with its reports.
        """
        case = data["case"]
        problems = tuple(
            Problem(
                source=Source(item["source"]),
                strength=item["strength"],
                direction=item["direction"],
            )
            for item in case["problems"]
        )
        reports = {}
        for item in data["reports"]:
            content = {
                name: value for name, value in item.items() if name != "sequence"
            }
            symptom = content.pop("symptom")
            reports[tuple(item["sequence"])] = Report(
                **content, symptom=None if symptom is None else Symptom(symptom)
            )
        return cls(
            case=Case(**{**case, "task": Task(case["task"]), "problems": problems}),
            reports=reports,
        )
