"""python save_model.py SEED LAYOUT STYLE OUT.mjb : the compiled physics model of a kitchen, for looking up friction, shapes and joints. Runs no job."""
import sys, mujoco
step = mujoco.mj_step
M = []
def first(model, data, *a, **k): M.append((model, data)) if not M else None; step(model, data, *a, **k)
mujoco.mj_step = first
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
seed, layout, style = map(int, sys.argv[1:4])
chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose()
with ep.executed(chain.collision_avoidance, True): ep.let_physics_run(); mujoco.mj_saveModel(M[0][0], sys.argv[4], None); print("SAVED", M[0][0].ngeom, flush=True)
