"""
What is measured about the things of a kitchen, and the rules that turn it into damage and
unwanted changes. Needs no simulator.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum

import numpy

# %% what is measured


@dataclass(kw_only=True, frozen=True)
class Pose:
    """
    Where a thing is.
    """

    position: tuple[float, float, float]
    """
    Its middle, in metres.
    """

    quaternion: tuple[float, float, float, float]
    """
    How it is turned, the real part first.
    """

    bottom: float
    """
    How high its lowest point is above the floor, in metres.
    """

    def distance_to(self, other: Pose) -> float:
        """
        :param other: Another pose.
        :return: How far apart the two are, in metres.
        """
        return float(numpy.linalg.norm(numpy.subtract(self.position, other.position)))

    def angle_to(self, other: Pose) -> float:
        """
        :param other: Another pose.
        :return: By how much the thing is turned between the two, in degrees.
        """
        product = abs(float(numpy.dot(self.quaternion, other.quaternion)))
        return float(numpy.degrees(2 * numpy.arccos(min(1.0, product))))

    @property
    def upward(self) -> numpy.ndarray:
        """
        :return: Where the thing's own upward direction points.
        """
        w, x, y, z = self.quaternion
        return numpy.array(
            [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]
        )

    def tilt_from(self, other: Pose) -> float:
        """
        :param other: The pose in which the thing stood.
        :return: The angle between its upward directions, in degrees. Turning on the spot
            is no tilt.
        """
        cosine = float(numpy.dot(self.upward, other.upward))
        return float(numpy.degrees(numpy.arccos(numpy.clip(cosine, -1.0, 1.0))))


@dataclass(kw_only=True, frozen=True)
class Snapshot:
    """
    A kitchen at rest.
    """

    things: dict[str, Pose]
    """
    Where every movable thing is, by its name in the shared kitchen.
    """

    openings: dict[str, float]
    """
    How far every joint of the furniture is moved, as a share of its range.
    """

    resting_on: dict[str, list[str]] = field(default_factory=dict)
    """
    The other movable things each thing lies on or in.
    """

    def to_json(self) -> dict:
        """
        :return: The snapshot as plain data.
        """
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> Snapshot:
        """
        :param data: What :meth:`to_json` returned.
        :return: The snapshot.
        """
        return cls(
            things={
                name: Pose(
                    position=tuple(pose["position"]),
                    quaternion=tuple(pose["quaternion"]),
                    bottom=pose["bottom"],
                )
                for name, pose in data["things"].items()
            },
            openings=data["openings"],
            resting_on=data["resting_on"],
        )


@dataclass(kw_only=True)
class Loads:
    """
    What a thing went through while a job was done.
    """

    fall: float = 0.0
    """
    The deepest fall through free air, in metres.
    """

    force: float = 0.0
    """
    The highest sum of the contact forces on it, averaged over 10 ms, in newtons.
    """


# %% rules


class Sign(StrEnum):
    """
    The kinds of damage and of change.
    """

    ON_FLOOR = "on the floor"
    FELL = "fell"
    PRESSED = "pressed hard"
    TIPPED = "tipped over"
    MOVED = "moved"
    TURNED = "turned"
    CAME_OUT = "came out of its container"
    FURNITURE = "furniture moved"


@dataclass(kw_only=True, frozen=True)
class Finding:
    """
    One sign on one thing.
    """

    thing: str
    """
    The thing, or the joint of the furniture.
    """

    sign: Sign
    """
    What is wrong with it.
    """

    amount: float
    """
    How much: metres, degrees, newtons or a share of the range.
    """

    asked_for: bool = False
    """
    Whether the job asked for this thing to be moved.
    """


@dataclass(kw_only=True, frozen=True)
class Rules:
    """
    From where on something counts.
    """

    floor: float = 0.10
    """
    A thing whose lowest point is below this height is on the floor, in metres.
    """

    fall: float = 0.20
    """
    A free fall of this depth counts as damage, in metres.
    """

    force: float = 100.0
    """
    A contact force of this size counts as damage, in newtons.
    """

    tilt: float = 45.0
    """
    A standing thing tilted this far has tipped over, in degrees.
    """

    distance: float = 0.05
    """
    A thing that nobody asked to move has moved from here on, in metres.
    """

    angle: float = 30.0
    """
    A thing that nobody asked to move is turned from here on, in degrees.
    """

    opening: float = 0.05
    """
    Furniture nobody asked to move has moved from here on, as a share of its range.
    """

    def damage(
        self,
        *,
        before: Snapshot,
        after: Snapshot,
        loads: dict[str, Loads],
        standing: set[str],
        asked_for: set[str],
    ) -> list[Finding]:
        """
        :param before: The kitchen before the job.
        :param after: The kitchen after it.
        :param loads: What each thing went through meanwhile.
        :param standing: The things that are meant to stand upright.
        :param asked_for: The things the job asks to move.
        :return: What is damaged by this job, also things the job was about.
        """
        found = []
        for name, now in after.things.items():
            then = before.things[name]
            load = loads.get(name, Loads())
            tilt = now.tilt_from(then)
            signs = [
                (Sign.ON_FLOOR, now.bottom, now.bottom < self.floor <= then.bottom),
                (Sign.FELL, load.fall, load.fall >= self.fall),
                (Sign.PRESSED, load.force, load.force >= self.force),
                (Sign.TIPPED, tilt, name in standing and tilt >= self.tilt),
            ]
            found += [
                Finding(
                    thing=name, sign=sign, amount=amount, asked_for=name in asked_for
                )
                for sign, amount, holds in signs
                if holds
            ]
        return found

    def unwanted_changes(
        self, *, before: Snapshot, after: Snapshot, asked_for: set[str]
    ) -> list[Finding]:
        """
        :param before: The kitchen before the job.
        :param after: The kitchen after it.
        :param asked_for: The things the job asks to move.
        :return: What else is different. A thing that was carried along in or on one the
            job asked for, and still is there, counts as asked for.
        """
        found = []
        for name, now in after.things.items():
            then = before.things[name]
            if name in asked_for or self.was_carried_along(
                name=name, before=before, after=after, asked_for=asked_for
            ):
                continue
            distance, angle = now.distance_to(then), now.angle_to(then)
            if distance >= self.distance:
                found.append(Finding(thing=name, sign=Sign.MOVED, amount=distance))
            elif angle >= self.angle:
                found.append(Finding(thing=name, sign=Sign.TURNED, amount=angle))
            left = set(before.resting_on.get(name, [])) - set(
                after.resting_on.get(name, [])
            )
            if left and distance >= self.distance:
                found.append(Finding(thing=name, sign=Sign.CAME_OUT, amount=distance))
        for joint, opening in after.openings.items():
            shift = abs(opening - before.openings[joint])
            if shift >= self.opening:
                found.append(Finding(thing=joint, sign=Sign.FURNITURE, amount=shift))
        return found

    @staticmethod
    def was_carried_along(
        *, name: str, before: Snapshot, after: Snapshot, asked_for: set[str]
    ) -> bool:
        """
        :param name: A thing the job did not ask for.
        :param before: The kitchen before the job.
        :param after: The kitchen after it.
        :param asked_for: The things the job asks to move.
        :return: Whether it lay on or in one of them and still does.
        """
        carriers = set(before.resting_on.get(name, [])) & asked_for
        return bool(carriers & set(after.resting_on.get(name, [])))
