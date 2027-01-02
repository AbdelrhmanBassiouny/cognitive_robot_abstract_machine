"""python hold.py : does the hold bear the pull? For B, E and G, from the recorded runs and the compiled physics models, without running any physics.
needed = force along the handle's path that the door's own weight, spring, damping, friction and inertia ask of the hand (before: with a smooth planned opening; after: with the recorded one)
bear   = friction of both pads on their load, as part of what the limit surface allows (1 = slips); the pads touch with sliding friction only (condim 3, no turning friction)."""
import gzip, json, mujoco, numpy as np, sys
RUNS = {"B": "/opt/cram/runs/itself/whole/old/seed_401", "E": "/opt/cram/runs/itself/whole/old/seed_404", "G": "/opt/cram/runs/itself/whole/new/seed_406",
        "E earlier code": "/opt/cram/runs/kitchens/box/seed_404"}
FINGERS = 70.0  # newton, the most each finger motor exerts
def smooth(x, n=5): return np.convolve(np.pad(x, n // 2, mode="edge"), np.ones(n) / n, "valid")
for name, f in RUNS.items():
    m = mujoco.MjModel.from_binary_path(f"/opt/cram/runs/hold/{name[0]}.mjb"); d = mujoco.MjData(m); mujoco.mj_forward(m, d)
    b = m.body("handle").id
    while m.body_jntnum[b] == 0: b = m.body_parentid[b]
    j = m.body_jntadr[b]; dof = m.jnt_dofadr[j]; anchor, axis = d.xanchor[j].copy(), d.xaxis[j].copy()
    # inertia about the hinge from the bodies of the door
    def below(x):
        while x:
            if x == b: return True
            x = m.body_parentid[x]
        return False
    parts = [x for x in range(m.nbody) if below(x)]; inertia = float(m.dof_armature[dof]); 
    for x in parts:
        R = d.ximat[x].reshape(3, 3); r = d.xipos[x] - anchor; r = r - axis * (r @ axis)
        inertia += float(axis @ (R @ np.diag(m.body_inertia[x]) @ R.T) @ axis + m.body_mass[x] * (r @ r))
    mass = sum(m.body_mass[x] for x in parts); com = sum(m.body_mass[x] * d.xipos[x] for x in parts) / mass
    mu = max(max(m.geom_friction[i][0] for i in range(m.ngeom) if m.body(m.geom_bodyid[i]).name == "handle"), max(m.geom_friction[i][0] for i in range(m.ngeom) if m.body(m.geom_bodyid[i]).name.endswith("_tip")))
    def turned(v, angle):
        q = np.zeros(4); mujoco.mju_axisAngle2Quat(q, axis, angle); out = np.zeros(3); mujoco.mju_rotVecQuat(out, v, q); return out
    def weight_torque(angle): return float(np.cross(turned(com - anchor, angle), np.array([0, 0, -9.81 * mass])) @ axis)
    R_ = [json.loads(l) for l in gzip.open(f + ".press.gz", "rt")][1:]
    held = [i for i, r in enumerate(R_) if any(p[1] == "handle" and "tip" in p[0] for p in r["press"])]; first = held[0]
    t = np.array([r["t"] for r in R_]); q = np.array([r["door"] for r in R_]); tool = np.array([r["tool"] for r in R_])
    end = next((i for i in range(first, len(R_)) if abs(q[i]) > 0.02 and not any(p[1] == "handle" and "tip" in p[0] for p in R_[i]["press"])), len(R_) - 1)
    begin = max(i for i in range(first, end) if abs(q[i]) < 0.003); top = next((i for i in range(begin, end) if q[i] >= 0.985 * q[begin:end].max()), end)
    arm = tool[begin] - anchor; arm = arm - axis * (arm @ axis); lever = float(np.linalg.norm(arm)); sign = 1.0
    w = smooth(np.gradient(q, t)); a = smooth(np.gradient(w, t))
    def needed(angle, speed, acceleration): return (inertia * acceleration + m.dof_damping[dof] * speed + m.jnt_stiffness[j] * angle + m.dof_frictionloss[dof] * np.sign(speed) - weight_torque(angle)) / lever
    limit = 2 * mu * FINGERS
    full = m.jnt_range[j][1]; peak = max(w[begin:top]) ; plan = [needed(x, peak, s * peak / 0.2) for x in np.linspace(0, full, 50) for s in (1, 0, -1)]
    print(f"\n## {name}: door {mass:.1f} kg, inertia {inertia:.2f}, lever {lever:.2f} m, friction {mu}, both pads bear at most {limit:.0f} N; held {t[first]:.2f} to {t[end]:.2f} s, door at the end of the hold {q[end]:.3f}, fastest {peak:.2f} rad/s")
    print(f"   before: needed {min(plan):.0f} to {max(plan):.0f} N = at most {max(map(abs, plan)) / limit:.0%} of what the pads bear; standing still at the end {needed(full, 0, 0):.0f} N")
    rows = []
    for i in range(begin, end + 1):
        out = np.zeros(3); use = {}; N = {}
        for p in R_[i]["press"]:
            if p[1] != "handle": continue
            F = np.array(p[3:]); out += F
            if "tip" in p[0]: k = p[0][-12:-4]; N[k] = p[2]; use[k] = np.sqrt(max(F @ F - p[2] ** 2, 0)) / (mu * p[2]) if p[2] > 1 else 9
        along = np.cross(axis, turned(arm, q[i])); along /= np.linalg.norm(along); radial = turned(arm, q[i]) / lever
        slid = tool[i] - (anchor + turned(arm, q[i]) + axis * ((tool[begin] - anchor) @ axis)) ; inhand = turned(slid, -q[i])
        rows.append((t[i], q[i], needed(q[i], w[i], a[i]), out @ along, out @ radial, out @ axis, max(use.values(), default=np.nan), min(N.values(), default=0), np.linalg.norm(slid) * 1000, inhand * 1000, w[i]))
    import collections
    print("   t, door | needed along path N | recorded: along, outward from hinge, along bar N | worst pad share | least pad press N | hand away from its place on the handle mm")
    for i in sorted(set(np.linspace(0, min(len(rows) - 1, top - begin + 5), 16).astype(int)) | set(range(max(0, len(rows) - 6), len(rows)) if name in ("B", "E earlier code") else [])):
        r = rows[i]; print(f"   {r[0]:.2f} {r[1]:.3f} | {r[2]:6.0f} | {r[3]:6.0f} {r[4]:6.0f} {r[5]:6.0f} | {r[6]:.2f} | {r[7]:5.0f} | {r[8]:5.1f} {np.round(r[9], 1).tolist()}")
    move = rows[:top - begin]; print(f"   while moving: recorded whole force median {np.median([np.hypot(np.hypot(r[3], r[4]), r[5]) for r in move]):.0f}, most {max(np.hypot(np.hypot(r[3], r[4]), r[5]) for r in move):.0f} N; needed median {np.median([abs(r[2]) for r in move]):.0f}, most {max(abs(r[2]) for r in move):.0f} N; worst pad share median {np.nanmedian([r[6] for r in move]):.2f}, time above 0.95: {np.mean([r[6] > .95 for r in move]):.0%}")
