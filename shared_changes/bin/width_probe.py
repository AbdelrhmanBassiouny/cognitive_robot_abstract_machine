"""Compare the old and new width of every grasp a RoboCasa task measures, without moving the robot.

python width_probe.py OUTFILE ROBOT SEED TASK...   appends one JSON line per grasp list a task filters by width.
Each task's own solve() runs with every motion replaced by nothing, so the grasps are those of the start of the episode.
"""
import json, sys, types, traceback, contextlib
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
import numpy as np
from experiments.robocasa_atomic_tasks.catalogue import TaskModule
from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode as E
from experiments.robocasa_atomic_tasks.grasps import KitchenGrasps
from experiments.robocasa_atomic_tasks.robots import RobotModel
out, robot, seed, names = sys.argv[1], RobotModel(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
NAME = None
def old_width(g):
    b = g.graspable.root.collision.bounding_box_collection_in_frame(reference_frame=g.graspable.root).bounding_box()
    e = np.array([i.upper - i.lower for i in (b.x_interval, b.y_interval, b.z_interval)])
    return float(np.abs(g.grasp_pose.to_np()[:3, 1]) @ e)
def write(**k): open(out, "a").write(json.dumps(dict(task=NAME, robot=robot.value, seed=seed, **k)) + "\n")
def keep(grasps, opening):
    w = [None if not g.graspable.root.has_collision() else (round(old_width(g), 5), round(g.width_along_closing_axis, 5)) for g in grasps]
    if grasps: write(part=str(grasps[0].graspable.root.name.name), opening=round(float(opening), 5), widths=w)
    return [g for g, x in zip(grasps, w) if x is None or x[1] <= opening]
KitchenGrasps.keep_the_grasps_that_fit = staticmethod(keep)
done = types.SimpleNamespace(succeeded=True, failure=None, raise_if_failed=lambda: None)
def reaching(self, plan, retries=2): plan(False); return done
E.perform_reaching = reaching
for n in ("perform", "run", "run_steps_in_turn"): setattr(E, n, lambda self, *a, **k: done)
for n in ("place", "press", "push", "push_with_a_finger", "press_and_push", "withdraw", "raise_torso_for", "let_physics_run"): setattr(E, n, lambda self, *a, **k: None)
E.get_clear = lambda self, *a, **k: True
for NAME in names:
    try:
        t = TaskModule.tasks_by_name[NAME](robot=robot, seed=seed); e = t.compose()
        t.solve(e); write(done=True)
    except Exception as x:
        write(error=f"{type(x).__name__}: {str(x)[:200]}")
