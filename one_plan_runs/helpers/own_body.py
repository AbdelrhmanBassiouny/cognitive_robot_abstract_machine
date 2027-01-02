"""python own_body.py SEED LAYOUT STYLE SIDE.json T0 T1 : distances between parts of the robot itself, and of arm to kitchen, at the recorded postures of physics, and of the model at the same door angles."""
import json, sys, itertools
import numpy as np
from trimesh.collision import CollisionManager
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
seed, layout, style = map(int, sys.argv[1:4]); D = json.load(open(sys.argv[4])); lo, hi = float(sys.argv[5]), float(sys.argv[6])
chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose(); w = ep.world
with ep.executed(chain.collision_avoidance, True):
    ep.let_physics_run()
    [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]; drive = ep.robot.root.parent_connection; z = drive.origin.to_np()[2, 3]
    joints = {c.name.name: c for c in w.connections if hasattr(c, "dof")}; arm = [next(c for n, c in joints.items() if n.startswith(p)) for p in ["mobilebase0_joint_torso_height"] + [f"robot0_joint{i}" for i in range(1, 8)]]
    own = list(ep.robot.bodies_with_collision)
    near = lambda a, b: a.parent_connection and (a.parent_connection.parent is b or b.parent_connection and b.parent_connection.parent is a)
    man = {}
    for b in own + [x for x in w.bodies_with_collision if x not in set(own)]:
        m = CollisionManager(); [m.add_object(str(i), s.mesh) for i, s in enumerate(b.collision)]; man[b] = m
    def place(r):
        dj.position = r["door"]
        for c, q in zip(arm, r["joints"]): c.position = q
        b = r["base"]; drive.origin = type(drive.origin).from_xyz_rpy(x=b[0], y=b[1], z=z, yaw=b[2], reference_frame=w.root)
    def look(r, kitchen=True):
        place(r)
        for b, m in man.items():
            T = b.global_pose.to_np()
            for i, s in enumerate(b.collision): m.set_transform(str(i), T @ s.origin.to_np())
        res = []
        for a, b in itertools.combinations(own, 2):
            if near(a, b) or "gripper" in a.name.name and "gripper" in b.name.name: continue
            res.append((round(man[a].min_distance_other(man[b]) * 1000, 1), a.name.name, b.name.name))
        out = sorted(res)[:6]; res = []
        for a in own:
            if "gripper" in a.name.name or "wheel" in a.name.name: continue
            for b, m in man.items():
                if b in set(own) or "floor" in b.name.name: continue
                res.append((round(man[a].min_distance_other(m) * 1000, 1), a.name.name, b.name.name))
        return out, sorted(res)[:4]
    with w.reset_state_context():
        P = [r for r in D["physics"] if lo <= r["t"] <= hi]
        start = D["physics"][0]; print("START", *look(start))
        for r in P: print("PHYSICS", r["t"], r["door"], *look(r), flush=True)
        for x in (.3, .6, .7, .75, .78, .8, .85, .9, 1.0, 1.04):
            r = next((r for r in D["model"] if r["door"] >= x), None)
            if r: print("MODEL", r["t"], round(r["door"], 3), *look(r), flush=True)
