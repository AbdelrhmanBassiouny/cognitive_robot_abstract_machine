"""Record every press between robot and kitchen at the physics rate, with what each motor exerts. Measuring only: the robot never reads this."""
import gzip, json
import numpy as np, mujoco
from cramph.data_types import LifeCycleValue
from experiments.robocasa_atomic_tasks import oven_rack, oven_trace

ACTION = {}
ROWS = []
KEEP_EVERY = 10          # one row per 10 steps of 2 ms = 20 ms; a row holds the mean force of these steps (as BodyLoadWatch averages)
_state = {"n": 0, "sum": {}, "names": None}

def running():
    a = ACTION.get("action")
    if a is None: return "-"
    names = [n.name for n in a.descendants if isinstance(n, oven_rack.Deferred) and n.life_cycle_state == LifeCycleValue.RUNNING]
    return names[-1] if names else "-"

def watch_action(cls):
    original = cls.create_steps
    def create_steps(self):
        ACTION["action"] = self
        return original(self)
    cls.create_steps = create_steps

def install(actions):
    for cls in actions: watch_action(cls)
    original = oven_trace.OvenTraceRecorder.take_in_step
    force = np.zeros(6)
    def take(self, *, model, data):
        original(self, model=model, data=data)
        s = _state
        if s["names"] is None:
            robot = {self.element_name(entity=b) for b in self.robot.bodies_with_collision}
            s["robot"] = np.array([model.body(i).name in robot for i in range(model.nbody)])
            s["names"] = [model.body(i).name for i in range(model.nbody)]
            s["act"] = [model.actuator(i).name for i in range(model.nu)]
            s["tool"] = model.body(self.element_name(entity=self.arm.end_effector.tool_frame)).id
        s["n"] += 1
        for i in range(data.ncon):
            g1, g2 = data.contact.geom[i]
            if g1 < 0 or g2 < 0: continue
            b1, b2 = int(model.geom_bodyid[g1]), int(model.geom_bodyid[g2])
            r1, r2 = s["robot"][b1], s["robot"][b2]
            if r1 == r2: continue
            mujoco.mj_contactForce(model, data, i, force)
            if force[0] <= 0: continue
            frame = data.contact.frame[i].reshape(3, 3)
            # the force of the robot on the kitchen, in the world
            world = frame.T @ force[:3] * (1.0 if r1 else -1.0)
            key = (b1, b2) if r1 else (b2, b1)
            e = s["sum"].setdefault(key, np.zeros(4))
            e[0] += force[0]; e[1:] += world
        if s["n"] % KEEP_EVERY: return
        press = [[s["names"][a], s["names"][b], *np.round(v / KEEP_EVERY, 1).tolist()] for (a, b), v in s["sum"].items()]
        s["sum"] = {}
        ROWS.append(dict(t=round(float(data.time), 3), step=running(), press=press,
            motor=np.round(data.actuator_force, 1).tolist(), ctrl=np.round(data.ctrl, 4).tolist(), at=np.round(data.actuator_length, 4).tolist(),
            tool=np.round(data.xpos[s["tool"]], 4).tolist(),
            door=round(float(data.joint(self.element_name(entity=self.door_joint)).qpos[0]), 4),
            rack=round(float(data.joint(self.element_name(entity=self.rack_joint)).qpos[0]), 4)))
    oven_trace.OvenTraceRecorder.take_in_step = take

def write(path):
    with gzip.open(path, "wt") as f:
        f.write(json.dumps({"motors": _state.get("act")}) + "\n")
        for r in ROWS: f.write(json.dumps(r) + "\n")
