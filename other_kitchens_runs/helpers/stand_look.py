"""python stand_look.py SEED LAYOUT STYLE T : how close the robot is to what when it stands where the record says at second T, and at the stand it was sent to. Model only."""
import gzip, json, sys
import numpy as np
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel
from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as H
seed, layout, style = map(int, sys.argv[1:4]); T = float(sys.argv[4])
ep = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style).compose(); w = ep.world; robot = ep.robot
P = [json.loads(l) for l in gzip.open(f"/opt/cram/runs/kitchens/count/seed_{seed}.press.gz", "rt")]
names = [n[:-6] for n in P[0]["motors"]]; conn = {c.name.name: c for c in w.connections}
joints = [conn[n] if n in conn else next(c for k, c in conn.items() if k.endswith(n)) for n in names[:10]]
at = min(P[1:], key=lambda p: abs(p["t"] - T))["at"]; drive = robot.root.parent_connection; z0 = drive.origin.to_np()[2, 3]
[door] = CloseOven().doors(ep); [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]
b = door.handle.root.collision.bounding_box_collection_in_frame(reference_frame=w.root).bounding_box().to_array_bounds(); mid = ((b.lower + b.upper) / 2)[:2]
into = dj.parent.global_pose.to_np()[:2, 1]; into = into / np.linalg.norm(into); right = np.array([into[1], -into[0]])
xy = mid - 0.6 * into - 0.45 * right; own = set(robot.bodies_with_collision); w.collision_manager.update_collision_matrix()
for c, q in zip(joints, at[:10]): c.position = float(q)
print("start", P[1]["at"][10:13])
for name, (x, y, a) in {"where it stands": at[10:13], "the stand": (*xy, np.arctan2(into[1], into[0]) + 0.1)}.items():
    drive.origin = H.from_xyz_rpy(x=x, y=y, z=z0, yaw=a, reference_frame=w.root); m = w.collision_manager; L = []
    for c in m.compute_collisions().contacts:
        if (c.body_a in own) != (c.body_b in own): L.append((round(float(c.distance), 3), c.body_a.name.name, c.body_b.name.name, "buffer", float(m.get_buffer_zone_distance(body_a=c.body_a, body_b=c.body_b))))
    print(name, np.round([x, y, a], 3)); [print("   ", l) for l in sorted(L)[:7]]
