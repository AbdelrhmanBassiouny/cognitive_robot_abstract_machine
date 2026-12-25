"""
Tests the instrument: makes known faults by hand and asks whether the signs see each one,
and whether a job that was hurt on purpose is reported as hurt.

python plant_faults.py <seed> <file for the record>
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy
from scipy.spatial.transform import Rotation

from jobs import all_jobs
from room import Room
from run_chain import ChainRunner
from signs import Finding, Rules, Sign

# %% faults


@dataclass(kw_only=True)
class FaultPlanter:
    """
    Makes faults in one kitchen, each from the same fresh start.
    """

    room: Room
    """
    The kitchen.
    """

    start: numpy.ndarray
    """
    The fresh start.
    """

    plate: str = "AlignSilverware__plate"
    """
    The thing the faults are made on.
    """

    def _place_(self, *, thing: str, to: numpy.ndarray, turn: Rotation) -> None:
        """
        :param thing: A thing.
        :param to: Where to put it, without physics.
        :param turn: How to turn it.
        """
        address = self.room.joint_position[thing]
        self.room.data.qpos[address : address + 3] = to
        self.room.data.qpos[address + 3 : address + 7] = turn.as_quat(scalar_first=True)
        mujoco.mj_forward(self.room.model, self.room.data)

    def _floor_below_(self, *, thing: str, height: float) -> numpy.ndarray:
        """
        :param thing: A thing.
        :param height: How high above the floor.
        :return: A point over open floor close to the thing.
        """
        here = self.room.pose(thing)[0]
        for reach in numpy.arange(0.4, 3.0, 0.1):
            for angle in numpy.arange(12) * numpy.pi / 6:
                aside = reach * numpy.array([numpy.cos(angle), numpy.sin(angle), 0])
                if self.room.is_open_floor(here + aside):
                    return numpy.array([*(here + aside)[:2], height])
        raise ValueError(thing)

    def plant(self, sign: Sign) -> None:
        """
        :param sign: The kind of fault to make on the plate, or on the furniture.
        """
        room = self.room
        here, turn = room.pose(self.plate)
        up = numpy.array([0, 0, 0.01])
        if sign in (Sign.ON_FLOOR, Sign.FELL):
            floor = self._floor_below_(thing=self.plate, height=0.6)
            self._place_(thing=self.plate, to=floor, turn=turn)
        elif sign == Sign.TIPPED:
            over = Rotation.from_euler("x", 180, degrees=True) * turn
            self._place_(thing=self.plate, to=here + 6 * up, turn=over)
        elif sign == Sign.MOVED:
            aside = numpy.array([0.06, 0.0, 0.0])
            self._place_(thing=self.plate, to=here + aside + up, turn=turn)
        elif sign == Sign.TURNED:
            around = Rotation.from_euler("z", 60, degrees=True) * turn
            self._place_(thing=self.plate, to=here + up, turn=around)
        elif sign == Sign.PRESSED:
            speed = room.joint_speed[self.plate]
            room.data.qfrc_applied[speed + 2] = -150.0
            room.settle(seconds=0.2)
            room.data.qfrc_applied[speed + 2] = 0.0
        elif sign == Sign.FURNITURE:
            joint = room.model.joint(next(iter(room.snapshot().openings)))
            low, high = joint.range
            room.data.qpos[joint.qposadr[0]] += 0.3 * (high - low)

    def see(self, sign: Sign) -> list[Finding]:
        """
        :param sign: The kind of fault to make.
        :return: What the rules say about it, as if a job had done it.
        """
        room = self.room
        room.load(self.start)
        before = room.snapshot()
        self.plant(sign)
        room.settle(seconds=1.5)
        after = room.snapshot()
        loads = dict(zip(room.names, room.recorder.loads))
        nothing: set[str] = set()
        return Rules().damage(
            before=before,
            after=after,
            loads=loads,
            standing=room.standing,
            asked_for=nothing,
        ) + Rules().unwanted_changes(before=before, after=after, asked_for=nothing)

    def hurt(self, *, thing: str, job: str, runner: ChainRunner) -> dict:
        """
        Puts a thing on the floor and does a job that needs it.

        :param thing: The thing.
        :param job: The job.
        :param runner: Does and repeats the job.
        :return: Whether the job was done, and what the search for the reason says.
        """
        self.room.load(self.start)
        turn = self.room.pose(thing)[1]
        floor = self._floor_below_(thing=thing, height=0.1)
        self._place_(thing=thing, to=floor, turn=turn)
        self.room.settle(seconds=1.0)
        state = self.room.save()
        record = runner.do(job=job)
        found = {"thing": thing, "job": job, "done": record.is_done}
        if not record.is_done:
            found |= runner.look_into(
                job=job, start=self.start, state=state, harmed={thing}
            )
        return found


if __name__ == "__main__":
    number, file = int(sys.argv[1]), Path(sys.argv[2])
    kitchen = Room(jobs=tuple(all_jobs()), seed=number)
    planter = FaultPlanter(room=kitchen, start=kitchen.save())
    chain = ChainRunner(room=kitchen, order=[], pictures=file.parent)
    planted = [Sign.ON_FLOOR, Sign.FELL, Sign.TIPPED, Sign.MOVED, Sign.TURNED]
    planted += [Sign.PRESSED, Sign.FURNITURE]
    seen = {
        sign: [
            [finding.thing, finding.sign, finding.amount]
            for finding in planter.see(sign)
        ]
        for sign in planted
    }
    hurt = [
        planter.hurt(thing=thing, job=job, runner=chain)
        for thing, job in (
            ("AlignSilverware__plate", "AlignSilverware"),
            ("BreadAndCheese__container", "BreadAndCheese"),
        )
    ]
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"seed": number, "seen": seen, "hurt": hurt}, indent=1))
    for sign, findings in seen.items():
        print(sign, "->", findings)
    print(*hurt, sep="\n")
