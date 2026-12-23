"""
Sets of recoverable failures: drawing them, simulating many of them at once, saving them.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

from case_tree import CaseTree
from cases import CaseDrawer, Source, Task

# %% how many cases of what


@dataclass(kw_only=True, frozen=True)
class Composition:
    """
    How many recoverable failures of each kind a set has, for each task.
    """

    per_told_source: int
    """
    Cases with one source the robot knows of, for each such source.
    """

    per_pair: int
    """
    Cases with two sources at once, for each pair of sources the robot knows of.
    """

    per_untold_source: int
    """
    Cases with one source nobody told the robot of, for each such source.
    """

    def groups(self, *, task: Task) -> list[tuple[tuple[Source, ...], int]]:
        """
        :param task: The task.
        :return: What is wrong, and how many such cases are wanted.
        """
        told = Source.told(task=task)
        return (
            [((source,), self.per_told_source) for source in told]
            + [(pair, self.per_pair) for pair in combinations(told, 2)]
            + [
                ((source,), self.per_untold_source)
                for source in Source.untold(task=task)
            ]
        )


@dataclass(kw_only=True, frozen=True)
class GroupRequest:
    """
    A wish for recoverable failures with the same sources.
    """

    drawer: CaseDrawer
    """
    Draws the cases.
    """

    sources: tuple[Source, ...]
    """
    What is wrong in them.
    """

    count: int
    """
    How many are wanted.
    """

    most_draws: int = 400
    """
    After how many draws to give up.
    """

    def fulfil(self) -> GroupResult:
        """
        :return: The first recoverable failures among the draws, and what the others were.
        """
        result = GroupResult(sources=self.sources, trees=[], solved=0, damaged=0)
        for attempt in range(self.most_draws):
            if len(result.trees) == self.count:
                break
            tree = CaseTree(
                case=self.drawer.draw(sources=self.sources, attempt=attempt)
            )
            report = tree.look_up(sequence=tree.first)
            if tree.is_recoverable_failure:
                result.trees.append(CaseTree(case=tree.case, reports=tree.reports))
            result.solved += report.solved
            result.damaged += report.damaged
        return result


@dataclass(kw_only=True)
class GroupResult:
    """
    The recoverable failures found for one :class:`GroupRequest`.
    """

    sources: tuple[Source, ...]
    """
    What is wrong in them.
    """

    trees: list[CaseTree]
    """
    The recoverable failures.
    """

    solved: int
    """
    How many draws the first try solved anyway.
    """

    damaged: int
    """
    How many draws ended with damage in the first try.
    """


# %% a set


@dataclass(kw_only=True)
class CaseSet:
    """
    Recoverable failures of one task.
    """

    trees: list[CaseTree]
    """
    The cases.
    """

    left_out: dict[str, dict[str, int]]
    """
    By the sources, how many draws were solved at once or damaged at once.
    """

    @classmethod
    def draw(
        cls,
        *,
        task: Task,
        seed: int,
        prefix: str,
        composition: Composition,
        processes: int,
    ) -> CaseSet:
        """
        :param task: The task.
        :param seed: The seed of the draw.
        :param prefix: The start of the case names.
        :param composition: What to draw.
        :param processes: How many processes to use.
        :return: The set.
        """
        drawer = CaseDrawer(task=task, seed=seed, prefix=prefix)
        requests = [
            GroupRequest(drawer=drawer, sources=sources, count=count)
            for sources, count in composition.groups(task=task)
            if count
        ]
        with Pool(processes) as pool:
            results = pool.map(GroupRequest.fulfil, requests, chunksize=1)
        return cls(
            trees=[tree for result in results for tree in result.trees],
            left_out={
                "+".join(result.sources): {
                    "recoverable": len(result.trees),
                    "solved_at_once": result.solved,
                    "damaged_at_once": result.damaged,
                }
                for result in results
            },
        )

    def simulate(
        self, *, sequences: dict[str, Iterable[tuple[str, ...]]], processes: int
    ) -> None:
        """
        Makes sure that sequences are simulated.

        :param sequences: The sequences wanted, by the name of the case.
        :param processes: How many processes to use.
        """
        work = []
        for tree in self.trees:
            missing = [
                sequence
                for sequence in sequences.get(tree.case.identifier, ())
                if sequence not in tree.reports
            ]
            if missing:
                work.append((tree, sorted(missing)))
        with Pool(processes) as pool:
            for identifier, reports in pool.imap_unordered(simulate_sequences, work):
                self.find(identifier=identifier).reports |= reports

    def find(self, *, identifier: str) -> CaseTree:
        """
        :param identifier: The name of a case.
        :return: That case.
        """
        return next(tree for tree in self.trees if tree.case.identifier == identifier)

    def save(self, *, path: Path) -> None:
        """
        :param path: The compressed file to write.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        content = {
            "left_out": self.left_out,
            "cases": [tree.to_json() for tree in self.trees],
        }
        with gzip.GzipFile(path, "w", mtime=0) as file:
            file.write(json.dumps(content).encode())

    @classmethod
    def load(cls, *, path: Path) -> CaseSet:
        """
        :param path: A file :meth:`save` wrote.
        :return: The set.
        """
        with gzip.open(path) as file:
            content = json.load(file)
        return cls(
            trees=[CaseTree.from_json(data=item) for item in content["cases"]],
            left_out=content["left_out"],
        )


def simulate_sequences(
    work: tuple[CaseTree, list[tuple[str, ...]]],
) -> tuple[str, dict[tuple[str, ...], object]]:
    """
    :param work: A case and the sequences to simulate on it.
    :return: The name of the case and the reports of those sequences and all their starts.
    """
    tree, sequences = work
    fresh = CaseTree(case=tree.case)
    for sequence in sequences:
        fresh.look_up(sequence=sequence)
    return tree.case.identifier, fresh.reports
