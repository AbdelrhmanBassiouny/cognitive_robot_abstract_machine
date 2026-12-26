"""
Run jobs over seeds, each run in a process of its own, and keep for each run its log, its
kitchen, its record and how it ended::

    python run_series.py RESULTS --jobs OpenOven CloseOven --seeds 0 1 --at-once 2
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path

# %% one run


@dataclass(kw_only=True)
class RunEnding:
    """
    How one run ended.
    """

    job: str
    """
    The name of the job.
    """

    seed: int
    """
    The seed of its kitchen.
    """

    exit_status: int
    """
    0 done, 2 not done, 1 an exception; negative if a signal ended the process.
    """

    seconds: float
    """
    The real time the run took.
    """

    peak_memory_in_gigabytes: float
    """
    The most memory the process held at once.
    """


@dataclass(kw_only=True)
class RunSeries:
    """
    Runs of jobs whose files go into one directory.
    """

    results: Path
    """
    The directory; each run gets a directory of its own in it.
    """

    time_limit: float = 3600.0
    """
    How long a run may take before it is stopped, in seconds.
    """

    def run(self, *, job: str, seed: int) -> RunEnding:
        """
        :param job: The name of a job.
        :param seed: The seed of its kitchen.
        :return: How the run ended, also written to ``ending.json``.
        """
        directory = (self.results / f"{job}_{seed}").resolve()
        directory.mkdir(parents=True)
        command = [
            sys.executable,
            str(Path(__file__).with_name("run_saving_the_kitchen.py")),
            str(directory / "kitchen.json"),
            job,
            "--robot",
            "panda_omron",
            "--physics",
            "--seed",
            str(seed),
            "--database",
            f"sqlite:///{directory / 'run.sqlite'}",
        ]
        start = time.time()
        with (directory / "log.txt").open("w") as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            timer = threading.Timer(self.time_limit, process.kill)
            timer.start()
            _, wait_status, usage = os.wait4(process.pid, 0)
            timer.cancel()
        ending = RunEnding(
            job=job,
            seed=seed,
            exit_status=os.waitstatus_to_exitcode(wait_status),
            seconds=round(time.time() - start, 1),
            peak_memory_in_gigabytes=round(usage.ru_maxrss / 1e6, 2),
        )
        (directory / "ending.json").write_text(json.dumps(asdict(ending)))
        print(ending, flush=True)
        return ending


# %% the command line

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--jobs", nargs="+", required=True)
    parser.add_argument("--seeds", nargs="+", type=int, required=True)
    parser.add_argument("--at-once", type=int, default=1)
    arguments = parser.parse_args()
    series = RunSeries(results=arguments.results)
    with ThreadPoolExecutor(arguments.at_once) as pool:
        list(
            pool.map(
                lambda run: series.run(job=run[1], seed=run[0]),
                product(arguments.seeds, arguments.jobs),
            )
        )
