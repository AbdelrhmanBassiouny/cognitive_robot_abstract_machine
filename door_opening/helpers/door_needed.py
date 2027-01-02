"""python door_needed.py SEED LAYOUT STYLE OUT [RUNS] : from the model alone, no physics, robot still. How near the rack with its tray comes to the door on its whole
way out, for each share the door may be open. With RUNS also how near the robot comes to the door at each share, moving as in that run while the rack is handled."""
import gzip, json, sys
import numpy as np
from trimesh.collision import CollisionManager
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as H

seed, layout, style = map(int, sys.argv[1:4])
ep = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style).compose(); w = ep.world
[door] = CloseOven().doors(ep); [dname] = CloseOven().joint_names(ep); [rname] = SlideOvenRack().joint_names(ep)
dj, rj = ep.joints.connection(dname), ep.joints.connection(rname)
tray = ep.object_body(RoboCasaObjectName.OVEN_TRAY)
rack_T_tray = np.linalg.inv(rj.child.global_pose.to_np()) @ tray.global_pose.to_np()
def shapes(bodies): return [(b, s.mesh, s.origin.to_np()) for b in bodies for s in b.collision]
def manager(items):
    m = CollisionManager()
    for i, (b, mesh, o) in enumerate(items): m.add_object(f"{b.name.name}#{i}", mesh, o)
    return m
def place(m, items, poses):
    for i, (b, _, o) in enumerate(items): m.set_transform(f"{b.name.name}#{i}", poses[b] @ o)
D = shapes([door.root, door.handle.root]); R = shapes([rj.child]); T = shapes([tray])
md, mr, mt = manager(D), manager(R), manager(T)
shares = [0.5, 0.6, 0.7, 0.75, 0.8, 0.84, 0.88, 0.9, 0.92, 0.94, 0.96, 0.98, 1.0]
way = np.linspace(rj.dof.limits.lower.position, rj.dof.limits.upper.position, 17)
if abs(ep.joints.world_position_at_share(rname, 1.0) - way[-1]) > 1e-6: way = way[::-1]
rec = dict(seed=seed, layout=layout, style=style, rack_way=round(float(np.ptp(way)), 3), door_range=round(float(abs(ep.joints.world_position_at_share(dname, 1.0) - ep.joints.world_position_at_share(dname, 0.0))), 3), by_share={})
poses_at = {}
for s in shares:
    dj.position = ep.joints.world_position_at_share(dname, s); poses_at[s] = {b: b.global_pose.to_np() for b in (door.root, door.handle.root)}
gaps = {s: [9.0, 9.0] for s in shares}
for p in way:
    rj.position = float(p); r = rj.child.global_pose.to_np(); place(mr, R, {rj.child: r}); place(mt, T, {tray: r @ rack_T_tray})
    for s in shares:
        place(md, D, poses_at[s]); gaps[s] = [min(gaps[s][0], md.min_distance_other(mr)), min(gaps[s][1], md.min_distance_other(mt))]
rec["by_share"] = {s: dict(rack=round(g[0], 4), tray=round(g[1], 4)) for s, g in gaps.items()}
if len(sys.argv) > 5:
    P = [json.loads(l) for l in gzip.open(f"{sys.argv[5]}/seed_{seed}.press.gz", "rt")]; names = [n[:-6] for n in P[0]["motors"]]
    conn = {c.name.name: c for c in w.connections}; joints = [conn[n] if n in conn else next(c for k, c in conn.items() if k.endswith(n)) for n in names[:10]]
    drive = ep.robot.root.parent_connection; z0 = drive.origin.to_np()[2, 3]
    B = shapes(ep.robot.bodies_with_collision); mb = manager(B); bodies = {b for b, *_ in B}
    rows = P[1:]; first = next(i for i, q in enumerate(rows) if abs(q["rack"]) > 0.005); last = max(i for i, q in enumerate(rows) if abs(q["rack"]) > 0.005)
    near = {s: (9.0, None, None) for s in shares}
    for q in rows[max(0, first - 60):last + 1:6]:
        at = q["at"]; drive.origin = H.from_xyz_rpy(x=at[10], y=at[11], z=z0, yaw=at[12], reference_frame=w.root)
        for j, v in zip(joints, at[:10]): j.position = float(v)
        place(mb, B, {b: b.global_pose.to_np() for b in bodies})
        for s in shares:
            place(md, D, poses_at[s]); d, n = md.min_distance_other(mb, return_names=True)
            if d < near[s][0]: near[s] = (d, sorted(n), q["t"])
    rec["robot_moving_as_in_the_run"] = {s: (round(d, 4), n, t) for s, (d, n, t) in near.items()}
    rec["span"] = [rows[max(0, first - 60)]["t"], rows[last]["t"]]
print(json.dumps(rec)); open(sys.argv[4], "a").write(json.dumps(rec) + "\n")
