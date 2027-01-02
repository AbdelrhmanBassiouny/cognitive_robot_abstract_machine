"""Do the rack job alone and write every number the control loop hands on, in full precision.
python record.py OUT SEED LAST_TICK CHANGE...    CHANGE: see changes.py"""
import os, sys, types, pickle, gzip, time, traceback, hashlib
m = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); m.TaskRunDatabase = None; sys.modules[m.__name__] = m
import numpy as np
out, seed, last = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
import changes
for c in sys.argv[4:]: getattr(changes, c + "_before_import", lambda: None)()
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
from cramph.executor import SteppedSimulationPacer
from semantic_digital_twin.collision_checking.collision_manager import CollisionManager
from giskardpy.qp.qp_controller import QPController
for c in sys.argv[4:]: getattr(changes, c)()
events, ticks, start = [], [0], time.time()
class Enough(BaseException): pass
def add(kind, **v): events.append((kind, ticks[0], {k: (np.array(x, copy=True) if isinstance(x, np.ndarray) else x) for k, x in v.items()}))
sleep = SteppedSimulationPacer.sleep
def slept(self):
    s = self.simulation.simulator; d = s._mj_data
    add("commands", ctrl=d.ctrl); sleep(self); ticks[0] += 1
    add("simulator", qpos=d.qpos, qvel=d.qvel, act=d.act, warmstart=d.qacc_warmstart, contacts=d.contact.geom.copy(), depths=d.contact.dist.copy())
    if last and ticks[0] >= last: raise Enough
SteppedSimulationPacer.sleep = slept
compute = CollisionManager.compute_collisions
def collisions(self):
    r = compute(self)
    add("collisions", pairs=[(str(c.body_a.name), str(c.body_b.name)) for c in r.contacts], distances=np.array([c.distance for c in r.contacts]), points=np.array([c.root_P_point_on_body_a for c in r.contacts]))
    return r
CollisionManager.compute_collisions = collisions
made = QPController.__post_init__
def post(self, *a, **k):
    made(self, *a, **k); cc = self.constraint_collection
    add("solver made", joints=[str(d.name) for d in self.active_degrees_of_freedom], constraints=[str(c.name) for c in cc._constraints], variables=[str(v) for v in self.float_variables])
QPController.__post_init__ = post
command = QPController.compute_command
def computed(self, *, world_state, life_cycle_state, float_variables):
    add("solver input", world_state=world_state, life_cycle=np.asarray(life_cycle_state), float_variables=float_variables)
    r = command(self, world_state=world_state, life_cycle_state=life_cycle_state, float_variables=float_variables)
    add("solver output", command=r); return r
QPController.compute_command = computed
solved = None
chain = OvenChain(chain=[OvenJob[j] for j in os.environ.get("JOBS", "RACK_OUT").split(",")], seed=seed, robot=RobotModel.PANDA_OMRON)
end = {}
try: end["done"] = chain.run()
except Enough: end["stopped"] = True
except Exception as x: traceback.print_exc(); end["failure"] = repr(x)[:300]
end.update(ticks=ticks[0], seconds=round(time.time() - start), changes=sys.argv[4:], reports=[(str(r.job), r.accomplished, r.simulated_seconds, str(r.plan_failure)[:200]) for r in chain.reports])
with gzip.open(out, "wb", compresslevel=1) as f: pickle.dump(dict(end=end, events=events), f)
print("END", end)
