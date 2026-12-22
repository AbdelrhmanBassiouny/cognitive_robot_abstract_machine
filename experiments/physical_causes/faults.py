"""
The faults a run can carry, the source each belongs to, and what they change.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np

# %% what can be named as the source of a failure


class Source(StrEnum):
    """
    The part of the robot, the object or its surroundings a failure comes from.
    """

    PERCEPTION = "perception"
    OBJECT = "object"
    CAPABILITY = "capability"
    CONTROL = "control"
    EXTERNAL = "external"
    PARAMETER = "parameter"
    PLAN = "plan"
    NONE = "none"


class FaultKind(StrEnum):
    """
    The injected faults.
    """

    NO_FAULT = "no_fault"
    BIASED_POSE = "biased_pose"
    CONFUSED_OBJECT = "confused_object"
    HEAVY_OBJECT = "heavy_object"
    SLIPPERY_OBJECT = "slippery_object"
    WEAK_GRIPPER = "weak_gripper"
    SLUGGISH_ARM = "sluggish_arm"
    OBJECT_PUSHED = "object_pushed"
    OBJECT_TAKEN = "object_taken"
    WRONG_TOOL_OFFSET = "wrong_tool_offset"
    WRONG_CLOSING_WIDTH = "wrong_closing_width"
    WRONG_PLAN = "wrong_plan"

    @property
    def source(self) -> Source:
        """
        :return: The source a run with only this fault fails from.
        """
        return {
            FaultKind.NO_FAULT: Source.NONE,
            FaultKind.BIASED_POSE: Source.PERCEPTION,
            FaultKind.CONFUSED_OBJECT: Source.PERCEPTION,
            FaultKind.HEAVY_OBJECT: Source.OBJECT,
            FaultKind.SLIPPERY_OBJECT: Source.OBJECT,
            FaultKind.WEAK_GRIPPER: Source.CAPABILITY,
            FaultKind.SLUGGISH_ARM: Source.CONTROL,
            FaultKind.OBJECT_PUSHED: Source.EXTERNAL,
            FaultKind.OBJECT_TAKEN: Source.EXTERNAL,
            FaultKind.WRONG_TOOL_OFFSET: Source.PARAMETER,
            FaultKind.WRONG_CLOSING_WIDTH: Source.PARAMETER,
            FaultKind.WRONG_PLAN: Source.PLAN,
        }[self]


class PlanMistake(StrEnum):
    """
    The ways a plan can be wrong.
    """

    CLOSE_MISSING = "close_missing"
    LIFT_MISSING = "lift_missing"
    CLOSE_BEFORE_DESCEND = "close_before_descend"
    OPEN_MISSING = "open_missing"
    LOWER_BEFORE_TRANSFER = "lower_before_transfer"


# %% a fault with its strength


@dataclass(kw_only=True, frozen=True)
class Fault:
    """
    One injected fault.
    """

    kind: FaultKind
    """
    What is wrong.
    """

    strength: float = 0.0
    """
    How wrong, from 0 (weakest drawn) to 1 (strongest drawn).
    """

    direction: float = 0.0
    """
    The direction in the table plane it acts in, in radians.
    """

    variant: int = 0
    """
    Which alternative of the kind it is, such as which other object is confused.
    """

    def scaled(self, *, weakest: float, strongest: float) -> float:
        """
        :param weakest: The value at strength 0.
        :param strongest: The value at strength 1.
        :return: The physical value of this fault, spaced evenly in the logarithm.
        """
        return float(weakest * (strongest / weakest) ** self.strength)

    @property
    def planar_direction(self) -> np.ndarray:
        """
        :return: The unit vector of the direction in the table plane.
        """
        return np.array([np.cos(self.direction), np.sin(self.direction)])


@dataclass(kw_only=True, frozen=True)
class RunSetting:
    """
    Everything that decides one run.
    """

    identifier: str
    """
    The name of the run, which says nothing about its faults.
    """

    seed: int
    """
    The seed of the scene, the randomised physics and the sensor noise.
    """

    faults: tuple[Fault, ...]
    """
    The faults of the run; empty for a run without one.
    """

    def fault_of_kind(self, *, kind: FaultKind) -> Fault | None:
        """
        :param kind: A kind of fault.
        :return: The fault of that kind in this run, None if it has none.
        """
        return next((fault for fault in self.faults if fault.kind is kind), None)

    @property
    def sources(self) -> list[Source]:
        """
        :return: The true sources of the run.
        """
        return [fault.kind.source for fault in self.faults] or [Source.NONE]


# %% drawing runs


def draw_settings(
    *, seed: int, runs_per_kind: int, runs_without_fault: int, pairs: bool, prefix: str
) -> list[RunSetting]:
    """
    :param seed: The seed of the draw.
    :param runs_per_kind: How many runs each kind of fault gets, at evenly spaced
        strengths.
    :param runs_without_fault: How many runs get no fault.
    :param pairs: Whether to add the runs with two faults at once.
    :param prefix: The start of every identifier.
    :return: The runs in a shuffled order, so an identifier tells nothing.
    """
    generator = np.random.default_rng(seed)

    def draw(*, kind: FaultKind, index: int, count: int) -> Fault:
        return Fault(
            kind=kind,
            strength=index / max(count - 1, 1),
            direction=float(generator.uniform(0, 2 * np.pi)),
            variant=index,
        )

    kinds = [kind for kind in FaultKind if kind is not FaultKind.NO_FAULT]
    groups: list[tuple[Fault, ...]] = [() for _ in range(runs_without_fault)]
    groups += [
        (draw(kind=kind, index=index, count=runs_per_kind),)
        for kind in kinds
        for index in range(runs_per_kind)
    ]
    if pairs:
        combinations = [
            (FaultKind.BIASED_POSE, FaultKind.HEAVY_OBJECT),
            (FaultKind.WRONG_TOOL_OFFSET, FaultKind.SLIPPERY_OBJECT),
            (FaultKind.SLUGGISH_ARM, FaultKind.WEAK_GRIPPER),
            (FaultKind.OBJECT_PUSHED, FaultKind.HEAVY_OBJECT),
            (FaultKind.BIASED_POSE, FaultKind.WEAK_GRIPPER),
            (FaultKind.WRONG_CLOSING_WIDTH, FaultKind.OBJECT_PUSHED),
        ]
        groups += [
            tuple(draw(kind=kind, index=2, count=4) for kind in pair)
            for pair in combinations
        ]
    order = generator.permutation(len(groups))
    seeds = generator.integers(0, 2**31 - 1, size=len(groups))
    return [
        RunSetting(
            identifier=f"{prefix}{position:03d}",
            seed=int(seeds[position]),
            faults=groups[chosen],
        )
        for position, chosen in enumerate(order)
    ]
