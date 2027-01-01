"""Record every contact point of a fingertip with the handle while the door swings: which shapes, where and which way in the handle's own frame, how deep."""
import json, sys, numpy as np, mujoco
from experiments.robocasa_atomic_tasks import oven_trace
OUT = []
def every_contact():
    original = oven_trace.OvenTraceRecorder.take_in_step; seen = {"head": 0}; force = np.zeros(6)
    def take(self, *, model, data):
        original(self, model=model, data=data)
        names = [model.body(i).name for i in range(model.nbody)]
        handle = next(i for i, n in enumerate(names) if n == "handle") if "handle" not in seen else seen["handle"]
        seen["handle"] = handle; tips = [i for i, n in enumerate(names) if n.endswith("_tip")]
        R, o = data.xmat[handle].reshape(3, 3), data.xpos[handle]
        if not seen["head"]:
            seen["head"] = 1
            geoms = [dict(id=g, body=names[model.geom_bodyid[g]], type=int(model.geom_type[g]), size=model.geom_size[g].round(4).tolist(), at=model.geom_pos[g].round(4).tolist(), solref=model.geom_solref[g].tolist(), friction=model.geom_friction[g].tolist(), con=[int(model.geom_contype[g]), int(model.geom_conaffinity[g])]) for g in range(model.ngeom) if model.geom_bodyid[g] in tips + [handle]]
            OUT.append(dict(geoms=geoms, mj=mujoco.__version__, cone=int(model.opt.cone), step=model.opt.timestep))
        row = []
        for i in range(data.ncon):
            g = [int(x) for x in data.contact.geom[i]]
            if min(g) < 0: continue
            b = [int(model.geom_bodyid[x]) for x in g]
            if not (handle in b and (b[0] in tips or b[1] in tips)): continue
            mujoco.mj_contactForce(model, data, i, force); frame = data.contact.frame[i].reshape(3, 3); sign = 1 if b[1] == handle else -1
            row.append(dict(tip=names[b[0] if b[1] == handle else b[1]][-10:-4], g=g, n=(R.T @ frame[0] * sign).round(2).tolist(), at=(R.T @ (data.contact.pos[i] - o)).round(4).tolist(), d=round(float(data.contact.dist[i]) * 1000, 3), f=round(float(force[0]), 1), t=np.round(force[1:3], 1).tolist(), v=(R.T @ (frame.T @ force[:3]) * sign).round(1).tolist()))
        if row:
            H = {names[t][-10:-4]: (R.T @ data.xmat[t].reshape(3, 3)).round(4).tolist() for t in tips}
            P = {names[t][-10:-4]: (R.T @ (data.xpos[t] - o)).round(4).tolist() for t in tips}
            door = float(data.joint(self.element_name(entity=self.door_joint)).qpos[0])
            OUT.append(dict(t=round(float(data.time), 3), door=round(door, 4), tip_turn=H, tip_at=P, c=row))
    oven_trace.OvenTraceRecorder.take_in_step = take
    import atexit, gzip
    path = next(a for a in sys.argv if a.endswith(".json")).replace(".json", ".contacts.gz")
    atexit.register(lambda: gzip.open(path, "wt").write("\n".join(map(json.dumps, OUT))))

def before_each_step(change):
    original = oven_trace.OvenTraceRecorder.take_in_step
    def take(self, *, model, data):
        change(self, model, data); original(self, model=model, data=data)
    oven_trace.OvenTraceRecorder.take_in_step = take
def loose_fingers():
    """The finger motors hold with 20 N instead of 70 N from the moment the door has begun to swing."""
    def change(self, model, data):
        if data.joint(self.element_name(entity=self.door_joint)).qpos[0] < 0.02: return
        for a in range(model.nu):
            if "finger" in model.actuator(a).name or "finger" in model.joint(model.actuator_trnid[a, 0]).name:
                if model.actuator_forcerange[a, 1] != 20: OUT.append(dict(loose=model.actuator(a).name, was=model.actuator_forcerange[a].tolist()))
                model.actuator_forcelimited[a] = 1; model.actuator_forcerange[a] = [-20, 20]
    before_each_step(change)
def smooth_bar():
    """One straight box of the bar's own thickness takes the place of the handle's pieces within reach of the fingers."""
    done = []
    def change(self, model, data):
        if done: return
        done.append(1); handle = model.body("handle").id
        pieces = [g for g in range(model.ngeom) if model.geom_bodyid[g] == handle and model.geom_contype[g] and abs(model.geom_pos[g][0]) < 0.11]
        bar = pieces[0]
        for g in pieces[1:]: model.geom_contype[g] = model.geom_conaffinity[g] = 0
        size = [0.11, 0.0115, 0.0125]
        model.geom_type[bar] = 6; model.geom_dataid[bar] = -1; model.geom_size[bar] = size; model.geom_pos[bar] = [0, -0.3205, 0.1699]; model.geom_quat[bar] = [1, 0, 0, 0]
        model.geom_rbound[bar] = np.linalg.norm(size); model.geom_aabb[bar] = [0, 0, 0, *size]
        body = model.body_bvhadr[handle], model.body_bvhnum[handle]
        OUT.append(dict(smooth=len(pieces), bvh=[int(x) for x in body]))
    before_each_step(change)
