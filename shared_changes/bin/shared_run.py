"""One RoboCasa task in physics with the Panda, printing where a shared change acts. python shared_run.py OUTFILE TASK SEED"""
import json, sys, time, types, logging, traceback
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
logging.basicConfig(level=logging.INFO, force=True)
from coraplex.robot_plans import plan_transformations as pt
from experiments.robocasa_atomic_tasks import skills
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
from experiments.robocasa_atomic_tasks.grasps import KitchenGrasps
from experiments.robocasa_atomic_tasks.robots import RobotModel
out, name, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]); rec = dict(task=name, seed=seed, fits=[], closes=[], touch=[], holds=[])
keep = KitchenGrasps.keep_the_grasps_that_fit
def kept(grasps, opening):
    k = keep(grasps, opening); ids = [id(g) for g in k]
    rec["fits"].append([i for i, g in enumerate(grasps) if id(g) in ids]); return k
KitchenGrasps.keep_the_grasps_that_fit = staticmethod(kept)
apply = pt.CloseFingersToObjectWidth.apply
def closing(self, *, plan_node):
    g = plan_node.grasp_candidate; rec["closes"].append([round(g.width_along_closing_axis, 4), *g.world_T_grasp.to_np()[:3, 0].round(2).tolist()]); return apply(self, plan_node=plan_node)
pt.CloseFingersToObjectWidth.apply = closing
tick = skills.TouchCheckAfterLowering.on_tick
def check(self):
    rec["touch"].append(dict(now=bool(self.is_touching()), seen=bool(getattr(self, "has_touched_while_lowering", False)))); return tick(self)
skills.TouchCheckAfterLowering.on_tick = check
holds = RoboCasaEpisode.holds
def held(self, *a, **k): r = holds(self, *a, **k); rec["holds"].append(bool(r)); return r
RoboCasaEpisode.holds = held
start = time.time(); task = TaskModule.tasks_by_name[name](robot=RobotModel.PANDA_OMRON, seed=seed, physics=True)
try: rec["done"] = bool(task.run())
except Exception as x:
    traceback.print_exc(); rec["done"] = False; rec["failure"] = f"{type(x).__name__}: {str(x)[:300]}"
rec["seconds"] = round(time.time() - start); json.dump(rec, open(out, "w")); print("RESULT", json.dumps(rec))
