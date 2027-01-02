"""python one_plan.py SEED LAYOUT STYLE OUT LIMIT SECONDS [SHARE] : tries "door open" and "rack out" as one plan in the model only, with the repository's ActionTrial as it is.
A way is a stand for the door, a hold of its handle and a stand for the rack. The present way goes first, the others in a shuffled order that repeats.
The smallest distance is measured afterwards on the recorded movement, from outside; there the rack follows the hand, which it does not in the trial."""
import itertools, json, logging, math, os, random, sys, time
from dataclasses import dataclass
import numpy as np
from trimesh.collision import CollisionManager
from cramph.composites import Deferred
from coraplex.robot_plans.actions.base import SequentialAction
from coraplex.plans.executors import KinematicallySimulatedPlanExecutor
from coraplex.plans.underspecified import ActionTrial, SubtreeRebuild
from experiments.robocasa_atomic_tasks.doors import CloseOven
from experiments.robocasa_atomic_tasks.let_down_doors import HandleApproach, LetTheDoorDownByItsHandleAction, StandBeforeTheHandle
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.grasps import KitchenGrasps
from experiments.robocasa_atomic_tasks.oven_rack import PullTheOvenRackOutAction
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.skills import OpenByTheHandleAction
from experiments.robocasa_atomic_tasks.stands import BodyBounds
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.callbacks.callback import StateChangeCallback



@dataclass(eq=False, repr=False, kw_only=True)
class DoorThenRackAction(SequentialAction):
    """Lets the door down and then pulls the rack out, as one action."""

    door: LetTheDoorDownByItsHandleAction
    rack: PullTheOvenRackOutAction

    def create_steps(self):
        return [self.door, self.rack]


@dataclass(eq=False)
class Movement(StateChangeCallback):
    """Every state the trial's copy went through."""

    def __post_init__(self):
        super().__post_init__(); self.states = []

    def on_state_change(self, **_): self.states.append(self._world.state.positions.copy())


class Reasons(logging.Handler):
    said = []
    def emit(self, r):
        if "failed its trial" in (m := r.getMessage()): self.said.append(m)


def ways_of(ep, door, handle, rack, dj, rj, full):
    """The stands for the door where the robot, its arm folded, keeps clear with the door shut; the holds; the stands for the rack, clear with the door down and the rack out."""
    world, drive = ep.world, ep.robot.root.parent_connection; z = drive.origin.to_np()[2, 3]
    with world.reset_state_context():
        doors = []
        for side, back, turn in itertools.product((-0.9, -0.6, -0.45, -0.3, 0, 0.3, 0.6, 0.9), (0.45, 0.6, 0.75, 0.9), (-0.9, -0.4, 0.1, 0.5, 0.9)):
            on_floor = StandBeforeTheHandle(sideways=side, distance=back, turn=turn).stand_before(handle=handle)
            drive.origin = type(drive.origin).from_xyz_rpy(x=on_floor.position[0], y=on_floor.position[1], z=z, yaw=on_floor.heading, reference_frame=world.root)
            if ep.clearance.keeps_clear(): doors.append(((side, back, turn), on_floor.to_pose(world=world)))
    with world.reset_state_context():
        dj.position = full
        [torso] = ep.robot.mobile_base.torso.active_connections; torso.position = PullTheOvenRackOutAction.torso_height
        now = PullOvenRackOut().rack_pull(episode=ep).stand
        across = np.array([-rack.pull_direction()[1], rack.pull_direction()[0], 0.0]); way = BodyBounds(world).of_body(rack.body).extent_along(direction=across)
        racks = []
        for point in rack.grasp_points(corner_inset=PullTheOvenRackOutAction.corner_inset):
            for s in ep.stands._visit_stands_facing(point=point):
                if ep.robot.mobile_base.bounding_box.to_array_bounds().extent_along(direction=across).intersection_with(other=way).is_empty(): racks.append(Pose2Dimensional.from_pose(pose=s))
    return doors, racks, now


def holds_of(handle):
    """The handle's own four holds, and its front hold turned 30, 45 and 60 degrees; and the front hold."""
    holds = handle.grasp_candidates(); front = HandleApproach.FROM_THE_FRONT.closest_grasp(handle=handle)
    for degrees in (30, 45, 60):  # the front hold turned about the bar, so that the hand comes from higher up
        g = front.world_T_grasp.to_np(); turned = {}
        for sign in (1, -1):
            a = sign * math.radians(degrees); axis = g[:3, 2]; K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
            R = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K; turned[(R @ g[:3, 0])[2]] = (R @ g[:3, 0], R @ g[:3, 1])
        approach, closing = turned[min(turned)]
        holds.append(KitchenGrasps.grasp_at(graspable=handle, position=g[:3, 3], approach=approach, closing=closing))
    return holds, front


def shapes(bodies): return [(b, s.mesh, s.origin.to_np()) for b in bodies for s in b.collision]


def smallest(world, ep_robot, arm, states, dj, rj, handle_body, rack_direction, grasp_z):
    """The smallest distance of each part of the robot to each other body over the recorded states, the rack following the hand from where it holds the bar."""
    hand = set(arm.end_effector.bodies_with_collision); end = arm.end_effector.root.parent_connection.parent; wrist = {end, end.parent_connection.parent}
    own = ep_robot.bodies_with_collision; part = lambda b: "hand" if b in hand else "wrist" if b in wrist else "base" if b is ep_robot.mobile_base.root else "arm and torso"
    others = [b for b in world.bodies_with_collision if b not in set(own) and "floor" not in b.name.name.lower()]
    robot_root = ep_robot.root; near_others = None
    managers = {}
    for p in ("hand", "wrist", "arm and torso", "base"):
        m = CollisionManager(); items = shapes([b for b in own if part(b) == p])
        for i, (b, mesh, o) in enumerate(items): m.add_object(f"{b.name.name}#{i}", mesh, o)
        managers[p] = (m, items)
    tool = arm.end_effector.tool_frame; fingers = list(arm.end_effector.finger_connections)
    rest = {}
    for b in others:
        m = CollisionManager(); items = shapes([b])
        for i, (_, mesh, o) in enumerate(items): m.add_object(f"{b.name.name}#{i}", mesh, o)
        rest[b] = (m, items)
    found = {}; bar_at = None; out = 0.0; before = None; held = None
    top = rj.dof.limits.upper.position
    for k, state in enumerate(states):
        world.state.positions[:] = state; rj.position = 0.0; world.notify_state_change()
        t = tool.global_pose.to_np()[:3, 3]; width = sum(abs(f.position) for f in fingers)
        if held is None and grasp_z is not None:
            gap = np.linalg.norm(t - grasp_z(t))
            if k > 0 and dj_open(dj) and gap < 0.03 and width < 0.06: held = t.copy()
        if held is not None: out = max(out, min(top, float((t - held) @ rack_direction))); rj.position = out; world.notify_state_change()
        if before is not None and np.abs(state - before).max() < 0.01 and k != len(states) - 1: continue
        before = state
        for p, (m, items) in managers.items():
            for i, (b, _, o) in enumerate(items): m.set_transform(f"{b.name.name}#{i}", b.global_pose.to_np() @ o)
        centre = robot_root.global_pose.to_np()[:3, 3]
        for b, (mo, items) in rest.items():
            box = b.global_pose.to_np()
            for i, (_, _, o) in enumerate(items): mo.set_transform(f"{b.name.name}#{i}", box @ o)
            for p, (m, _) in managers.items():
                if b is handle_body and p == "hand" or b is rj.child and p == "hand": continue
                key = (p, b.name.name); d = m.min_distance_other(mo)
                if d < found.get(key, (9, 0, 0))[0]: found[key] = (d, k, round(dj.position, 2), round(out, 3))
    return dict(nearest=[(p, b, round(float(d), 4), dict(state=k, door=dd, rack=r)) for (p, b), (d, k, dd, r) in sorted(found.items(), key=lambda e: e[1][0])[:6]], states=len(states), rack_held=held is not None, rack_out=round(out, 3), rack_way=round(top, 3))


def brief(m):
    m = m.split("failed its trial: ")[-1]
    return m[:500] if "Motion did not finish" not in m else "did not finish, failed: " + ", ".join(p.strip() for p in m.split(", ") if "FAILED" in p and "Sequence#0" not in p and "DoorThen" not in p)[:500] + " | " + m.split("\n", 1)[-1][:300]


dj_open = lambda dj: abs(dj.position) > 0.5

if __name__ == "__main__":
    seed, layout, style = map(int, sys.argv[1:4]); limit, seconds = int(sys.argv[5]), float(sys.argv[6])
    handler = Reasons(); logging.getLogger("coraplex.plans.underspecified").addHandler(handler); logging.getLogger("coraplex.plans.underspecified").setLevel(logging.INFO)
    chain = OvenChain(chain=list(OvenJob), seed=seed, robot=RobotModel.PANDA_OMRON, layout=layout, style=style); ep = chain.compose(); w = ep.world
    with ep.executed(chain.collision_avoidance, True):
        ep.let_physics_run()
        [door] = CloseOven().doors(ep); [dj] = [ep.joints.connection(n) for n in CloseOven().joint_names(ep)]
        [rj] = [ep.joints.connection(n) for n in PullOvenRackOut().joint_names(ep)]; rack = PullOvenRackOut().rack(episode=ep); handle = door.handle; full = ep.joints.world_position_at_share(dj.name.name, 1.0)
        goal = None if len(sys.argv) < 8 or sys.argv[7] == 'look' else float(ep.joints.world_position_at_share(dj.name.name, float(sys.argv[7])))
        door_stands, rack_stands, rack_now = ways_of(ep, door, handle, rack, dj, rj, full if goal is None else goal)
        holds, front = holds_of(handle)
        frame = np.linalg.inv(door.root.global_pose.to_np())
        describe = lambda g: np.round((frame @ g.world_T_grasp.to_np())[:3, 0], 1).tolist() + np.round((frame @ g.world_T_grasp.to_np())[:3, 1], 1).tolist()
        now = StandBeforeTheHandle.left_of_the_handle
        rack_stands = sorted(rack_stands, key=lambda s: math.hypot(float(s.x) - float(rack_now.x), float(s.y) - float(rack_now.y)))[:6]
        ways = list(itertools.product(door_stands, holds, rack_stands)); random.Random(42).shuffle(ways)
        ways.insert(0, ((((now.sideways, now.distance, now.turn)), now.stand_before(handle=handle).to_pose(world=w)), front, rack_now))
        print("WAYS", len(door_stands), "door stands", len(holds), "holds", len(rack_stands), "rack stands", [describe(h) for h in holds], flush=True)
        trial = ActionTrial(executor=ep.create_executor(), trial_executor_type=KinematicallySimulatedPlanExecutor)
        copy = trial._copy(); movement = Movement(_world=copy)
        base = ep.robot.root; began = time.time(); tried = []; found = []
        for number, ((stand, stand_pose), hold, rack_stand) in enumerate(ways[:limit]):
            if number < int(os.environ.get("FIRST", 0)): continue  # goes on where an earlier run was stopped
            if time.time() - began > seconds: break
            from coraplex.robot_plans.actions.core.navigation import NavigateAction
            action = DoorThenRackAction(
                door=LetTheDoorDownByItsHandleAction(navigate=NavigateAction(planar_goal_pose=stand_pose), pull=OpenByTheHandleAction(grasp_candidate=hold, arm=ep.arm, release_clearance=0.12, opened_joint_position=goal)),
                rack=PullTheOvenRackOutAction(arm=ep.arm, rack=rack, stand=rack_stand, pulls=1))
            movement.states = []; handler.said.clear(); t0 = time.time()
            ok = trial.succeeds(rebuild=SubtreeRebuild(root=action, candidates={}))
            states = movement.states[:]; names = list(copy.state.keys()); column = names.index(dj.dof.id)
            opened = max((abs(float(s[column])) for s in states), default=0.0)
            furthest = states[max(range(len(states)), key=lambda i: abs(states[i][column]))] if states else None
            own = set(ep.robot.bodies); stuck = []
            for c in w.connections:
                if c.child in own and hasattr(c, "dof") and furthest is not None and "finger" not in c.name.name and c.dof.limits.upper.position is not None:
                    v = float(furthest[names.index(c.dof.id)])
                    if min(v - c.dof.limits.lower.position, c.dof.limits.upper.position - v) < 0.02: stuck.append((c.name.name, round(v, 3)))
            r = dict(at_limit=stuck, number=number, ok=ok, stand=stand, hold=describe(hold), rack_stand=[round(float(rack_stand.x), 3), round(float(rack_stand.y), 3), round(float(rack_stand.yaw if not callable(rack_stand.yaw) else 0), 2)] , door=round(opened, 3), door_full=round(float(full), 3), ticks=len(states), seconds=round(time.time() - t0, 1), why=None if ok else brief((handler.said or ["?"])[-1]))
            if ok or sys.argv[7:] == ['look']:
                if not ok: states = states[max(range(len(states)), key=lambda i: abs(states[i][column])):][:1]
                twin = copy; np.savez_compressed(f"{os.environ.get('WAYS_IN', '/opt/cram/runs/rival')}/way_{seed}_{number}_{sys.argv[7] if len(sys.argv) > 7 else 'full'}.npz", states=np.array(states, dtype=np.float32), names=[str(n) for n in names])
                twin_rack = twin.rebind_world_entities(obj=rack); twin_arm = twin.rebind_world_entities(obj=ep.arm); twin_robot = twin.rebind_world_entities(obj=ep.robot)
                points = rack.grasp_points(corner_inset=0.03)
                with twin.reset_state_context():
                    r["distances"] = smallest(twin, twin_robot, twin_arm, states, twin.rebind_world_entities(obj=dj), twin_rack.joint, twin.rebind_world_entities(obj=handle.root), rack.pull_direction(), lambda t: min(points, key=lambda p: np.linalg.norm(p - t)))
                found.append(r)
            tried.append(r); print("TRIED", json.dumps(r), flush=True)
            if len(found) >= 8: break
        rec = dict(door_goal=goal, seed=seed, layout=layout, style=style, door_stands=len(door_stands), holds=len(holds), rack_stands=len(rack_stands), ways=len(ways), tried=len(tried), found=len(found), seconds=round(time.time() - began), all=tried)
        open(sys.argv[4], "a").write(json.dumps(rec) + "\n"); print("DONE", {k: v for k, v in rec.items() if k != "all"})
