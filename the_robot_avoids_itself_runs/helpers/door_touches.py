"""python door_touches.py KITCHEN MODEL.mjb : puts the door at every angle in the compiled model (no physics step) and lists what its solid shapes touch beside the handle's fingers."""
import mujoco, numpy as np, sys
for spec in sys.argv[1:]:
    m = mujoco.MjModel.from_binary_path(spec); d = mujoco.MjData(m)
    b = m.body("handle").id
    while m.body_jntnum[b] == 0: b = m.body_parentid[b]
    j = m.body_jntadr[b]; adr = m.jnt_qposadr[j]
    def below(x):
        while x:
            if x == b: return True
            x = m.body_parentid[x]
        return False
    own = {x for x in range(m.nbody) if below(x)}; print("##", spec, m.body(b).name); seen = {}
    for angle in np.arange(0, m.jnt_range[j][1] + .001, 0.01):
        d.qpos[:] = m.qpos0; d.qpos[adr] = angle; mujoco.mj_forward(m, d)
        for c in range(d.ncon):
            g = d.contact.geom[c]; b1, b2 = m.geom_bodyid[g[0]], m.geom_bodyid[g[1]]
            if (b1 in own) == (b2 in own): continue
            x = b2 if b1 in own else b1
            while x and m.body_jntnum[x] == 0: x = m.body_parentid[x]
            if x and m.jnt_type[m.body_jntadr[x]] == mujoco.mjtJoint.mjJNT_FREE: continue  # loose things do not stand at their real place here
            o = g if b1 in own else g[::-1]; k = (m.body(m.geom_bodyid[o[0]]).name, int(o[0]), m.body(m.geom_bodyid[o[1]]).name, int(o[1]))
            seen.setdefault(k, []).append((round(float(angle), 2), round(float(d.contact.dist[c]) * 1000, 1)))
    for k, v in seen.items():
        deep = min(v, key=lambda e: e[1]); print("  ", k, "from", v[0][0], "to", v[-1][0], "deepest mm", deep[1], "at", deep[0], "| own shape", mujoco.mjtGeom(m.geom_type[k[1]]).name, np.round(m.geom_size[k[1]], 3).tolist(), "other", mujoco.mjtGeom(m.geom_type[k[3]]).name, np.round(m.geom_size[k[3]], 3).tolist())
