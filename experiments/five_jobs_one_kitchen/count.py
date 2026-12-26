"""
Counts what the records of the chains say. Needs no simulator.

python count.py <folder with the records> [<factor on every threshold>]
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass, field, fields
from pathlib import Path

from scipy.stats import beta

from signs import Finding, Loads, Rules, Snapshot

# %% counting


def limits(*, events: int, runs: int, sureness: float = 0.95) -> tuple[float, float]:
    """
    :param events: How often something happened.
    :param runs: In how many runs.
    :param sureness: How sure the range shall be.
    :return: The range the true share lies in, if the runs did not depend on one another
        (Clopper and Pearson).
    """
    tail = (1 - sureness) / 2
    low = beta.ppf(tail, events, runs - events + 1) if events else 0.0
    high = beta.ppf(1 - tail, events + 1, runs - events) if events < runs else 1.0
    return float(low), float(high)


@dataclass(kw_only=True)
class Tally:
    """
    What is counted over all chains.
    """

    rules: Rules = field(default_factory=Rules)
    """
    From where on something counts.
    """

    counts: Counter = field(default_factory=Counter)
    """
    How often each thing happened.
    """

    done: dict[str, Counter] = field(
        default_factory=lambda: {"alone": Counter(), "chain": Counter()}
    )
    """
    By way and job, how often it was done.
    """

    examples: list[str] = field(default_factory=list)
    """
    Every damage, every unwanted change and every hurt job in one line.
    """

    def _judge_(
        self, *, run: dict, before: Snapshot, standing: set[str], restless: set[str]
    ) -> list[Finding]:
        """
        :param run: One job done once.
        :param before: The kitchen before it.
        :param standing: The things that are meant to stand upright.
        :param restless: The things that moved in the idle kitchen too. What is found on
            them is counted apart, since the job may have nothing to do with it.
        :return: What the rules say about it.
        """
        after = Snapshot.from_json(run["after"])
        asked_for = {step["thing"] for step in run["steps"]}
        loads = {name: Loads(**load) for name, load in run["loads"].items()}
        damage = self.rules.damage(
            before=before,
            after=after,
            loads=loads,
            standing=standing,
            asked_for=asked_for,
        )
        changes = self.rules.unwanted_changes(
            before=before, after=after, asked_for=asked_for
        )
        for kind, found in (("damage", damage), ("unwanted change", changes)):
            if any(finding.thing not in restless for finding in found):
                self.counts[kind, run["way"]] += 1
            elif found:
                self.counts["only things that moved by themselves", run["way"]] += 1
        return damage + changes

    def add(self, record: dict) -> None:
        """
        :param record: What one chain wrote down.
        """
        seed, standing = record["start"]["seed"], set(record["start"]["standing"])
        restless = {alarm["thing"] for alarm in record["idle_false_alarms"]}
        fresh = Snapshot.from_json(record["fresh"])
        self.counts["chains"] += 1
        self.counts["false alarm"] += bool(record["idle_false_alarms"])
        for way in ("alone", "chain"):
            before = fresh
            for run in record[way]:
                run["way"] = way
                self.counts["runs", way] += 1
                self.done[way][run["job"]] += run["accepted"][run["job"]]
                found = self._judge_(
                    run=run, before=before, standing=standing, restless=restless
                )
                for finding in found:
                    self.examples.append(
                        f"{seed} {way} {run['job']}: {finding.thing} {finding.sign} "
                        f"({finding.amount:.2f}{', asked for' * finding.asked_for})"
                    )
                if way == "chain":
                    before = Snapshot.from_json(run["after"])
        self._add_drift_(record)
        self._add_later_jobs_(record)

    def _add_drift_(self, record: dict) -> None:
        """
        Compares the end of the chain with its start. What moves a little in every job
        stays below the thresholds when only one job is looked at.

        :param record: What one chain wrote down.
        """
        chain = record["chain"]
        asked_for = {step["thing"] for run in chain for step in run["steps"]}
        states = [Snapshot.from_json(record["fresh"])]
        states += [Snapshot.from_json(run["after"]) for run in chain]
        seen = {
            finding.thing
            for before, after in zip(states, states[1:])
            for finding in self.rules.unwanted_changes(
                before=before, after=after, asked_for=asked_for
            )
        }
        drifted = [
            finding
            for finding in self.rules.unwanted_changes(
                before=states[0], after=states[-1], asked_for=asked_for
            )
            if finding.thing not in seen
        ]
        self.counts["changed since the start, seen in no single job"] += bool(drifted)
        self.examples += [
            f"{record['start']['seed']} since the start: {finding.thing} "
            f"{finding.sign} ({finding.amount:.2f})"
            for finding in drifted
        ]

    def _add_later_jobs_(self, record: dict) -> None:
        """
        :param record: What one chain wrote down.
        """
        seed, chain = record["start"]["seed"], record["chain"]
        self.counts["whole chain done"] += all(chain[-1]["accepted"].values())
        for index, run in enumerate(chain):
            if not run["accepted"][run["job"]]:
                continue
            undone = [
                r["job"] for r in chain[index + 1 :] if not r["accepted"][run["job"]]
            ]
            if undone:
                self.counts["undone later"] += 1
                self.examples.append(f"{seed} {run['job']} undone by {undone[0]}")
        for case in record["looked_into"]:
            self.counts["failed only in the chain"] += 1
            few, many = case["lots"] * 0.2, case["lots"] * 0.8
            if case["done_in_chain"] <= few and case["done_alone"] >= many:
                self.counts["hurt by the chain"] += 1
                put_back = case["done_with_harmed_put_back"]
                if put_back is not None and put_back >= many:
                    self.counts["hurt by damage or an unwanted change"] += 1
            self.examples.append(f"{seed} looked into {case}")

    def print_table(self) -> None:
        """
        Prints the counts with their ranges.
        """
        counts = self.counts
        for job in sorted(self.done["alone"] | self.done["chain"]):
            print(f"{job:20}", end=" ")
            for way in ("alone", "chain"):
                print(f"{way} {self.done[way][job]} of {counts['chains']}", end="   ")
            print()
        rows = [
            (f"done {way}", self.done[way].total(), counts["runs", way])
            for way in self.done
        ]
        rows += [
            (f"{kind} {way}", counts[kind, way], counts["runs", way])
            for kind in (
                "damage",
                "unwanted change",
                "only things that moved by themselves",
            )
            for way in self.done
        ]
        jobs, chains = counts["runs", "chain"], counts["chains"]
        rows += [
            (name, counts[name], jobs)
            for name in (
                "undone later",
                "failed only in the chain",
                "hurt by the chain",
                "hurt by damage or an unwanted change",
            )
        ]
        rows += [
            (name, counts[name], chains)
            for name in (
                "whole chain done",
                "false alarm",
                "changed since the start, seen in no single job",
            )
        ]
        for name, events, runs in rows:
            low, high = limits(events=events, runs=runs)
            print(f"{name:47} {events:4} of {runs:4}   {low:.1%} to {high:.1%}")


def scaled_rules(factor: float) -> Rules:
    """
    :param factor: By how much to multiply every threshold.
    :return: The rules with other thresholds.
    """
    rules = Rules()
    return Rules(**{f.name: vars(rules)[f.name] * factor for f in fields(Rules)})


if __name__ == "__main__":
    tally = Tally(rules=scaled_rules(float(sys.argv[2]) if len(sys.argv) > 2 else 1.0))
    for file in sorted(Path(sys.argv[1]).glob("*.json")):
        tally.add(json.loads(file.read_text()))
    tally.print_table()
    print(*tally.examples, sep="\n")
