"""Re-runs the pilot's solvable and successful runs, adding recoveries it did not try.

Usage: python rerun_recoveries.py {new_recoveries|probing} output_file
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from multiprocessing import Pool
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import robosuite
from evidence import Evidence
from faults import RunSetting
from recovery import Recovery, probe_then_recover
from robot import Run, reference_plan
from run_study import settings_of

# %% what can be re-run


class Comparison(StrEnum):
    """Which recoveries to try after the first attempt."""

    NEW_RECOVERIES = "new_recoveries"
    """Everything at normal speed, the same followed by everything, and everything."""

    PROBING = "probing"
    """The pilot's probe then recover."""


def saved_result(*, identifier: str) -> dict:
    """
    :return: What the pilot saved for one run.
    """
    folder = Path(__file__).resolve().parent.parent / "results" / "pilot"
    return json.loads((folder / f"{identifier}.json").read_text())


def is_rerun(*, identifier: str) -> bool:
    """
    :return: Whether a run succeeded with at most one fault, or some recovery solved it.
    """
    saved = saved_result(identifier=identifier)
    if len(saved["faults"]) > 1:
        return False
    if saved["succeeded"]:
        return True
    return any(found["succeeded"] for found in saved["recoveries"].values())


# %% one run


@dataclass(kw_only=True)
class Rerun:
    """One run of the pilot performed again, with recoveries from its failed state."""

    setting: RunSetting
    """The seed and the faults."""

    def perform(self, *, comparison: Comparison) -> dict:
        """
        :return: How the first attempt and the recoveries of ``comparison`` went.
        """
        robosuite.utils.log_utils.ROBOSUITE_DEFAULT_LOGGER.setLevel("ERROR")
        saved = saved_result(identifier=self.setting.identifier)
        run = Run(setting=self.setting)
        succeeded = run.perform()
        evidence = Evidence.from_robot(robot=run.robot).to_dictionary()
        result = {
            "identifier": self.setting.identifier,
            "faults": [fault.kind for fault in self.setting.faults],
            "succeeded": succeeded,
            "succeeded_in_pilot": saved["succeeded"],
            "same_evidence_as_pilot": evidence == saved["evidence"],
            **self.describe_can(run=run),
        }
        if succeeded:
            return result
        if comparison is Comparison.PROBING:
            return result | {
                "probe_then_recover": self.probe(run=run, evidence=evidence)
            }
        return result | self.try_new_recoveries(run=run)

    def probe(self, *, run: Run, evidence: dict[str, float]) -> dict:
        """
        :return: The pilot's probe then recover, from the failed state.
        """
        run.return_to(checkpoint=run.save(), seed=self.setting.seed + 30)
        before = run.world.elapsed_steps
        found = probe_then_recover(run=run, evidence=evidence)
        return {
            "succeeded": found["succeeded"],
            "candidates": found["candidates"],
            **self.describe_end(run=run, before=before),
        }

    def try_new_recoveries(self, *, run: Run) -> dict:
        """
        :return: Each recovery's outcome, all from the same failed state.
        """
        failed = run.save()
        everything_seed = (
            self.setting.seed + 10 + list(Recovery).index(Recovery.EVERYTHING)
        )
        recoveries: dict[str, tuple[int, Callable[[Run], bool]]] = {
            "normal_speed": (self.setting.seed + 50, self.try_at_normal_speed),
            "normal_speed_other_noise": (
                self.setting.seed + 51,
                self.try_at_normal_speed,
            ),
            "normal_speed_then_everything": (
                self.setting.seed + 50,
                lambda again: (
                    self.try_at_normal_speed(again)
                    or Recovery.EVERYTHING.perform(run=again)
                ),
            ),
            "everything": (
                everything_seed,
                lambda again: Recovery.EVERYTHING.perform(run=again),
            ),
        }
        outcomes = {}
        for name, (seed, recover) in recoveries.items():
            run.return_to(checkpoint=failed, seed=seed)
            before = run.world.elapsed_steps
            succeeded = recover(run)
            outcomes[name] = {
                "succeeded": succeeded,
                **self.describe_end(run=run, before=before),
            }
        return outcomes

    def try_at_normal_speed(self, run: Run) -> bool:
        """Does everything the pilot's everything does except moving slowly.

        :return: Whether the raw state says it succeeded.
        """
        noise = run.world.generator.normal(0, 0.0015, size=2)
        run.robot.adapt(
            uses_wrist_camera=True,
            grip_force=40.0,
            closing_width=0.0,
            tool_offset_error=(float(noise[0]), float(noise[1]), 0.0),
            plan=tuple(reference_plan()),
        )
        run.robot.return_home()
        run.robot.perform_plan()
        return run.wait_and_judge()

    def describe_end(self, *, run: Run, before: int) -> dict:
        """
        :return: The robot time since ``before`` and how the can stands.
        """
        steps = run.world.elapsed_steps - before
        return {
            "simulated_seconds": steps / run.world.control_frequency,
            **self.describe_can(run=run),
        }

    def describe_can(self, *, run: Run) -> dict:
        """
        :return: The can's true height and uprightness, 1 standing and 0 lying.
        """
        axis = run.world.true_long_axis(label="Can")
        return {
            "can_height": round(float(run.world.true_position(label="Can")[2]), 3),
            "can_uprightness": round(float(abs(axis[2])), 2),
        }


def perform_rerun(setting: RunSetting, comparison: Comparison) -> dict:
    """
    :return: One run's result, for a worker process.
    """
    return Rerun(setting=setting).perform(comparison=comparison)


# %% all runs


def print_summary(*, results: list[dict]) -> None:
    """Prints how many failed runs each recovery solved, in how much robot time."""
    changed = [r for r in results if r["succeeded"] != r["succeeded_in_pilot"]]
    same = sum(r["same_evidence_as_pilot"] for r in results)
    print(f"{len(results)} runs, outcome differs from the pilot in {len(changed)},")
    print(f"identical evidence in {same}")
    failed = [r for r in results if not r["succeeded"]]
    names = [name for name, value in failed[0].items() if isinstance(value, dict)]
    for name in names:
        solved = [r[name] for r in failed if r[name]["succeeded"]]
        upright = sum(found["can_uprightness"] > 0.9 for found in solved)
        seconds = sum(r[name]["simulated_seconds"] for r in failed) / len(failed)
        unsolved = [r["identifier"] for r in failed if not r[name]["succeeded"]]
        print(
            f"{name}: {len(solved)}/{len(failed)} ({upright} upright),"
            f" {seconds:.1f} s, not solved {unsolved}"
        )


if __name__ == "__main__":
    comparison, output = Comparison(sys.argv[1]), Path(sys.argv[2])
    waiting = [
        (setting, comparison)
        for setting in settings_of(phase="pilot")
        if is_rerun(identifier=setting.identifier)
    ]
    with Pool(4, maxtasksperchild=2) as pool:
        results = pool.starmap(perform_rerun, waiting, chunksize=1)
    output.write_text(json.dumps(results, indent=1))
    print_summary(results=results)
