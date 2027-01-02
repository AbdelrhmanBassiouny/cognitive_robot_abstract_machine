"""python own_body_ways.py SEED LAYOUT STYLE OUT.jsonl [PRESS.gz:LABEL ...] : for every way the model found, how far the arm goes into the robot's own base, and at which door angle first by 5 mm; the same for recorded physics runs.
Arm = links 1 to 7 and the hand; own body = base, its support, the foot of the arm."""
import glob, gzip, json, os, re, sys
import numpy as np
from trimesh.collision import CollisionManager
from coraplex.plans.executors import KinematicallySimulatedPlanExecutor
from coraplex.plans.underspecified import ActionTrial
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
seed, layout, style = map(int, sys.argv[1:4])
chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose(); w = ep.world
with ep.executed(chain.collision_avoidance, True):
    ep.let_physics_run()
    [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]; drive = ep.robot.root.parent_connection; z = drive.origin.to_np()[2, 3]
    copy = ActionTrial(executor=ep.create_executor(), trial_executor_type=KinematicallySimulatedPlanExecutor)._copy(); cd = copy.rebind_world_entities(obj=dj)
    joints = {c.name.name: c for c in w.connections if hasattr(c, "dof")}; arm = [next(c for n, c in joints.items() if n.startswith(p)) for p in ["mobilebase0_joint_torso_height"] + [f"robot0_joint{i}" for i in range(1, 8)]]
    def parts(own):
        side = lambda b: "own" if b.name.name.startswith("mobilebase0") else "foot" if b.name.name in ("robot0_link0",) else "arm"
        out = []
        for b in own:
            m = CollisionManager(); [m.add_object(str(i), s.mesh) for i, s in enumerate(b.collision)]; out.append((b, m, side(b)))
        return out
    def nearest(P):
        for b, m, _ in P:
            T = b.global_pose.to_np()
            for i, s in enumerate(b.collision): m.set_transform(str(i), T @ s.origin.to_np())
        best = (9, "", "")
        for a, ma, sa in P:
            if sa != "arm": continue
            for b, mb, sb in P:
                if sb == "arm" or sb == "foot" and a.name.name in ("robot0_link1", "robot0_link2") or sb == "own" and a.name.name == "robot0_link1": continue
                best = min(best, (float(ma.min_distance_other(mb)), a.name.name, b.name.name), key=lambda e: e[0])
        return best
    def report(name, rows):
        low = (9, "", "", 0, 0); first = None
        for k, door, d in rows:
            if d[0] < low[0]: low = (*d, k, door)
            if first is None and d[0] < -0.005: first = (k, round(door, 3))
        r = dict(seed=seed, way=name, least_mm=round(low[0] * 1000, 1), parts=low[1:3], at=(low[3], round(low[4], 3)), first_5mm_inside=first); print("WAY", json.dumps(r), flush=True); open(sys.argv[4], "a").write(json.dumps(r) + "\n")
    Pc, Pw = parts([copy.rebind_world_entities(obj=b) for b in ep.robot.bodies_with_collision]), parts(ep.robot.bodies_with_collision)
    with copy.reset_state_context():
        for f in sorted(glob.glob(f"{os.environ.get('WAYS_IN', '/opt/cram/runs/rival')}/way_{seed}_*.npz"), key=lambda f: int(f.split("way_")[1].split("_")[1])):
            S = np.load(f)["states"]; rows = []
            for k in range(0, len(S), 3): copy.state.positions[:] = S[k]; copy.notify_state_change(); rows.append((k, float(cd.position), nearest(Pc)))
            report(re.sub(r".*way_|\.npz", "", f), rows)
    with w.reset_state_context():
        for spec in sys.argv[5:]:
            path, label = spec.split(":"); R = [json.loads(l) for l in gzip.open(path, "rt").readlines()[1:]]; rows = []
            for r in R[::5]:
                if r["rack"] > 0.0 and r["t"] > 400: break
                dj.position = r["door"]
                for c, q in zip(arm, r["at"][:8]): c.position = q
                drive.origin = type(drive.origin).from_xyz_rpy(x=r["at"][10], y=r["at"][11], z=z, yaw=r["at"][12], reference_frame=w.root)
                rows.append((r["t"], r["door"], nearest(Pw)))
            report("physics " + label, rows)
            near = [(t, round(d, 2), round(n[0] * 1000, 1), n[1], n[2]) for t, d, n in rows if n[0] < 0.005]; print("  under 5 mm:", len(near), near[:3], near[-2:])
