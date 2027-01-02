"""python other_job.py OUTFILE TASK SEED : one RoboCasa task in physics with the Panda. Also writes how near the arm came to the robot's own body at the end."""
import json, logging, sys, time, traceback, types
import five_seven  # measuring only
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
logging.basicConfig(level=logging.INFO, force=True)
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.robots import RobotModel
out, name, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]); rec = dict(task=name, seed=seed, done=False); start = time.time()
try: rec["done"] = bool(TaskModule.tasks_by_name[name](robot=RobotModel.PANDA_OMRON, seed=seed, physics=True).run())
except Exception as x: traceback.print_exc(); rec["failure"] = f"{type(x).__name__}: {str(x)[:400]}"
rec["seconds"] = round(time.time() - start); json.dump(rec, open(out, "w")); print("RESULT", json.dumps(rec))
