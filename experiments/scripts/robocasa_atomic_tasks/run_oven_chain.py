"""
Have the PandaOmron do RoboCasa's oven jobs one after another in one physically
simulated kitchen, and write a report of each job as JSON, also when a job raises.

Run with::

    python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py report.json --seed 3
    python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py report.json --jobs "rack in"
    python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py report.json --park-between-jobs
    python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py report.json --start-posture-between-jobs
    python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py report.json --arm-gives-way
"""

from __future__ import annotations

import argparse
import json
import logging
import signal
from pathlib import Path

from experiments.robocasa_atomic_tasks.command_line import TaskRunOption
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood.adapters.json_serializer import to_json

# %% the command line

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("report", type=Path)
parser.add_argument(
    "--jobs",
    nargs="+",
    type=OvenJob,
    choices=list(OvenJob),
    default=OvenJob.jobs_from_the_food_on(),
)
parser.add_argument("--park-between-jobs", action="store_true")
parser.add_argument("--start-posture-between-jobs", action="store_true")
parser.add_argument("--arm-gives-way", action="store_true")
parser.add_argument(TaskRunOption.SEED, type=int, default=0)
parser.add_argument(TaskRunOption.VIDEO, type=Path)
parser.add_argument(TaskRunOption.TIME_LIMIT, type=int, default=0)
arguments = parser.parse_args()

# %% running the jobs

logging.basicConfig(level=logging.INFO, force=True)
# the default action of the alarm signal ends the process once the time limit is up
signal.alarm(arguments.time_limit)
chain = OvenChain(
    chain=arguments.jobs,
    parks_the_arm_between_jobs=arguments.park_between_jobs,
    returns_to_the_start_posture_between_jobs=arguments.start_posture_between_jobs,
    arm_gives_way=arguments.arm_gives_way,
    seed=arguments.seed,
    robot=RobotModel.PANDA_OMRON,
    video=arguments.video,
)
try:
    chain.run()
finally:
    arguments.report.write_text(json.dumps(to_json(chain.create_report()), indent=2))
