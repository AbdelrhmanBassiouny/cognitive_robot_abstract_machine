"""Run run_oven_chain.py "rack out" with one change for a test of a cause, and record where the controller and the physics have the hand.

python run.py VARIANT REPORT --seed 60 ...   (from a checkout's root, its experiments/src on PYTHONPATH)
"""
import json, runpy, sys
import numpy as np
import experiments.robocasa_atomic_tasks.oven_chain  # noqa: the version checks are relaxed first
from experiments.robocasa_atomic_tasks import oven_rack, oven_trace
from cramph.data_types import LifeCycleValue

variant = sys.argv.pop(1)
probe = []
PULL = {}
original_create = oven_rack.PullTheOvenRackOutAction.create_steps
original_take = oven_trace.OvenTraceRecorder.take_in_step


def create_steps(action):
    PULL["action"] = action
    return original_create(action)


def running(node):
    return [n.name for n in node.descendants if isinstance(n, oven_rack.Deferred) and n.life_cycle_state == LifeCycleValue.RUNNING]


def take(self, *, model, data):
    before = len(self.trace.times)
    original_take(self, model=model, data=data)
    if len(self.trace.times) == before:
        return
    tool = self.arm.end_effector.tool_frame
    palm = self.arm.end_effector.root
    believed = tool.global_pose.to_np()
    body = data.body(self.element_name(entity=palm))
    physical = np.eye(4); physical[:3, :3] = body.xmat.reshape(3, 3); physical[:3, 3] = body.xpos
    physical = physical @ np.linalg.inv(palm.global_pose.to_np()) @ believed
    joints = [c for c in self.arm.active_connections]
    joints_row = {}
    for c in joints:
        try:
            joints_row[c.name.name] = [round(float(c.position), 3), round(float(data.joint(self.element_name(entity=c)).qpos[0]), 3)]
        except Exception as e:
            joints_row[str(c)[:40]] = repr(e)[:60]
    action = PULL.get("action")
    probe.append(dict(time=self.trace.times[-1], step=running(action)[-1:] if action is not None else None,
                      believed=believed[:3].round(4).tolist(), physical=physical[:3].round(4).tolist(), joints=joints_row,
                      base_believed=self.robot.root.global_pose.to_np()[:2, 3].round(3).tolist()))


oven_rack.PullTheOvenRackOutAction.create_steps = create_steps
oven_trace.OvenTraceRecorder.take_in_step = take
if variant != "as_it_is":
    import variants
    variants.apply(variant)
try:
    runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py", run_name="__main__")
finally:
    with open(sys.argv[1].replace(".json", ".probe"), "w") as f:
        for row in probe:
            f.write(json.dumps(row) + "\n")
