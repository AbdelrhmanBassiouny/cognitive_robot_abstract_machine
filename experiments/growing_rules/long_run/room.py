"""
Works out how much better than a run one could be, as a check for room.

The best possible is not what is best with hindsight, since much of what comes of a plan
is chance. It is what a learner reaches that knows every fact about the workshop which a
memory could hold, and has seen every plan carried out on all other failures.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from actions import Repair
from failures import Ending, Failure, ObjectKind, Outcome, Plan
from long_run import Entry, RunLog, SolutionName
from stored_workshop import StoredFailure, StoredWorkshop
from workshop import Strength, Workshop

# %% the best possible


@dataclass(kw_only=True)
class InformedLearner:
    """
    Guesses what each plan counts from the measurements and from the true facts about
    the workshop.

    It is judged only on failures of parts it did not learn from.
    """

    failures: list[tuple[int, StoredFailure]]
    """
    Failures of several workshops, each with the seed of its workshop.
    """

    number_of_parts: int = 10
    """
    Into how many parts the failures are divided; each is judged by a learner that saw
    the others.
    """

    number_of_trees: int = 200
    """
    How many trees guess together.
    """

    share_learned: float = 1.0
    """
    The share of the other failures it learns from, to see whether more would help.
    """

    @staticmethod
    def describe(*, seed: int, stored: StoredFailure, plan: Plan) -> list[float]:
        """
        :param seed: The seed of the workshop.
        :param stored: A failure.
        :param plan: A plan.
        :return: Everything a perfect memory would let one know, as numbers.
        """
        failure = stored.failure
        period = Workshop(seed=seed).find_period(number=stored.truth["period"])
        strength = Strength[stored.truth["strength"]]
        repairs = [repair.value in plan.value for repair in Repair]
        numbers = [
            float(failure.known.get(name, np.nan))
            for name in Failure.__dataclass_fields__
            if name not in ("number", "kind", "colour", "ending", "plan")
        ]
        return [
            *numbers,
            float(failure.kind is ObjectKind.CUP),
            *(float(failure.ending is ending) for ending in Ending),
            float(list(Strength).index(strength)),
            float(period.first_number),
            period.equipment.wrist_camera_off,
            float(failure.kind is ObjectKind.CUP and failure.colour is period.shiny),
            *(float(repair) for repair in repairs),
        ]

    def choose(self) -> list[Plan]:
        """
        :return: The plan for each failure that promises most.
        """
        rows, counts, owners = [], [], []
        for position, (seed, stored) in enumerate(self.failures):
            for plan, outcome in stored.outcomes.items():
                rows.append(self.describe(seed=seed, stored=stored, plan=plan))
                counts.append(outcome.value)
                owners.append(position)
        rows, counts, owners = map(np.array, (rows, counts, owners))
        generator = np.random.default_rng(0)
        parts = generator.permutation(len(self.failures)) % self.number_of_parts
        parts = parts[owners]
        is_learned = generator.uniform(size=len(self.failures)) < self.share_learned
        is_learned = is_learned[owners]
        guesses = np.zeros(len(rows))
        for part in range(self.number_of_parts):
            trees = ExtraTreesRegressor(
                self.number_of_trees, min_samples_leaf=3, random_state=0, n_jobs=2
            )
            others = is_learned & (parts != part)
            trees.fit(rows[others], counts[others])
            guesses[parts == part] = trees.predict(rows[parts == part])
        chosen = []
        for position, (_, stored) in enumerate(self.failures):
            plans = list(stored.outcomes)
            values = guesses[owners == position]
            values[plans.index(Plan.CALL_A_PERSON)] = 0.0
            chosen.append(plans[int(np.argmax(values))])
        return chosen


# %% comparing


@dataclass(kw_only=True, frozen=True)
class ExamQuestion:
    """
    One failure of an exam.
    """

    seed: int
    """
    The seed of the workshop.
    """

    number: int
    """
    The number of the failure.
    """


@dataclass(kw_only=True)
class ExamPoints:
    """
    What the decisions of one solution count in the exams after equally many failures.
    """

    name: str
    """
    The solution.
    """

    after: int
    """
    After how many failures the exams were.
    """

    points: dict[ExamQuestion, float]
    """
    What the plan for each failure counted, averaged over repeated runs.
    """

    @property
    def mean(self) -> float:
        """
        Points per 100 failures.
        """
        return 100 * float(np.mean(list(self.points.values())))


@dataclass(kw_only=True)
class Comparison:
    """
    Two solutions on the same failures.
    """

    better: ExamPoints
    """
    The one expected to be better.
    """

    other: ExamPoints
    """
    The other one.
    """

    number_of_redraws: int = 10000
    """
    From how many redraws of the failures the range is read.
    """

    def differences(self, *, seeds: list[int]) -> np.ndarray:
        """
        :param seeds: The workshops that count.
        :return: By how much the better one is ahead at each failure.
        """
        return np.array(
            [
                self.better.points[question] - points
                for question, points in self.other.points.items()
                if question.seed in seeds
            ]
        )

    def describe(self, *, seeds: list[int]) -> str:
        """
        :param seeds: The workshops that count.
        :return: The lead per 100 failures with its 95 percent range. The failures are
            redrawn and the workshops are not, so it holds for these workshops only.
        """
        differences = self.differences(seeds=seeds)
        lots = np.random.default_rng(0).integers(
            len(differences), size=(self.number_of_redraws, len(differences))
        )
        low, high = np.percentile(differences[lots].mean(axis=1), [2.5, 97.5])
        return (
            f"{self.better.name} - {self.other.name} after {self.other.after}, "
            f"workshops {seeds}: {100 * differences.mean():.1f} "
            f"({100 * low:.1f} to {100 * high:.1f}), {len(differences)} failures"
        )


@dataclass(kw_only=True, frozen=True)
class SizeOfTest:
    """
    How small a lead a test over several workshops can show.
    """

    deviation_of_failures: float
    """
    The standard deviation of the lead at one failure, in points.
    """

    deviation_of_workshops: float
    """
    The standard deviation of the true lead between workshops, in points per 100
    failures.
    """

    failures_per_workshop: int = 100
    """
    How many failures the last exam of a workshop has.
    """

    sureness: float = 2.8
    """
    How many standard errors a lead has to have, so that a test at the level of 5
    percent finds it in 80 percent of all repetitions.
    """

    def find_smallest_lead(self, *, number_of_workshops: int) -> float:
        """
        :param number_of_workshops: How many workshops are counted.
        :return: The smallest lead the test can show, in points per 100 failures.
        """
        chance = (100 * self.deviation_of_failures) ** 2 / self.failures_per_workshop
        variance = (chance + self.deviation_of_workshops**2) / number_of_workshops
        return self.sureness * float(np.sqrt(variance))


@dataclass(kw_only=True)
class CheckForRoom:
    """
    Reads worlds and logs and compares everything that took the last exam.
    """

    failures: list[tuple[int, StoredFailure]]
    """
    All failures, each with the seed of its workshop.
    """

    logs: Path
    """
    The folder of the logs.
    """

    def find_ceiling(
        self, *, after: int, chosen: list[Plan], seeds: list[int]
    ) -> ExamPoints:
        """
        :param after: After how many failures the exam is.
        :param chosen: The plans of the best possible.
        :param seeds: The workshops that count.
        :return: What the best possible counts in it.
        """
        first = max(0, (after - 1) // 100) * 100
        return ExamPoints(
            name="best possible",
            after=after,
            points={
                ExamQuestion(seed=seed, number=stored.failure.number): stored.outcomes[
                    plan
                ].value
                for (seed, stored), plan in zip(self.failures, chosen)
                if stored.is_exam
                and seed in seeds
                and first <= stored.failure.number < first + 100
            },
        )

    def store_best_possible(
        self, *, chosen: list[Plan], seeds: list[int], repeat: int
    ) -> None:
        """
        Write the last exam of the best possible as the logs of runs.

        :param chosen: The plans of the best possible.
        :param seeds: The workshops that get a log.
        :param repeat: The number of the repeat in the names of the logs.
        """
        for wanted in seeds:
            log = RunLog(
                path=self.logs / f"{SolutionName.BEST_POSSIBLE}_{wanted}_{repeat}.jsonl"
            )
            log.write_start()
            for (seed, stored), plan in zip(self.failures, chosen):
                if seed != wanted or not stored.is_exam or stored.failure.number < 200:
                    continue
                log.write(
                    entry=Entry.EXAM,
                    number=stored.failure.number,
                    after=300,
                    plan=plan.name,
                    because="promises most to a learner that knows the true facts and "
                    "the results of all plans on all other failures",
                    outcome=stored.outcomes[plan].name,
                    memory_after=300,
                )

    def read_logs(self) -> list[ExamPoints]:
        """
        :return: The points of every solution in every exam.
        """
        found: dict[tuple[str, int], dict[ExamQuestion, list[float]]] = {}
        for path in sorted(self.logs.glob("*.jsonl")):
            name, seed, _ = path.stem.rsplit("_", 2)
            for line in path.read_text().splitlines():
                entry = json.loads(line)
                if entry["entry"] != Entry.EXAM:
                    continue
                question = ExamQuestion(seed=int(seed), number=entry["number"])
                found.setdefault((name, entry["after"]), {}).setdefault(
                    question, []
                ).append(Outcome[entry["outcome"]].value)
        return [
            ExamPoints(
                name=name,
                after=after,
                points={
                    question: float(np.mean(counts))
                    for question, counts in questions.items()
                },
            )
            for (name, after), questions in sorted(found.items())
        ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worlds", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--practice-seeds", type=int, nargs="*", default=[])
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--store-best-possible", action="store_true")
    parser.add_argument("--repeat", type=int, default=1)
    arguments = parser.parse_args()
    check = CheckForRoom(
        failures=[
            (seed, stored)
            for seed in arguments.seeds + arguments.practice_seeds
            for stored in StoredWorkshop(seed=seed, folder=arguments.worlds).load()
        ],
        logs=arguments.logs,
    )
    if arguments.store_best_possible:
        check.store_best_possible(
            chosen=InformedLearner(failures=check.failures).choose(),
            seeds=arguments.seeds,
            repeat=arguments.repeat,
        )
        raise SystemExit
    for share in (0.25, 0.5, 0.75):
        fewer = InformedLearner(failures=check.failures, share_learned=share).choose()
        points = check.find_ceiling(after=300, chosen=fewer, seeds=arguments.seeds)
        print(f"best possible from {share:.0%} of the failures: {points.mean:.1f}")
    chosen = InformedLearner(failures=check.failures).choose()
    results = check.read_logs()
    ceilings = {
        after: check.find_ceiling(after=after, chosen=chosen, seeds=arguments.seeds)
        for after in (10, 30, 100, 200, 300)
    }
    groups = [[seed] for seed in arguments.seeds] + [arguments.seeds]
    for ceiling in ceilings.values():
        print(f"best possible after {ceiling.after}: {ceiling.mean:.1f}")
    for result in results:
        print(f"{result.name} after {result.after}: {result.mean:.1f}")
        for seeds in groups:
            if any(question.seed in seeds for question in result.points):
                print(
                    "  ",
                    Comparison(better=ceilings[result.after], other=result).describe(
                        seeds=seeds
                    ),
                )
    last = {result.name: result for result in results if result.after == 300}
    for better, other in (
        (SolutionName.NOTES, SolutionName.WITHOUT_MEMORY),
        (SolutionName.FACTS_GIVEN, SolutionName.NOTES),
    ):
        if {better, other} <= last.keys():
            comparison = Comparison(better=last[better], other=last[other])
            print(comparison.describe(seeds=arguments.seeds))
            deviation = float(comparison.differences(seeds=arguments.seeds).std())
            print(f"   deviation at one failure: {deviation:.2f}")
            for between in (0.0, 5.0, 10.0):
                size = SizeOfTest(
                    deviation_of_failures=deviation, deviation_of_workshops=between
                )
                leads = ", ".join(
                    f"{number}: {size.find_smallest_lead(number_of_workshops=number):.1f}"
                    for number in (4, 6, 8, 12, 16)
                )
                print(f"   smallest lead by workshops, {between:.0f} apart: {leads}")
