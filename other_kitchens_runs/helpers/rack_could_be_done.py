"""The rack version of could_be_done.py (SHARE is the way out in metres, door as it stood). python rack_could_be_done.py SEED LAYOUT STYLE T SHARE RETREAT OUT : from the model alone, no physics. Takes the grip the hand had at second T of a run,
moves the door to SHARE of its travel (and the hand RETREAT metres back out of the handle), and looks for base places, torso heights and arm angles that reach it
without touching anything."""
import gzip, json, sys
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.robots import RobotModel

seed, layout, style = map(int, sys.argv[1:4]); T, share, retreat = map(float, sys.argv[4:7])
chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style)
ep = chain.compose(); w = ep.world; robot = ep.robot
P = [json.loads(l) for l in gzip.open(f"/opt/cram/runs/kitchens/count/seed_{seed}.press.gz", "rt")]; names = [n[:-6] for n in P[0]["motors"]]
row = min(P[1:], key=lambda p: abs(p["t"] - T)); at = row["at"]
conn = {c.name.name: c for c in w.connections}
joints = [conn[n] if n in conn else next(c for k, c in conn.items() if k.endswith(n)) for n in names[:10]]
drive = robot.root.parent_connection; z0 = drive.origin.to_np()[2, 3]
from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as H


def put(base, torso, arm):
    drive.origin = H.from_xyz_rpy(x=base[0], y=base[1], z=z0, yaw=base[2], reference_frame=w.root)
    joints[0].position = float(torso)
    for j, q in zip(joints[1:8], arm): j.position = float(q)


[door] = CloseOven().doors(ep); [hinge] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]
dj = next(c for c in w.connections if c.name.name.endswith("rack0_joint") and "oven" in c.name.name); rack = dj.child; tool = ep.arm.end_effector.tool_frame
for j, q in zip(joints[8:10], (0.04, -0.04)): j.position = q
hand = lambda: tool.global_pose.to_np()
put(at[10:13], at[0], at[1:8]); hinge.position = row["door"]; dj.position = row["rack"]
print("check: tool in the record", row["tool"], "in the model", np.round(hand()[:3, 3], 4))
handle_T_tool = np.linalg.inv(rack.global_pose.to_np()) @ hand()
lo, hi = dj.dof.limits.lower.position, dj.dof.limits.upper.position
dj.position = share
goal = rack.global_pose.to_np() @ handle_T_tool
approach = max((goal[:3, i] * s for i in range(3) for s in (1, -1)), key=lambda v: v @ (rack.global_pose.to_np()[:3, 3] * 0 + hinge.parent.global_pose.to_np()[:3, 1]))
goal[:3, 3] -= retreat * approach
GRIP = float(sys.argv[8]) if len(sys.argv) > 8 else 0.0  # the whole hand turned about the handle bar, upwards, in degrees
limits = np.array([[j.dof.limits.lower.position, j.dof.limits.upper.position] for j in joints[:8]]).T
handle_at = rack.global_pose.to_np()[:3, 3]; into = hinge.parent.global_pose.to_np()[:2, 1] * [1, 1]; into = into / np.linalg.norm(into)
if share > 0: into = hinge.parent.global_pose.to_np()[:2, 1]; into = into / np.linalg.norm(into)
yaw0 = np.arctan2(into[1], into[0]); right = np.array([into[1], -into[0]])
centre = rack.collision.bounding_box_collection_in_frame(reference_frame=w.root).bounding_box().to_array_bounds(); mid = ((centre.lower + centre.upper) / 2)[:2]
if GRIP:
    bar = np.array([*((centre.lower + centre.upper) / 2)]); axis = np.array([*right, 0.0]); up = Rot.from_rotvec(-np.radians(GRIP) * axis).as_matrix()
    if (up @ -approach)[2] < (up.T @ -approach)[2]: up = up.T  # the hand comes to the bar from higher up
    goal[:3, :3] = up @ goal[:3, :3]; goal[:3, 3] = bar + up @ (goal[:3, 3] - bar)
# the arm's own frames, once, for a fast reach
put((0, 0, 0), 0, np.zeros(7)); frames, body = [], tool; root = robot.root
fixed = []
chain_bodies = []
b = tool
while b is not root: chain_bodies.append(b); b = b.parent_connection.parent
chain_bodies.reverse(); base_T = root.global_pose.to_np()
steps = []
for b in chain_bodies:
    c = b.parent_connection; A = np.linalg.inv(c.parent.global_pose.to_np()) @ b.global_pose.to_np()
    if c in joints[:8]:
        k = joints.index(c); c.position = 0.5; B = np.linalg.inv(c.parent.global_pose.to_np()) @ b.global_pose.to_np(); c.position = 0.0
        D = np.linalg.inv(A) @ B; r = Rot.from_matrix(D[:3, :3]).as_rotvec() / 0.5; t = D[:3, 3] / 0.5
        steps.append((A, k, r, t if np.linalg.norm(r) < 1e-6 else None))
    else: steps.append((A, None, None, None))


def reach(base, q):
    M = np.eye(4); M[:3, :3] = Rot.from_euler("z", base[2]).as_matrix(); M[:3, 3] = (base[0], base[1], z0)
    for A, k, r, t in steps:
        M = M @ A
        if k is None: continue
        D = np.eye(4)
        if t is None: D[:3, :3] = Rot.from_rotvec(r * q[k]).as_matrix()
        else: D[:3, 3] = t * q[k]
        M = M @ D
    return M


put(at[10:13], at[0], at[1:8]); print("check: own reach against the model", np.abs(reach(at[10:13], [at[0], *at[1:8]]) - hand()).max().round(5))
own = set(robot.bodies_with_collision); gripper = set(ep.arm.end_effector.bodies_with_collision); okay = {rack}
fore = ep.arm.end_effector.root.parent_connection.parent; gripper |= {fore, fore.parent_connection.parent}
w.collision_manager.update_collision_matrix()
def near():
    import numpy as np
    return [(b.robot_body.name.name, b.other.name.name) for b in ep.clearance.bodies_too_close()]
for s in (41, 43, 46, 50):
    q = min(P[1:], key=lambda p: abs(p["t"] - s)); put(q["at"][10:13], q["at"][0], q["at"][1:8]); dj.position = q["rack"]
    L = []
    for c in w.collision_manager.compute_collisions().contacts:
        m = [x in own for x in (c.body_a, c.body_b)]
        if any(m): L.append((round(float(c.distance), 3), c.body_a.name.name, c.body_b.name.name, round(float(w.collision_manager.get_violated_distance(body_a=c.body_a, body_b=c.body_b)), 3), round(float(w.collision_manager.get_buffer_zone_distance(body_a=c.body_a, body_b=c.body_b)), 3)))
    print("at", s); [print("   ", l) for l in sorted(L)[:12]]


def touching():
    dj.position = share
    bad = [(b.robot_body.name.name, b.other.name.name) for b in ep.clearance.bodies_too_close() if not (b.robot_body in gripper and b.other in okay | {door.root})]
    return bad


import collections; blockers = collections.Counter()
rng = np.random.default_rng(0); reached = clear = 0; best = []; tried = 0
for sideways in (-0.9, -0.45, 0, 0.45, 0.9):
    for back in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9):
        for turn in (-0.8, 0.1, 0.9):
            xy = mid - back * into + sideways * right; base = (xy[0], xy[1], yaw0 + turn); tried += 1
            put(base, 0, at[1:8])
            for start in range(4):
                q0 = np.clip([0.05, *at[1:8]], *limits) if start == 0 else rng.uniform(*limits)
                f = lambda q: (lambda M: np.concatenate([(M[:3, 3] - goal[:3, 3]) * 5, Rot.from_matrix(M[:3, :3].T @ goal[:3, :3]).as_rotvec()]))(reach(base, q))
                s = least_squares(f, np.clip(q0, limits[0] + 1e-3, limits[1] - 1e-3), bounds=limits, max_nfev=60)
                if np.linalg.norm(s.fun) > 0.01: continue
                reached += 1; put(base, s.x[0], s.x[1:]); bad = touching(); blockers.update(bad)
                if not bad: clear += 1; best.append((sideways, back, turn, [round(float(v), 2) for v in s.x])); break
rec = dict(hand_comes_along=np.round((up @ approach) if GRIP else approach, 2).tolist(), seed=seed, layout=layout, style=style, t=T, share=share, retreat=retreat, grip_turned=GRIP, goal=np.round(goal[:3, 3], 3).tolist(), places=tried, reached=reached, clear=clear, examples=best[:8], blockers=[(a, b, n) for (a, b), n in blockers.most_common(4)], the_used_stand=[b for b in best if b[:3] == (-0.45, 0.6, 0.1)])
print(json.dumps(rec)); open(sys.argv[7], "a").write(json.dumps(rec) + "\n")
