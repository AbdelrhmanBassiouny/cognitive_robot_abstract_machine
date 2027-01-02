"""python door_shut.py OUT old|new|whole LAYOUT:STYLE:SEED:OVEN : the kitchen let run for 3 s with physics, the robot still. Does the oven door stay shut, and what does it
touch? old/new only names the code found on PYTHONPATH; `whole` leaves the handle part of the door, as RoboCasa has it."""
import json, sys
from datetime import timedelta
import numpy as np, mujoco
from experiments.robocasa_atomic_tasks import oven_kitchen
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel
out, code = sys.argv[1:3]; layout, style, seed = map(int, sys.argv[3].split(":")[:3]); oven = sys.argv[3].split(":")[3]
if code == "whole": oven_kitchen.RoboCasaDoorHandleSplitter.ensure_handle = lambda self, *, door: None
ep = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style).compose()
[door] = CloseOven().doors(ep); [name] = CloseOven().joint_names(ep); dj = ep.joints.connection(name)
kinds = [type(s).__name__ for s in door.root.collision.shapes]; lim = dj.dof.limits
rec = dict(oven=oven, code=code, layout=layout, style=style, seed=seed, meshes=kinds.count("Mesh"), others=len(kinds) - kinds.count("Mesh"), range=round(lim.upper.position - lim.lower.position, 3), door=[], contacts={})
mine = {door.root.name.name} | ({door.handle.root.name.name} if door.handle else set())
with ep.executed(collision_avoidance=True, physics=True):
    s = ep.simulation.synchronizer.simulator; m, d = s._mj_model, s._mj_data
    for k in range(13):
        rec["door"].append(round(float(dj.position), 5))
        for i in range(d.ncon):
            c = d.contact[i]; n = [m.body(m.geom_bodyid[g]).name for g in (c.geom1, c.geom2)]
            if c.dist < 0 and any(any(x.endswith(y) for y in mine) for x in n) and not all(any(x.endswith(y) for y in mine) for x in n):
                key = " / ".join(sorted(n)); rec["contacts"][key] = min(rec["contacts"].get(key, 0), round(float(c.dist), 5))
        ep.let_physics_run(timedelta(seconds=0.25))
print(json.dumps(rec)); open(out, "a").write(json.dumps(rec) + "\n")
