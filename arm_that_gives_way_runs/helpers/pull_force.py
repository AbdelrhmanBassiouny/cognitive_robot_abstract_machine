"""pull_force.py FIXTURES: the slow pull each RoboCasa door, drawer and rack needs, from its compiled model (gravity, spring, friction)."""
import sys, glob, os, collections, numpy as np, mujoco
root = sys.argv[1]; out = collections.defaultdict(list); bad = 0
for kind in ("ovens", "stoves", "dishwashers", "fridges", "microwaves", "toaster_ovens"):
    for p in sorted(glob.glob(f"{root}/{kind}/*/model.xml")):
        try: m = mujoco.MjModel.from_xml_path(p)
        except Exception as e: bad += 1; print("not loaded", p, str(e)[:80]) if bad < 4 else 0; continue
        d = mujoco.MjData(m)
        for j in range(m.njnt):
            n = m.joint(j).name.lower(); word = next((w for w in ("door", "rack", "drawer", "tray") if w in n), None)
            if not word or m.jnt_type[j] < 2: continue
            low, high = m.jnt_range[j]; a, dof = m.jnt_qposadr[j], m.jnt_dofadr[j]; shut, wide = (low, high) if abs(low) < abs(high) else (high, low)
            sign = np.sign(wide - shut); body = m.jnt_bodyid[j]; lever = 1.0
            mujoco.mj_resetData(m, d); d.qpos[a] = shut; mujoco.mj_forward(m, d)
            if m.jnt_type[j] == 3:
                def under(b):
                    while b:
                        if b == body: return True
                        b = m.body_parentid[b]
                    return False
                gs = [g for g in range(m.ngeom) if under(m.geom_bodyid[g])]; hs = [g for g in gs if "handle" in (m.geom(g).name or "")] or gs
                ax = d.xaxis[j]; lever = max(np.linalg.norm(np.cross(ax, d.geom_xpos[g] - d.xanchor[j])) for g in hs)
            pull = []
            for s in np.linspace(0, 1, 11):
                d.qpos[a] = shut + s * (wide - shut); d.qvel[:] = 0; mujoco.mj_forward(m, d)
                pull.append((sign * (d.qfrc_bias[dof] - d.qfrc_passive[dof]) + m.dof_frictionloss[dof]) / max(lever, .05))
            out[kind, word, "turns" if m.jnt_type[j] == 3 else "slides"].append((max(pull), min(pull), lever, abs(wide - shut), m.body_subtreemass[body]))
print("models not loaded", bad)
for k, v in out.items():
    v = np.array(v); q = lambda i: "%.1f / %.1f / %.1f" % tuple(np.percentile(v[:, i], (5, 50, 95)))
    print(*k, len(v), "| hardest slow pull N", q(0), "| softest", q(1), "| lever m", q(2), "| travel", q(3), "| kg", q(4))
