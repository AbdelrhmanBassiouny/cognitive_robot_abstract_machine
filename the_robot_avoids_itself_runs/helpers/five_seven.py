"""Measuring only: the smallest joint 6 in the run and every press between link 5 and link 7, at each physics step; printed at the end as FIVE_SEVEN."""
import atexit, json
import mujoco, numpy as np
S = dict(smallest_joint6=None, at=None, steps=0, steps_below_0_7=0, steps_touching_5_7=0, most_newton_5_7=0.0, touch_at=None, joint6_at_touch=None)
_m = {}
_step, _f = mujoco.mj_step, np.zeros(6)
def _ids(model):
    def one(kind, end):
        n = [i for i in range(model.nbody if kind == "b" else model.njnt) if (model.body(i) if kind == "b" else model.joint(i)).name.endswith(end)]
        return n[0] if len(n) == 1 else None
    a, b, j = one("b", "robot0_link5"), one("b", "robot0_link7"), one("j", "robot0_joint6")
    print("FIVE_SEVEN watches", a, b, j, flush=True)
    return None if None in (a, b, j) else (a, b, int(model.jnt_qposadr[j]))
def step(model, data, *a, **k):
    _step(model, data, *a, **k)
    if id(model) not in _m: _m[id(model)] = (model, _ids(model))
    ids = _m[id(model)][1]
    if ids is None: return
    q = float(data.qpos[ids[2]]); S["steps"] += 1; S["steps_below_0_7"] += q < 0.7
    if S["smallest_joint6"] is None or q < S["smallest_joint6"]: S["smallest_joint6"], S["at"] = round(q, 4), round(float(data.time), 2)
    if data.ncon == 0: return
    g = data.contact.geom; ok = (g >= 0).all(axis=1); b = model.geom_bodyid[g]
    hits = np.flatnonzero(ok & (((b[:, 0] == ids[0]) & (b[:, 1] == ids[1])) | ((b[:, 0] == ids[1]) & (b[:, 1] == ids[0]))))
    total = 0.0
    for c in hits: mujoco.mj_contactForce(model, data, int(c), _f); total += float(_f[0])
    if total > 0:
        S["steps_touching_5_7"] += 1
        if total > S["most_newton_5_7"]: S["most_newton_5_7"], S["touch_at"], S["joint6_at_touch"] = round(total, 1), round(float(data.time), 2), round(q, 3)
mujoco.mj_step = step
def report(): print("FIVE_SEVEN", json.dumps({k: (int(v) if isinstance(v, (bool, np.integer)) else v) for k, v in S.items()}), flush=True)
atexit.register(report)
