"""
Performs one run again with a camera beside the bins, and then its probes, and saves a
picture at the end of every step, at every second of the probes, and after one recovery.

Usage: python make_pictures.py {development|pilot|feasibility} identifier
output_directory recovery
"""

from __future__ import annotations

import gc
import json
import sys
from pathlib import Path

from PIL import Image

from evidence import Evidence
from probes import Prober
from recovery import Recovery
from robot import Run
from run_study import settings_of

# %% pictures


def save_pictures(*, run: Run, directory: Path, first_frame: int) -> None:
    """
    Saves the last picture of every step the robot has on record.

    :param run: A run that keeps pictures.
    :param directory: Where to save.
    :param first_frame: How many pictures were taken before the first record.
    """
    steps_taken = 0
    for index, record in enumerate(run.robot.records):
        steps_taken += len(record.readings)
        frame = min(first_frame + steps_taken // 4, len(run.world.frames)) - 1
        if record.readings:
            Image.fromarray(run.world.frames[frame]).save(
                directory / f"run_{index:02d}_{record.step}.png"
            )


if __name__ == "__main__":
    # Collecting the renderers of discarded scenes garbles the pictures of the live one.
    gc.disable()
    phase, identifier, output = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    output.mkdir(parents=True, exist_ok=True)
    [setting] = [
        candidate
        for candidate in settings_of(phase=phase)
        if candidate.identifier == identifier
    ]
    run = Run(setting=setting, keeps_pictures=True)
    run.world.model.cam("agentview").pos[:] = [1.0, 0.0, 1.75]
    run.world.model.cam("agentview").fovy[:] = 40
    succeeded = run.perform()
    evidence = Evidence.from_robot(robot=run.robot).to_dictionary()
    print(json.dumps({"succeeded": succeeded, "evidence": evidence}))
    taken = sum(len(record.readings) for record in run.robot.records) // 4
    save_pictures(
        run=run,
        directory=output,
        first_frame=len(run.world.frames) - taken,
    )
    run.robot.records = []
    before = len(run.world.frames)
    print(Prober(robot=run.robot).lift_a_little(grip_force=10.0))
    for index, frame in enumerate(run.world.frames[before::5]):
        Image.fromarray(frame).save(output / f"probe_{index:02d}.png")
    print("recovered:", Recovery(sys.argv[4]).perform(run=run))
    Image.fromarray(run.world.render()).save(output / "recovered.png")
