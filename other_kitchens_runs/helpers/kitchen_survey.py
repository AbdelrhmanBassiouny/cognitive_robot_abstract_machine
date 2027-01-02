"""python kitchen_survey.py OUT LAYOUT:STYLE... : builds each kitchen without moving anything and measures what the oven jobs need."""
import json, signal, sys, time
import numpy as np, mujoco
import experiments.robocasa_atomic_tasks.oven_chain  # noqa
from semantic_digital_twin.adapters.robocasa_dataset.loader import RoboCasaDatasetLoader



def too_long(*_): raise TimeoutError("no kitchen after 45 s: RoboCasa finds no place for the things")


signal.signal(signal.SIGALRM, too_long)
out = open(sys.argv[1], "a")
loader = RoboCasaDatasetLoader()


def corners(m, d, g):
    R = d.geom_xmat[g].reshape(3, 3)
    if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
        k = m.geom_dataid[g]; a, n = m.mesh_vertadr[k], m.mesh_vertnum[k]
        P = m.mesh_vert[a:a + n]
    else:
        s = m.geom_size[g] if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_BOX else m.geom_size[g][[0, 0, 1]]
        P = np.array([[x, y, z] for x in (-s[0], s[0]) for y in (-s[1], s[1]) for z in (-s[2], s[2])])
    return d.geom_xpos[g] + P @ R.T


HIT = []


def free_way(m, d, start, way, skip, far=4.0):
    """How far a thing may go along a way before something solid of the kitchen stands there."""
    gone, p = 0.0, np.array(start, float)
    while gone < far:
        g = np.array([-1], dtype=np.int32)
        r = mujoco.mj_ray(m, d, p, way, None, 1, -1, g)
        if r < 0 or g[0] < 0: return far
        name = m.body(int(m.geom_bodyid[g[0]])).name
        if skip(name) or not (m.geom_contype[g[0]] or m.geom_conaffinity[g[0]]):
            gone += r + 1e-3; p = p + (r + 1e-3) * way; continue
        HIT.append(name); return min(far, gone + r)
    return far


for pair in sys.argv[2:]:
    layout, style = map(int, pair.split(":")); t0 = time.time(); rec = dict(layout=layout, style=style)
    try:
        signal.alarm(45)
        env = loader.build_task_environment(task_name="PickPlaceCounterToOven", layout_id=layout, style_id=style, seed=1)
        signal.alarm(0)
        m, d = env.sim.model._model, env.sim.data._data
        for j in range(m.njnt):
            if m.joint(j).name.startswith(env.oven.naming_prefix): d.qpos[m.jnt_qposadr[j]] = 0.0
        mujoco.mj_forward(m, d)
        pre = env.oven.naming_prefix
        body = lambda n: m.body(pre + n).id
        out_way = None
        R = d.xmat[body("rack0")].reshape(3, 3)
        out_way = np.round(R @ m.jnt_axis[m.joint(pre + "rack0_joint").id], 6); side = np.cross([0, 0, 1.0], out_way)
        rec["oven_model"] = env.oven._xml if hasattr(env.oven, "_xml") else str(env.style_ids if hasattr(env, "style_ids") else "")
        door_geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] == body("door") and (m.geom_contype[g] or m.geom_conaffinity[g])]
        boxes = [(corners(m, d, g) @ np.array([side, out_way, [0, 0, 1.0]]).T) for g in door_geoms]
        allp = np.concatenate(boxes); lo, hi = allp.min(0), allp.max(0)
        panel = max(boxes, key=lambda b: np.ptp(b[:, 0]) * np.ptp(b[:, 2]))
        front = max((b for b in boxes if b is not panel), key=lambda b: b[:, 1].max() if np.ptp(b[:, 0]) > 0.1 else -9)
        rec["door_shapes"] = [["plane","hf","sphere","capsule","ellipsoid","cylinder","box","mesh"][m.geom_type[g]] for g in door_geoms].count("cylinder")
        hinge = d.xanchor[m.joint(pre + "door_joint").id]
        rec.update(name=env.oven.name, door_axis=np.round(d.xaxis[m.joint(pre + "door_joint").id], 2).tolist(), out_way=out_way.tolist(),
            hinge_height=hinge[2], door_width=hi[0] - lo[0], door_height=hi[2] - lo[2], door_reach=float(hi[2] - hinge[2]),
            handle_height=front[:, 2].mean(), handle_width=np.ptp(front[:, 0]), handle_thick=np.ptp(front[:, 2]), handle_deep=np.ptp(front[:, 1]),
            handle_gap=front[:, 1].min() - panel[:, 1].max(), door_range=m.jnt_range[m.joint(pre + "door_joint").id][1],
            door_damping=float(m.dof_damping[m.joint(pre + "door_joint").dofadr[0]]), door_friction=float(m.dof_frictionloss[m.joint(pre + "door_joint").dofadr[0]]), door_mass=float(m.body_subtreemass[body("door")]))
        racks = {}
        for r in ("rack0", "rack1"):
            i = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, pre + r)
            if i < 0: continue
            gs = [g for g in range(m.ngeom) if m.geom_bodyid[g] == i and (m.geom_contype[g] or m.geom_conaffinity[g])]
            P = np.concatenate([corners(m, d, g) for g in gs]) @ np.array([side, out_way, [0, 0, 1.0]]).T
            J = m.joint(pre + r + "_joint")
            racks[r] = dict(top=P[:, 2].max(), width=np.ptp(P[:, 0]), deep=np.ptp(P[:, 1]), travel=float(J.range[1]), front_behind_door=float(panel[:, 1].max() - P[:, 1].max()), above_hinge=float(P[:, 2].max() - hinge[2]), damping=float(m.dof_damping[J.dofadr[0]]), friction=float(m.dof_frictionloss[J.dofadr[0]]))
        rec["racks"] = racks
        k = body("knob_temp"); gs = [g for g in range(m.ngeom) if m.geom_bodyid[g] == k and (m.geom_contype[g] or m.geom_conaffinity[g])]
        P = np.concatenate([corners(m, d, g) for g in gs]) @ np.array([side, out_way, [0, 0, 1.0]]).T
        centre = allp.mean(0)
        rec["knob"] = dict(height=P[:, 2].mean(), wide=np.ptp(P[:, 0]), high=np.ptp(P[:, 2]), deep=np.ptp(P[:, 1]), to_the_side=float(P[:, 0].mean() - (lo[0] + hi[0]) / 2), before_the_door=float(P[:, 1].max() - panel[:, 1].max()))
        # free floor in front of the door and beside it
        mid = (lo[0] + hi[0]) / 2; y0 = hi[1] + 0.03
        skip = lambda n: n.startswith(("robot0", "mobilebase0", "gripper0", "base0")) or n.startswith(pre) or n.startswith(("obj", "oven_tray"))
        to_world = lambda a, b, z: a * side + b * out_way + np.array([0, 0, z])
        HIT.clear(); rec["floor_in_front"] = min(free_way(m, d, to_world(mid + s, y0, z), out_way, skip) for s in (-0.3, 0, 0.3) for z in (0.15, 0.4, 0.8))
        rec["in_front"] = sorted(set(HIT))[:6]
        for label, w in (("left_of_the_robot", -side), ("right_of_the_robot", side)):
            # the robot faces the oven, so its left is where the cross product points away from
            rec["floor_" + label] = min(free_way(m, d, to_world(mid, y0 + b, z), w, skip) for b in (0.15, 0.5, 0.9) for z in (0.15, 0.4, 0.8))
        # RoboCasa's robot start, food and its counter
        food = d.xpos[env.obj_body_id["obj"]]; q = np.array([food @ side, food @ out_way, food[2]])
        rec["food"] = dict(beside=float(q[0] - mid), before_the_door=float(q[1] - hi[1]), height=float(q[2]), counter=env.counter.name, counter_yaw=round(float(np.degrees(env.counter.rot)) % 360), oven_yaw=round(float(np.degrees(env.oven.rot)) % 360))
        env.close()
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:200]
    signal.alarm(0)
    rec["seconds"] = round(time.time() - t0, 1)
    out.write(json.dumps(rec, default=float) + "\n"); out.flush()
