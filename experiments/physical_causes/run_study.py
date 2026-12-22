"""
Runs the drawn settings: the task once, then, where it failed, every probe and every
recovery from the same failed state.

Usage: python run_study.py {development|pilot|feasibility} output_directory
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict
from multiprocessing import Pool
from pathlib import Path

import robosuite

from evidence import Evidence, describe_trace
from faults import RunSetting, draw_settings
from probes import Prober
from recovery import Recovery, probe_then_recover
from robot import Run

# %% one run


def perform_setting(setting: RunSetting, output: Path, recoveries: bool) -> str:
    """
    Performs one setting and writes its trace and its results.

    :param setting: The seed and the faults.
    :param output: Where to write.
    :param recoveries: Whether to try the recoveries.
    :return: One line saying how it went.
    """
    robosuite.utils.log_utils.ROBOSUITE_DEFAULT_LOGGER.setLevel("ERROR")
    began = time.time()
    run = Run(setting=setting)
    succeeded = run.perform()
    wall_seconds = time.time() - began
    result = {
        "identifier": setting.identifier,
        "seed": setting.seed,
        "faults": [asdict(fault) for fault in setting.faults],
        "sources": setting.sources,
        "succeeded": succeeded,
        "simulated_seconds": run.world.elapsed_steps / run.world.control_frequency,
        "wall_seconds": round(wall_seconds, 1),
        "true_final_position": run.world.true_position(label="Can").round(3).tolist(),
        "evidence": Evidence.from_robot(robot=run.robot).to_dictionary(),
    }
    (output / "traces").mkdir(parents=True, exist_ok=True)
    (output / "traces" / f"{setting.identifier}.txt").write_text(
        describe_trace(robot=run.robot)
    )
    if not succeeded:
        failed = run.save()
        prober = Prober(robot=run.robot)
        run.return_to(checkpoint=failed, seed=setting.seed + 1)
        result["compare_cameras"] = asdict(prober.compare_cameras())
        for force in (10.0, 40.0):
            run.return_to(checkpoint=failed, seed=setting.seed + 2)
            test = prober.lift_a_little(grip_force=force)
            result[f"lift_test_{force:.0f}"] = test and {
                **asdict(test),
                "closed_on_nothing": test.closed_on_nothing,
                "held": test.held,
            }
        if recoveries:
            result["recoveries"] = {}
            for index, recovery in enumerate(Recovery):
                run.return_to(checkpoint=failed, seed=setting.seed + 10 + index)
                before = run.world.elapsed_steps
                recovered = recovery.perform(run=run)
                result["recoveries"][recovery] = {
                    "succeeded": recovered,
                    "simulated_seconds": (run.world.elapsed_steps - before)
                    / run.world.control_frequency,
                }
            run.return_to(checkpoint=failed, seed=setting.seed + 30)
            before = run.world.elapsed_steps
            result["probe_then_recover"] = probe_then_recover(
                run=run, evidence=result["evidence"]
            )
            result["probe_then_recover"]["simulated_seconds"] = (
                run.world.elapsed_steps - before
            ) / run.world.control_frequency
        result["largest_joint_error_at_home"] = max(run.world.errors_at_home)
    (output / f"{setting.identifier}.json").write_text(json.dumps(result, indent=1))
    return f"{setting.identifier} {[f.kind.value for f in setting.faults]} {succeeded}"


# %% all runs


def settings_of(*, phase: str) -> list[RunSetting]:
    """
    :param phase: Which part of the study.
    :return: Its settings.
    """
    return {
        "feasibility": lambda: draw_settings(
            seed=101, runs_per_kind=0, runs_without_fault=10, pairs=False, prefix="f"
        ),
        "development": lambda: draw_settings(
            seed=202, runs_per_kind=6, runs_without_fault=6, pairs=False, prefix="d"
        ),
        "pilot": lambda: draw_settings(
            seed=303, runs_per_kind=5, runs_without_fault=8, pairs=True, prefix="p"
        ),
    }[phase]()


if __name__ == "__main__":
    phase, directory = sys.argv[1], Path(sys.argv[2])
    directory.mkdir(parents=True, exist_ok=True)
    waiting = [
        setting
        for setting in settings_of(phase=phase)
        if not (directory / f"{setting.identifier}.json").exists()
    ]
    with Pool(4, maxtasksperchild=4) as pool:
        jobs = [
            pool.apply_async(perform_setting, (setting, directory, phase == "pilot"))
            for setting in waiting
        ]
        for job in jobs:
            print(job.get(), flush=True)
