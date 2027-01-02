"""python side_by_side.py SEED LAYOUT STYLE OUT.json PRESS.gz [WAY.npz] : the hand on the handle, the base and the joints along the recorded movements of physics and model.
The hand's place is the tool frame in the frame of the handle, in mm, and its turn since the grip, in degrees. Nothing is simulated."""
import gzip, json, sys
import numpy as np
from coraplex.plans.executors import KinematicallySimulatedPlanExecutor
from coraplex.plans.underspecified import ActionTrial
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel

seed, layout, style = map(int, sys.argv[1:4])
chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose(); w = ep.world
with ep.executed(chain.collision_avoidance, True):
    ep.let_physics_run()
    [door] = CloseOven().doors(ep); [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]
    copy = ActionTrial(executor=ep.create_executor(), trial_executor_type=KinematicallySimulatedPlanExecutor)._copy()
    joints = {c.name.name: c for c in w.connections if hasattr(c, "raw_dof") or hasattr(c, "dof")}
    arm_joints = [next(c for n, c in joints.items() if n.startswith(p)) for p in ["mobilebase0_joint_torso_height"] + [f"robot0_joint{i}" for i in range(1, 8)]]
    print({c.name.name: (c.dof.limits.lower.position, c.dof.limits.upper.position) for c in arm_joints}, {c.name.name: (c.dof.limits.lower.position, c.dof.limits.upper.position) for c in [dj]})
    drive = ep.robot.root.parent_connection; z = drive.origin.to_np()[2, 3]; tool = ep.arm.end_effector.tool_frame; handle = door.handle.root

    def rows(w, tool, handle, robot_root, each):
        out = []
        for t, put, extra in each:
            put(); h = np.linalg.inv(handle.global_pose.to_np()) @ tool.global_pose.to_np(); b = robot_root.global_pose.to_np()
            out.append(dict(t=t, hand=h.tolist(), base=[b[0, 3], b[1, 3], float(np.arctan2(b[1, 0], b[0, 0]))], tool=tool.global_pose.to_np().tolist(), handle=handle.global_pose.to_np().tolist(), **extra()))
        return out

    with gzip.open(sys.argv[5], "rt") as f: motors = json.loads(next(f))["motors"]; press = [json.loads(l) for l in f]
    def put_physics(r):
        def put():
            dj.position = r["door"]
            for c, q in zip(arm_joints, r["at"][:8]): c.position = q
            drive.origin = type(drive.origin).from_xyz_rpy(x=r["at"][10], y=r["at"][11], z=z, yaw=r["at"][12], reference_frame=w.root)
        return put
    with w.reset_state_context():
        physics = rows(w, tool, handle, ep.robot.root, [(r["t"], put_physics(r), lambda r=r: dict(door=r["door"], joints=r["at"][:8], command=r["ctrl"][:8], motor=r["motor"], fingers=r["at"][8:10], press=r["press"], seen_tool=r["tool"])) for r in press[::2]])
    model = None
    if len(sys.argv) > 6:
        states = np.load(sys.argv[6])["states"]; cd, cj = copy.rebind_world_entities(obj=dj), [copy.rebind_world_entities(obj=c) for c in arm_joints]
        def put_model(s):
            def put(): copy.state.positions[:] = s; copy.notify_state_change()
            return put
        with copy.reset_state_context():
            model = rows(copy, copy.rebind_world_entities(obj=tool), copy.rebind_world_entities(obj=handle), copy.rebind_world_entities(obj=ep.robot.root), [(k, put_model(s), lambda: dict(door=float(cd.position), joints=[float(c.position) for c in cj])) for k, s in enumerate(states)])
    json.dump(dict(motors=motors, physics=physics, model=model), open(sys.argv[4], "w"))
