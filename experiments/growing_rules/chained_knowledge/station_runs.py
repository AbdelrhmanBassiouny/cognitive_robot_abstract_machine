"""
Puts the stations into the physics simulation: failures with noisy measurements, and
tries that show whether an object really bears what a fact says.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from typing_extensions import Any, Self

from actions import Action, Probe
from cases import Case, Problem, Source, Task
from failures import Colour, Ending, Failure, ObjectKind, Outcome, Plan
from stations import Fleet
from statements import Strength
from workshop import Equipment, Period, WorkshopCase
from workshop import Strength as DeliveredStrength
from workshop_runs import SimulatedFailure

# %% what is drawn for the simulation


@dataclass(kw_only=True, frozen=True)
class StationCase:
    """
    One object at one station, with everything that chance decides.
    """

    seed: tuple[int, ...]
    """
    Decides everything that is left to chance.
    """

    strength: Strength
    """
    What stands before the robot, and what it bears.
    """

    @property
    def task(self) -> Task:
        """
        What the robot is to do with it.
        """
        return Task(self.strength.kind.value)

    @property
    def possible_causes(self) -> tuple[Source, ...]:
        """
        What can be wrong.
        """
        return (
            *Source.told(task=self.task),
            Source.OVERFULL if self.task is Task.CUP else Source.STOOL_IN_THE_WAY,
        )

    def make_circumstances(self, *, causes: tuple[Source, ...]) -> WorkshopCase:
        """
        :param causes: What is wrong.
        :return: The case for the simulation.
        """
        generator = np.random.default_rng([*self.seed, 1])
        delivered = (
            DeliveredStrength.STRONG if self.strength.bears else DeliveredStrength.WEAK
        )
        weakest, strongest = delivered.value[0 if self.task is Task.CUP else 1]
        return WorkshopCase(
            case=Case(
                identifier="_".join(str(one) for one in self.seed),
                task=self.task,
                seed=int(generator.integers(2**31 - 1)),
                problems=tuple(
                    Problem(
                        source=cause,
                        strength=float(generator.uniform()),
                        direction=float(generator.uniform(0, 2 * np.pi)),
                    )
                    for cause in causes
                ),
                damage_limit=float(generator.uniform(weakest, strongest)),
            ),
            number=0,
            colour=self.strength.colour,
            period=Period(
                first_number=0,
                causes={},
                equipment=Equipment(hard_grip_force=40.0, hard_pull=150.0),
                strengths={},
                shiny=self.strength.colour,
            ),
            wrist_camera_direction=0.0,
        )

    def breaks(self) -> bool:
        """
        :return: Whether the object breaks when the robot squeezes the cup harder, or
            pulls harder at the locked drawer.
        """
        is_cup = self.task is Task.CUP
        circumstances = self.make_circumstances(
            causes=() if is_cup else (Source.LOCKED,)
        )
        plan = Plan.SQUEEZE if is_cup else Plan.PULL_HARDER
        run = SimulatedFailure.start(circumstances=circumstances)
        run.perform(action=Action.from_label(label=plan.value))
        return run.peak_force > circumstances.case.damage_limit


# %% failures with everything that could come of them


@dataclass(kw_only=True, frozen=True)
class StationFailure:
    """
    A failure at a station of the simulation.
    """

    station: int
    """
    The number of the station.
    """

    failure: Failure
    """
    What the robot measured, with noise.
    """

    outcomes: dict[Plan, Outcome]
    """
    What each plan leads to; only the drawing and the counting read it.
    """

    @classmethod
    def draw(cls, *, lot_number: int, station: int, number: int) -> Self:
        """
        :param lot_number: The lot.
        :param station: The number of a station.
        :param number: Which failure of this station.
        :return: The first drawn case that fails without damage.
        """
        fleet = Fleet(lot_number=lot_number)
        attempt = 0
        while True:
            seed = (lot_number, station, number, attempt)
            generator = np.random.default_rng([*seed, 0])
            strengths = fleet.stations[station].strengths
            case = StationCase(
                seed=seed, strength=strengths[int(generator.integers(len(strengths)))]
            )
            causes = generator.choice(
                case.possible_causes,
                size=2 if generator.uniform() < 0.25 else 1,
                replace=False,
            )
            simulated = SimulatedFailure.simulate(
                circumstances=case.make_circumstances(
                    causes=tuple(Source(cause) for cause in causes)
                )
            )
            if simulated is not None:
                return cls(
                    station=station,
                    failure=simulated.failure,
                    outcomes=simulated.outcomes,
                )
            attempt += 1

    @property
    def solving_plans(self) -> list[Plan]:
        """
        The plans that work.
        """
        return [
            plan for plan, found in self.outcomes.items() if found is Outcome.SOLVED
        ]

    def to_json(self) -> dict[str, Any]:
        """
        :return: The failure as plain values.
        """
        return {
            "station": self.station,
            "failure": self.failure.known,
            "outcomes": {plan.name: one.name for plan, one in self.outcomes.items()},
        }

    @classmethod
    def from_json(cls, *, data: dict[str, Any]) -> Self:
        """
        :param data: What :meth:`to_json` returned.
        :return: The failure.
        """
        known = data["failure"]
        chosen = {
            "kind": ObjectKind[known["kind"]],
            "colour": Colour[known["colour"]],
            "ending": Ending[known["ending"]],
        }
        return cls(
            station=data["station"],
            failure=Failure(**known | chosen),
            outcomes={
                Plan[name]: Outcome[found] for name, found in data["outcomes"].items()
            },
        )


# %% simulating one lot


@dataclass(kw_only=True)
class StationSimulation:
    """
    Simulates the stations of one lot and keeps what came of it in two files.
    """

    lot_number: int
    """
    The lot.
    """

    failures_per_station: int = 7
    """
    How many failures are simulated at each station; the drawing chooses four.
    """

    tries_per_fact: int = 10
    """
    How often a fact is tried.
    """

    @property
    def failures_path(self) -> Path:
        """
        Where the failures are.
        """
        return Path(__file__).parent / "simulated" / f"failures_{self.lot_number}.json"

    @property
    def facts_path(self) -> Path:
        """
        Where the tried facts are.
        """
        return Path(__file__).parent / "simulated" / f"facts_{self.lot_number}.json"

    def simulate_failures(self, *, pool: ProcessPoolExecutor) -> None:
        """
        :param pool: Where the simulations run.
        """
        running = [
            pool.submit(
                StationFailure.draw,
                lot_number=self.lot_number,
                station=station,
                number=number,
            )
            for station in Fleet(lot_number=self.lot_number).simulated
            for number in range(self.failures_per_station)
        ]
        lines = [json.dumps(one.result().to_json()) for one in running]
        write_lines(path=self.failures_path, lines=lines)

    def load_failures(self) -> list[StationFailure]:
        """
        :return: The simulated failures.
        """
        return [
            StationFailure.from_json(data=one)
            for one in json.loads(self.failures_path.read_text())
        ]

    def try_facts(self, *, number_of_facts: int, pool: ProcessPoolExecutor) -> None:
        """
        :param number_of_facts: How many facts are drawn from the simulated stations.
        :param pool: Where the simulations run.
        """
        fleet = Fleet(lot_number=self.lot_number)
        facts = [
            (station, strength)
            for station in fleet.simulated
            for strength in fleet.stations[station].strengths
        ]
        order = np.random.default_rng([self.lot_number, 7]).permutation(len(facts))
        chosen = [facts[place] for place in order[:number_of_facts]]
        running = [
            [
                pool.submit(
                    StationCase(
                        seed=(self.lot_number, 1000, number, attempt), strength=strength
                    ).breaks
                )
                for attempt in range(self.tries_per_fact)
            ]
            for number, (_, strength) in enumerate(chosen)
        ]
        lines = [
            json.dumps(
                {
                    "station": station,
                    "kind": strength.kind.name,
                    "colour": strength.colour.name,
                    "bears": strength.bears,
                    "tries": len(tries),
                    "tries_that_agree": sum(
                        one.result() is not strength.bears for one in tries
                    ),
                }
            )
            for (station, strength), tries in zip(chosen, running)
        ]
        write_lines(path=self.facts_path, lines=lines)


def write_lines(*, path: Path, lines: list[str]) -> None:
    """
    :param path: Where to write.
    :param lines: The elements of a list, one per line.
    """
    path.parent.mkdir(exist_ok=True)
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lots", type=int, nargs="+", required=True)
    parser.add_argument("--facts-per-lot", type=int, default=40)
    parser.add_argument("--workers", type=int, default=3)
    arguments = parser.parse_args()
    with ProcessPoolExecutor(arguments.workers) as workers:
        for number in arguments.lots:
            simulation = StationSimulation(lot_number=number)
            simulation.simulate_failures(pool=workers)
            simulation.try_facts(number_of_facts=arguments.facts_per_lot, pool=workers)
            print(f"lot {number} is simulated", flush=True)
