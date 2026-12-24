"""
What is kept of a run so that it can be drawn afterwards: the states of the simulation, what
the sensors read, and what the robot did when.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

# %% moments


@dataclass(kw_only=True, frozen=True)
class RecordedMeasurement:
    """
    One value the robot measured, and when it knew it.
    """

    second: float
    """
    When, in seconds of the run.
    """

    measurement_name: str
    """
    The name of the value in the saved report, unit included.
    """

    value: float
    """
    The value.
    """


@dataclass(kw_only=True, frozen=True)
class RecordedAction:
    """
    One action of a run and the stretch of time it took.
    """

    label: str
    """
    The label of the action in the saved decisions.
    """

    start: float
    """
    When it began, in seconds of the run.
    """

    end: float
    """
    When it ended, in seconds of the run.
    """


# %% a run


@dataclass(kw_only=True)
class RunRecording:
    """
    A run as it is drawn: sampled states and sensor readings, measurements and actions.
    """

    case_name: str
    """
    The name of the case.
    """

    method_name: str
    """
    The name of the method, empty for the failed first try all methods share.
    """

    seconds: list[float] = field(default_factory=list)
    """
    The time of every sample.
    """

    positions: list[list[float]] = field(default_factory=list)
    """
    The joint positions of the simulation at every sample.
    """

    readings: dict[str, list[float]] = field(default_factory=dict)
    """
    By the name of a signal, unit included, its value at every sample.
    """

    measurements: list[RecordedMeasurement] = field(default_factory=list)
    """
    What the robot measured, in order.
    """

    actions: list[RecordedAction] = field(default_factory=list)
    """
    What the robot did, in order.
    """

    damage_second: float | None = None
    """
    When something was damaged, None if nothing was.
    """

    damage_cause: str = ""
    """
    What the simulation counted as the damage, empty if there was none.
    """

    damage_place: str = ""
    """
    Where the object was then, in words, empty if there was no damage.
    """

    def index_at(self, *, second: float) -> int:
        """
        :param second: A time of the run.
        :return: The last sample not later than it.
        """
        index = int(np.searchsorted(self.seconds, second, side="right")) - 1
        return max(0, min(index, len(self.seconds) - 1))

    def find_measurement(self, *, name: str) -> RecordedMeasurement:
        """
        :param name: The name of a measured value.
        :return: The first time it was measured.
        """
        return next(
            item for item in self.measurements if item.measurement_name == name
        )

    # %% saving

    def save(self, *, path: Path) -> None:
        """
        :param path: The compressed file to write.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        content = asdict(self)
        arrays = {
            "seconds": np.array(content.pop("seconds")),
            "positions": np.array(content.pop("positions")),
        }
        arrays |= {
            f"reading:{name}": np.array(values, dtype=np.float32)
            for name, values in content.pop("readings").items()
        }
        np.savez_compressed(path, text=json.dumps(content), **arrays)

    @classmethod
    def load(cls, *, path: Path) -> RunRecording:
        """
        :param path: A file :meth:`save` wrote.
        :return: The recording.
        """
        with np.load(path) as file:
            content = json.loads(str(file["text"]))
            return cls(
                case_name=content["case_name"],
                method_name=content["method_name"],
                seconds=file["seconds"].tolist(),
                positions=file["positions"].tolist(),
                readings={
                    name.removeprefix("reading:"): file[name].tolist()
                    for name in file.files
                    if name.startswith("reading:")
                },
                measurements=[
                    RecordedMeasurement(**item) for item in content["measurements"]
                ],
                actions=[RecordedAction(**item) for item in content["actions"]],
                damage_second=content["damage_second"],
                damage_cause=content["damage_cause"],
                damage_place=content["damage_place"],
            )
