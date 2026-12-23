"""Recomputes the pilot's numbers from its saved results, without its scoring code.

Usage: python recompute_pilot_numbers.py
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

# %% what is read


class Phase(StrEnum):
    """The result folders that are read."""

    PILOT = "pilot"
    FEASIBILITY = "feasibility"
    DEVELOPMENT = "development"
    STUCK_ARM = "pilot_with_stuck_arm"
    PARTLY_STUCK_ARM = "pilot_with_partly_stuck_arm"


PLAN_MISTAKES = (
    "close_missing",
    "lift_missing",
    "close_before_descend",
    "open_missing",
    "lower_before_transfer",
)


def load(*, phase: Phase) -> dict[str, dict]:
    """
    :param phase: A result folder.
    :return: Its runs by identifier.
    """
    folder = Path(__file__).parent.parent / "results" / phase
    runs = [json.loads(file.read_text()) for file in folder.glob("[pfd][0-9]*.json")]
    return {
        run["identifier"]: run for run in sorted(runs, key=lambda r: r["identifier"])
    }


# %% the rules, written again from their meaning


def threshold_rule(*, run: dict) -> list[str]:
    """
    :return: The sources the passive thresholds leave.
    """
    evidence = run["evidence"]
    if evidence["plan_differs"]:
        return ["plan"]
    if evidence["lag_above_object"] > 0.033:
        return ["control"]
    if evidence["commanded_closing_width"] > 0.045:
        return ["parameter"]
    if not evidence["seen_at_the_end"] or evidence["shift_before_descending"] > 0.02:
        return ["external"]
    opening = evidence["opening_after_closing"]
    if evidence["rise_with_lift"] > 0.1 and evidence["load_after_lift"] < 1.5:
        return ["perception"]
    if opening > 0.053:
        return ["capability"]
    if opening < 0.046:
        moved = evidence["shift_after_grasping"] > 0.02
        return ["perception", "parameter"] + (["external", "object"] if moved else [])
    if evidence["opening_after_transfer"] < 0.03:
        return ["object"]
    return []


def probing_rule(*, run: dict) -> tuple[list[str], int]:
    """
    :return: The sources left after the saved probes, and how many probes were used.
    """
    passive = threshold_rule(run=run)
    if len(passive) == 1:
        return passive, 0
    cameras = run["compare_cameras"]
    if not cameras["fixed_camera_sees_can"]:
        return ["external"], 1
    if (
        not cameras["wrist_camera_sees_can"]
        or cameras["nearest_label"] != "Can"
        or cameras["disagreement"] > 0.02
    ):
        return ["perception"], 1
    lift = run["lift_test_10"]
    if lift is None:
        return passive, 2
    moved = run["evidence"]["shift_after_grasping"] > 0.02
    if lift["opening_after_closing"] < 0.046:
        return ["parameter"] + (["external"] if moved else []), 2
    if not lift["held"]:
        return ["object"], 2
    return (["external"] if moved else []), 2


# %% recoveries


def suited_recovery(*, source: str | None) -> str | None:
    """
    :return: The recovery for a named source, None if the robot had better ask.
    """
    return {
        "perception": "look_closer",
        "object": "squeeze_harder",
        "control": "slower",
        "external": "retry",
        "parameter": "reset_parameters",
        "plan": "correct_plan",
    }.get(source)


def outcome(*, run: dict, recovery: str) -> dict:
    """
    :return: The saved outcome of one recovery of one run.
    """
    if recovery == "probe":
        return run["probe_then_recover"]
    return run["recoveries"][recovery]


# %% the report


@dataclass(kw_only=True)
class Report:
    """Prints every number the judge report rests on."""

    pilot: dict[str, dict] = field(default_factory=lambda: load(phase=Phase.PILOT))
    """The pilot's runs."""

    readings: dict[str, dict] = field(init=False)
    """What the language model answered, by run."""

    single: dict[str, dict] = field(init=False)
    """The failed runs with one fault."""

    solvable: dict[str, dict] = field(init=False)
    """Those of them that some recovery solved."""

    def __post_init__(self) -> None:
        folder = Path(__file__).parent.parent / "results" / Phase.PILOT
        self.readings = json.loads((folder / "language_model.json").read_text())
        self.single = {
            name: run
            for name, run in self.pilot.items()
            if not run["succeeded"] and len(run["faults"]) == 1
        }
        self.solvable = {
            name: run
            for name, run in self.single.items()
            if any(found["succeeded"] for found in run["recoveries"].values())
        }

    def print_attribution(self) -> None:
        """Prints how often each method names the source."""
        methods = {
            "threshold rule": lambda name, run: threshold_rule(run=run),
            "rule and probes": lambda name, run: probing_rule(run=run)[0],
            "as performed": lambda name, run: run["probe_then_recover"]["candidates"],
            "language model": lambda name, run: self.readings[name]["candidates"],
        }
        for label, method in methods.items():
            verdicts, first = Counter(), 0
            for name, run in self.single.items():
                answer, truth = method(name, run), run["sources"][0]
                first += bool(answer) and answer[0] == truth
                if len(answer) == 1:
                    verdicts["right" if answer[0] == truth else "wrong"] += 1
                    continue
                verdicts["honest" if truth in answer else "true source left out"] += 1
            print(f"{label}: {dict(verdicts)}, first named right {first}")
        probes = [probing_rule(run=run)[1] for run in self.single.values()]
        print(f"runs probed {sum(p > 0 for p in probes)}, lift test {probes.count(2)}")
        hidden = [
            run
            for run in self.single.values()
            if run["faults"][0]["kind"] not in ("wrong_plan", "wrong_closing_width")
        ]
        for label, rule in (
            ("threshold rule", lambda run: threshold_rule(run=run)),
            ("rule and probes", lambda run: probing_rule(run=run)[0]),
        ):
            right = sum(rule(run) == run["sources"] for run in hidden)
            print(f"without plan and closing width, {label}: {right} of {len(hidden)}")

    def print_recoveries(self) -> None:
        """Prints what each recovery solved, and in how much robot time."""
        count = len(self.solvable)
        print(f"solvable {count} of {len(self.single)}")
        names = list(next(iter(self.solvable.values()))["recoveries"]) + ["probe"]
        for name in names:
            found = [outcome(run=run, recovery=name) for run in self.solvable.values()]
            solved = sum(each["succeeded"] for each in found)
            seconds = sum(each["simulated_seconds"] for each in found) / count
            print(f"  {name:20s} {solved:2d}/{count}  {seconds:.1f} s")
        guesses = {
            "rule's first candidate": lambda name, run: threshold_rule(run=run),
            "language model's first": lambda name, run: self.readings[name][
                "candidates"
            ],
        }
        for label, guess in guesses.items():
            solved, seconds = 0, 0.0
            for name, run in self.solvable.items():
                answer = guess(name, run)
                recovery = suited_recovery(source=answer[0] if answer else None)
                if recovery is None:
                    continue
                solved += run["recoveries"][recovery]["succeeded"]
                seconds += run["recoveries"][recovery]["simulated_seconds"]
            print(f"  acting on {label}: {solved}/{count}  {seconds / count:.1f} s")

    def print_earlier_pilots(self) -> None:
        """Prints the same counts for the two pilot runs with the arm that got stuck."""
        for phase in (Phase.STUCK_ARM, Phase.PARTLY_STUCK_ARM):
            runs = load(phase=phase)
            solvable = [
                run
                for run in runs.values()
                if not run["succeeded"]
                and len(run["faults"]) == 1
                and any(found["succeeded"] for found in run["recoveries"].values())
            ]
            solved = {
                name: sum(
                    outcome(run=run, recovery=name)["succeeded"] for run in solvable
                )
                for name in ("probe", "careful", "everything", "retry_three_times")
            }
            right = sum(
                probing_rule(run=runs[name])[0] == runs[name]["sources"]
                for name in self.single
            )
            print(
                f"{phase}: of {len(solvable)} solvable {solved}; source right {right}"
            )

    def print_successes(self) -> None:
        """Prints where the can ended in every successful first attempt; a centre at
        0.845 is that of a can lying on its side, 0.86 that of a standing one."""
        for phase in (Phase.PILOT, Phase.FEASIBILITY, Phase.DEVELOPMENT):
            for name, run in load(phase=phase).items():
                if not run["succeeded"]:
                    continue
                faults = [fault["kind"] for fault in run["faults"]]
                if "wrong_plan" in faults:
                    faults = [PLAN_MISTAKES[run["faults"][0]["variant"] % 5]]
                height = run["true_final_position"][2]
                print(f"{phase} {name} {faults or ['no fault']} height {height}")


if __name__ == "__main__":
    report = Report()
    report.print_attribution()
    report.print_recoveries()
    report.print_earlier_pilots()
    report.print_successes()
