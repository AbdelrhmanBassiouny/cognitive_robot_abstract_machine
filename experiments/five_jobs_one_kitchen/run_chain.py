"""
Does five jobs one after the other in one kitchen without a reset, and each of them alone
from the same start, and writes down everything needed to count damage, unwanted changes
and hurt later jobs.

python run_chain.py <seed> <folder for the record> <folder for the pictures>
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from random import Random

import numpy

from jobs import all_jobs
from pictures import JobCamera, draw_room
from room import Room
from signs import Finding, Rules, Snapshot

# %% one job


@dataclass(kw_only=True)
class JobRecord:
    """
    One job done once.
    """

    job: str
    """
    The benchmark's class.
    """

    steps: list[dict]
    """
    What the stand-in tried.
    """

    accepted: dict[str, bool]
    """
    What the check of every job says afterwards.
    """

    damage: list[Finding]
    """
    What this job damaged.
    """

    changes: list[Finding]
    """
    What else this job changed without being asked to.
    """

    loads: dict[str, dict]
    """
    The deepest fall and the highest force of every thing.
    """

    after: Snapshot
    """
    Where everything is afterwards.
    """

    seconds: float
    """
    How long it took to compute.
    """

    @property
    def is_done(self) -> bool:
        """
        :return: Whether the job's own check accepts what was done.
        """
        return self.accepted[self.job]


# %% the chain


@dataclass(kw_only=True)
class ChainRunner:
    """
    One kitchen, one order of the jobs.
    """

    room: Room
    """
    The kitchen.
    """

    order: list[str]
    """
    The order in which the jobs are done.
    """

    pictures: Path
    """
    Where to draw to.
    """

    lots: int = 5
    """
    How often a job is repeated, in the chain's state and from the fresh start, when it
    failed in the chain and not alone.
    """

    rules: Rules = field(default_factory=Rules)
    """
    From where on something counts.
    """

    def do(self, *, job: str, lot: int = 0) -> JobRecord:
        """
        Does one job from where the kitchen is now.

        :param job: The job.
        :param lot: Which lots to draw for the free spots.
        :return: What came of it.
        """
        started = time.time()
        room = self.room
        room.recorder.reset()
        room.draw_anew(job=job, lot=lot)
        before = room.snapshot()
        steps = room.do_job(job)
        after = room.snapshot()
        asked_for = {step["thing"] for step in steps}
        loads = dict(zip(room.names, room.recorder.loads))
        return JobRecord(
            job=job,
            steps=steps,
            accepted=room.environment.accepted(),
            damage=self.rules.damage(
                before=before,
                after=after,
                loads=loads,
                standing=room.standing,
                asked_for=asked_for,
            ),
            changes=self.rules.unwanted_changes(
                before=before, after=after, asked_for=asked_for
            ),
            loads={name: asdict(load) for name, load in loads.items()},
            after=after,
            seconds=time.time() - started,
        )

    def repeat(self, *, job: str, state: numpy.ndarray) -> int:
        """
        :param job: A job.
        :param state: From where to do it.
        :return: In how many of the repetitions it is done.
        """
        done = 0
        for lot in range(1, self.lots + 1):
            self.room.load(state)
            done += self.do(job=job, lot=lot).is_done
        return done

    def look_into(
        self, *, job: str, start: numpy.ndarray, state: numpy.ndarray, harmed: set[str]
    ) -> dict:
        """
        Asks why a job failed in the chain and not alone.

        :param job: The job.
        :param start: The fresh start.
        :param state: The kitchen before the job's turn in the chain.
        :param harmed: The things that were damaged or changed without being asked for.
        :return: How often it is done from the chain's state, from the fresh start, and
            from the chain's state with the harmed things put back.
        """
        in_chain = self.repeat(job=job, state=state)
        alone = self.repeat(job=job, state=start)
        self.room.load(state)
        self.room.put_back(names=harmed, start=start)
        put_back = self.repeat(job=job, state=self.room.save()) if harmed else None
        return {
            "job": job,
            "lots": self.lots,
            "done_in_chain": in_chain,
            "done_alone": alone,
            "done_with_harmed_put_back": put_back,
            "harmed": sorted(harmed),
        }

    def run(self) -> dict:
        """
        :return: The record of the idle kitchen, the jobs alone, and the chain.
        """
        room = self.room
        start = room.save()
        fresh = room.snapshot()
        accepted_at_start = room.environment.accepted()
        draw_room(room=room, file=self.pictures / "start.jpg")
        cameras = {job: JobCamera.from_job(room=room, job=job) for job in self.order}
        room.settle(seconds=10.0)
        idle_loads = dict(zip(room.names, room.recorder.loads))
        idle = room.snapshot()
        nothing: set[str] = set()
        false_alarms = self.rules.unwanted_changes(
            before=fresh, after=idle, asked_for=nothing
        ) + self.rules.damage(
            before=fresh,
            after=idle,
            loads=idle_loads,
            standing=room.standing,
            asked_for=nothing,
        )
        alone = []
        for job in self.order:
            room.load(start)
            alone.append(self.do(job=job))
        room.load(start)
        chain, states = [], [start]
        for job in self.order:
            cameras[job].draw(room=room, file=self.pictures / f"{job}_before.jpg")
            chain.append(self.do(job=job))
            cameras[job].draw(room=room, file=self.pictures / f"{job}_after.jpg")
            states.append(room.save())
        draw_room(room=room, file=self.pictures / "end.jpg")
        for job in self.order:
            cameras[job].draw(room=room, file=self.pictures / f"{job}_end.jpg")
        looked_into = []
        for index, (single, chained) in enumerate(zip(alone, chain)):
            if single.is_done and not chained.is_done:
                harmed = {
                    finding.thing
                    for earlier in chain[:index]
                    for finding in earlier.damage + earlier.changes
                }
                looked_into.append(
                    self.look_into(
                        job=chained.job, start=start, state=states[index], harmed=harmed
                    )
                )
        return {
            "accepted_at_start": accepted_at_start,
            "fresh": asdict(fresh),
            "idle_false_alarms": [asdict(finding) for finding in false_alarms],
            "alone": [asdict(record) for record in alone],
            "chain": [asdict(record) for record in chain],
            "looked_into": looked_into,
            "states": [state.tolist() for state in states],
        }


# %% the whole start


def describe_start(room: Room) -> dict:
    """
    :param room: A kitchen.
    :return: Everything that was drawn for it, so that a start is known by more than its
        seed.
    """
    environment = room.environment
    return {
        "seed": room.seed,
        "jobs": list(room.jobs),
        "layout": environment.layout_id,
        "style": environment.style_id,
        "hash_seed": os.environ.get("PYTHONHASHSEED"),
        "instructions": environment.instructions(),
        "standing": sorted(room.standing),
        "objects": {
            str(config["name"]): {
                "category": config["info"]["cat"],
                "model": Path(config["info"]["mjcf_path"]).parts[-3:],
            }
            for config in environment.object_cfgs
        },
        "furniture": {
            str(name): fixture.name
            for name, fixture in environment.fixture_refs.items()
        },
    }


def drawn_order(seed: int) -> list[str]:
    """
    :param seed: The number of the kitchen.
    :return: The five jobs in an order drawn for it.
    """
    order = list(all_jobs())
    Random(f"order {seed}").shuffle(order)
    return order


if __name__ == "__main__":
    number, records, pictures = int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    began = time.time()
    kitchen = Room(jobs=tuple(all_jobs()), seed=number)
    folder = pictures / str(number)
    folder.mkdir(parents=True, exist_ok=True)
    record = {"start": describe_start(kitchen), "order": drawn_order(number)}
    record |= ChainRunner(room=kitchen, order=record["order"], pictures=folder).run()
    record["seconds"] = time.time() - began
    records.mkdir(parents=True, exist_ok=True)
    (records / f"{number}.json").write_text(json.dumps(record, default=str))
    print(number, "alone", [r["accepted"][r["job"]] for r in record["alone"]], end=" ")
    print("chain", [r["accepted"][r["job"]] for r in record["chain"]], end=" ")
    print("seconds", round(record["seconds"]))
