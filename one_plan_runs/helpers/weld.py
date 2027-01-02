"""Test only: fastens the hand to the handle in the physics while the door is pulled by it, and records how hard the robot presses on itself and what the fastening holds. WELD=0 leaves the fastening out and only records."""
import gzip, json, os
import mujoco, numpy as np
from cramph.data_types import LifeCycleValue
from experiments.robocasa_atomic_tasks import oven_trace
from giskardpy.motion_statechart.tasks.grasped_mechanism import ArticulateGraspedMechanism

HAND, HANDLE, NAME = "gripper0_right_right_gripper", "handle", "test_only_hand_on_handle"
ON = os.environ.get("WELD", "1") == "1"
ROWS = []; _s = dict(pull=None, n=0, on=False, sum={}, names=None, was=None)


def install():
    from_file = mujoco.MjSpec.from_file
    def with_fastening(*a, **k):
        spec = from_file(*a, **k); names = [b.name for b in spec.bodies]
        if ON and HAND in names and HANDLE in names:
            e = spec.add_equality(); e.name = NAME; e.type = mujoco.mjtEq.mjEQ_WELD; e.objtype = mujoco.mjtObj.mjOBJ_BODY; e.name1, e.name2 = HAND, HANDLE; e.active = False
            e.solref = [0.006, 1.0]; e.solimp = [0.98, 0.999, 0.001, 0.5, 2]; print("FASTENING added", flush=True)
        elif ON: print("FASTENING not added", [n for n in names if "andle" in n][:20], HAND in names, flush=True)
        return spec
    mujoco.MjSpec.from_file = staticmethod(with_fastening)
    expand = ArticulateGraspedMechanism.expand
    def remember(self): _s["pull"] = self; return expand(self)
    ArticulateGraspedMechanism.expand = remember
    original = oven_trace.OvenTraceRecorder.take_in_step; force = np.zeros(6)
    def take(self, *, model, data):
        original(self, model=model, data=data); s = _s
        if s["names"] is None:
            s["names"] = [model.body(i).name for i in range(model.nbody)]; robot = {self.element_name(entity=b) for b in self.robot.bodies_with_collision}; s["robot"] = [n in robot for n in s["names"]]
        running = s["pull"] is not None and s["pull"].life_cycle_state == LifeCycleValue.RUNNING
        i = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_EQUALITY, NAME)
        if i >= 0 and running != s["on"]:
            if running:
                a, b = model.body(HAND).id, model.body(HANDLE).id; inv, q = np.zeros(4), np.zeros(4); mujoco.mju_negQuat(inv, data.xquat[a]); mujoco.mju_mulQuat(q, inv, data.xquat[b])
                model.eq_data[i, :3] = 0; model.eq_data[i, 3:6] = data.xmat[a].reshape(3, 3).T @ (data.xpos[b] - data.xpos[a]); model.eq_data[i, 6:10] = q; model.eq_data[i, 10] = 1.0
            data.eq_active[i] = running; s["on"] = running; print("FASTENED" if running else "LET GO", round(float(data.time), 2), flush=True)
        s["n"] += 1
        for c in range(data.ncon):
            g1, g2 = data.contact.geom[c]
            if g1 < 0 or g2 < 0: continue
            b1, b2 = int(model.geom_bodyid[g1]), int(model.geom_bodyid[g2])
            if not (s["robot"][b1] and s["robot"][b2]): continue
            mujoco.mj_contactForce(model, data, c, force)
            if force[0] > 0: k = tuple(sorted((s["names"][b1], s["names"][b2]))); s["sum"][k] = s["sum"].get(k, 0) + force[0]
        if s["n"] % 10: return
        held = None
        if i >= 0 and data.eq_active[i]:
            rows = (data.efc_type == mujoco.mjtConstraint.mjCNSTR_EQUALITY) & (data.efc_id == i); held = np.round(data.efc_force[rows], 1).tolist()
        ROWS.append(dict(t=round(float(data.time), 3), pulling=bool(running), own=[[*k, round(v / 10, 1)] for k, v in s["sum"].items()], held=held, door=round(float(data.joint(self.element_name(entity=self.door_joint)).qpos[0]), 4))); s["sum"] = {}
    oven_trace.OvenTraceRecorder.take_in_step = take


def write(path):
    with gzip.open(path, "wt") as f: [f.write(json.dumps(r) + "\n") for r in ROWS]
    pulls = [r for r in ROWS if r["pulling"]]; most = {}
    for r in ROWS:
        for a, b, n in r["own"]:
            if n > most.get((a, b), (0,))[0]: most[a, b] = (n, r["t"], r["door"])
    first = next((r for r in pulls if any("gripper" not in a or "gripper" not in b for a, b, n in r["own"])), None)
    print("OWN BODY", most, "FIRST while pulling", first and (first["t"], first["door"], first["own"])); print("DOOR most", max((r["door"] for r in ROWS), default=None), "end", ROWS and ROWS[-1]["door"])
