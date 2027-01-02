"""python plan_check.py OUT LAYOUT:STYLE:SEED... : composes the kitchen the chain runs in and asks each job for its plan only; nothing moves, no physics."""
import json, sys, time
import numpy as np
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenState
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut, SlideOvenRack
from experiments.robocasa_atomic_tasks.let_down_doors import LetTheDoorDownByItsHandleAction
from experiments.robocasa_atomic_tasks.robots import RobotModel

out = open(sys.argv[1], "a")


def attempt(f):
    try:
        return f() or "ok"
    except Exception as e:
        return f"{type(e).__name__}: {e}"[:160]


for triple in sys.argv[2:]:
    layout, style, seed = map(int, triple.split(":")); t0 = time.time(); rec = dict(layout=layout, style=style, seed=seed)
    try:
        chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style)
        episode = chain.compose(); env = episode.environment
        rec["rack_level"] = env.rack_level; rec["rack_joint"] = SlideOvenRack().joint_names(episode)
        [door] = CloseOven().doors(episode)
        rec["handle"] = None if door.handle is None else door.handle.root.name.name
        rec["door"] = attempt(lambda: LetTheDoorDownByItsHandleAction.from_handle(handle=door.handle, arm=episode.arm) and None)
        chain.start = OvenState(door_share=1.0, rack_share=0.0); chain.put_the_oven_into_its_start_state(episode=episode)
        chain.ask_for(job=PullOvenRackOut()); rack = PullOvenRackOut().rack(episode=episode)
        bar = rack.front_bar(); T = rack.body.global_pose.to_np() @ bar.origin.to_np()
        size = np.abs(T[:3, :3]) @ np.array([bar.scale.x, bar.scale.y, bar.scale.z]); w = np.abs(rack.pull_direction())
        rec["bar"] = dict(deep=round(float(size @ w), 3), high=round(float(size[2]), 3), wide=round(float(size @ np.array([w[1], w[0], 0])), 3), height=round(float(T[2, 3]), 3))
        def pull():
            s = PullOvenRackOut().rack_pull(episode=episode).stand; rec["pull_stand"] = [round(float(s.x), 2), round(float(s.y), 2)]
        rec["rack_out"] = attempt(pull)
        chain.start = OvenState(); chain.put_the_oven_into_its_start_state(episode=episode)
        chain.ask_for(job=SlideOvenRack()); rec["rack_in"] = attempt(lambda: SlideOvenRack().rack_push(episode=episode) and None)
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:250]
    rec["seconds"] = round(time.time() - t0, 1); out.write(json.dumps(rec, default=float) + "\n"); out.flush()
