"""python tick_time.py TASK SEED : runs one task and prints how long one control step of the executor took (run it alone on the machine)."""
import json, statistics, sys, time
from cramph import executor
TICKS = []; original = executor.StatechartExecutor.tick
def tick(self):
    t = time.perf_counter(); original(self); TICKS.append(time.perf_counter() - t)
executor.StatechartExecutor.tick = tick
import atexit
def report():
    s = sorted(TICKS); print("TICK", json.dumps(dict(steps=len(s), mean_ms=round(1e3 * sum(s) / max(len(s), 1), 2), median_ms=round(1e3 * statistics.median(s), 2) if s else None, p95_ms=round(1e3 * s[int(.95 * len(s))], 2) if s else None)), flush=True)
atexit.register(report)
sys.argv = ["other_job.py", "/dev/null", *sys.argv[1:]]
import runpy; runpy.run_path("/opt/cram/bin/other_job.py", run_name="__main__")
