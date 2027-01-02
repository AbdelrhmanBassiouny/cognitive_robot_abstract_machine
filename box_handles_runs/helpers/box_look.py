"""python box_look.py SEED LAYOUT STYLE DOOR... : model only, nothing is moved by physics. What the oven door touches at each angle, and where the hand sat on the bar when the fingers had closed and while the door was pulled."""
import gzip, json, sys
import numpy as np, mujoco
from scipy.spatial.transform import Rotation as Rot
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as H
seed, layout, style = map(int, sys.argv[1:4])
ep = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style).compose(); w = ep.world; robot = ep.robot
m = ep.environment.sim.model._model; d = ep.environment.sim.data._data; pre = ep.environment.oven.naming_prefix
j = m.joint(pre + "door_joint"); D = {int(j.id)}; door_body = m.body(pre + "door").id
print("door: mass", round(float(m.body_subtreemass[door_body]), 1), "friction", m.dof_frictionloss[j.dofadr[0]], "damping", m.dof_damping[j.dofadr[0]], "stiffness", m.jnt_stiffness[j.id], "range", m.jnt_range[j.id], "armature", m.dof_armature[j.dofadr[0]])
g = [i for i in range(m.ngeom) if "door_handle_main" in (m.geom(i).name or "") and m.geom(i).name.startswith(pre)][0]; print("bar friction", m.geom_friction[g], "half size", m.geom_size[g])
# the jobs put rack and tray into their start places in the robot's world; copy them, the simulation has them elsewhere until it starts
known = {c.name.name: c for c in w.connections}
for i in range(m.njnt):
    n = m.joint(i).name
    if n.startswith(pre) and n in known and hasattr(known[n], "position"): d.qpos[m.jnt_qposadr[i]] = known[n].position; print("joint", n, round(float(known[n].position), 4), "range", m.jnt_range[i])
tray = next(b for b in w.bodies if b.name.name == "oven_tray_main"); X = tray.global_pose.to_np(); k = m.body_jntadr[m.body("oven_tray_main").id]
if k >= 0: q = m.jnt_qposadr[k]; d.qpos[q:q + 3] = X[:3, 3]; d.qpos[q + 3:q + 7] = Rot.from_matrix(X[:3, :3]).as_quat()[[3, 0, 1, 2]]
for a in map(float, sys.argv[4:]):
    d.qpos[j.qposadr[0]] = a; mujoco.mj_forward(m, d); L = {}
    for c in d.contact[:d.ncon]:
        b = [m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]]
        if (m.body_rootid[b[0]] == m.body_rootid[door_body] and door_body in (b[0], m.body_parentid[b[0]])) or door_body in (b[1], m.body_parentid[b[1]]): L[(m.body(b[0]).name, m.body(b[1]).name)] = min(L.get((m.body(b[0]).name, m.body(b[1]).name), 1), round(float(c.dist), 4))
    print("door at", a, "torque of gravity and spring on it", round(float(d.qfrc_passive[j.dofadr[0]] - d.qfrc_bias[j.dofadr[0]]), 2), "touches", L)
P = [json.loads(l) for l in gzip.open(f"/opt/cram/runs/kitchens/box/seed_{seed}.press.gz", "rt")]; names = [n[:-6] for n in P[0]["motors"]]; conn = {c.name.name: c for c in w.connections}
J = [conn[n] if n in conn else next(c for k, c in conn.items() if k.endswith(n)) for n in names[:10]]
drive = robot.root.parent_connection; z0 = drive.origin.to_np()[2, 3]; [door] = CloseOven().doors(ep); [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]; tool = ep.arm.end_effector.tool_frame
hold = [p for p in P[1:] if len([x for x in p["press"] if "tip" in x[0] and "handle" in x[1]]) == 2]; print("held from", hold[0]["t"] if hold else None, "to", hold[-1]["t"] if hold else None)
box = door.handle.root.visual
for p in [hold[0], hold[len(hold) // 2], *hold[-6:]] if hold else P[-3:]:
    at = p["at"]; drive.origin = H.from_xyz_rpy(x=at[10], y=at[11], z=z0, yaw=at[12], reference_frame=w.root)
    for c, q in zip(J, at[:10]): c.position = float(q)
    dj.position = p["door"]; R = dj.child.global_pose.to_np(); T = np.linalg.inv(R) @ tool.global_pose.to_np()
    b = door.handle.root.collision.bounding_box_collection_in_frame(reference_frame=door.root).bounding_box().to_array_bounds()
    pitch = np.degrees(np.arctan2(T[2, 2], np.hypot(T[0, 2], T[1, 2])))
    print(p["t"], "door", round(p["door"], 3), "tool in the door's frame", np.round(T[:3, 3], 3), "bar from", np.round(b.lower, 3), "to", np.round(b.upper, 3), "hand pitch in the door's frame", round(float(pitch), 1), [(x[0][-11:], round(x[2])) for x in p["press"]])
