"""python settle_look.py SEED LAYOUT STYLE split|whole : the kitchen let run for a moment, the robot still. Does the door stay shut, and what does it touch? `whole` leaves the handle part of the door."""
import sys
from datetime import timedelta
import numpy as np, mujoco
from experiments.robocasa_atomic_tasks import oven_kitchen
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel
seed, layout, style = map(int, sys.argv[1:4])
if sys.argv[4] == "whole": oven_kitchen.RoboCasaDoorHandleSplitter.ensure_handle = lambda self, *, door: None
ep = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style).compose()
[door] = CloseOven().doors(ep); [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]
print("AT", sys.argv[1:], "collision shapes of the door", [type(s).__name__ for s in door.root.collision.shapes].count("Mesh"), "meshes", [type(s).__name__ for s in door.root.collision.shapes].count("Box"), "boxes")


def touched(m, d):
    L = {}
    for i in range(d.ncon):
        c = d.contact[i]; g = (c.geom1, c.geom2); n = [m.body(m.geom_bodyid[x]).name for x in g]
        if any("door" in x and "oven" in x for x in n):
            f = np.zeros(6); mujoco.mj_contactForce(m, d, i, f); k = tuple(f"{a}[{['plane','hf','sphere','capsule','ell','cyl','box','mesh'][m.geom_type[x]]}]" for a, x in zip(n, g)); o = L.get(k, (1, 0)); L[k] = (min(o[0], round(float(c.dist), 4)), round(o[1] + float(f[0])))
    return L


with ep.executed(collision_avoidance=True, physics=True):
    s = ep.simulation.synchronizer.simulator; m, d = s._mj_model, s._mj_data
    for k in range(8):
        print("AT door", round(float(dj.position), 4), touched(m, d)); ep.let_physics_run(timedelta(seconds=0.25))
