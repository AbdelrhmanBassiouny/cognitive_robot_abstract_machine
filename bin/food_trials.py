"""Repeat the food job from one stored moment (door open, rack out), each time with one thing changed in the loaded code; no file is changed.

python food_trials.py FOLDER SEED VARIANT...     a variant is letters joined by +, "base" for none:
  A  the opening of the empty hand counts as done within 3 mm of its widest instead of 1 mm
  B  the fingers close to the food's width between the fingers instead of its overall width
  C  the check after lowering also accepts a touch that was seen while lowering
  D  the hand grasps across the narrowest side of the food instead of across its principal axis
  E  the opening sends each finger to its own open position instead of giving only the distance between the two
  F  the fingers slide without dry friction in the simulation (a test of the explanation, not a repair)
  G  the set point of each finger stays within 3.5 mm of where the finger is, which still gives the full 70 N
Each call does the door and the rack first (base set back by hand before the rack); all its variants then start from that same moment.
"""
import json, os, sys, time
from contextlib import contextmanager
import mujoco, numpy as np, trimesh, types
no_database = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database"); no_database.TaskRunDatabase = None
sys.modules[no_database.__name__] = no_database
from datetime import timedelta
from experiments.robocasa_atomic_tasks import counter_to_oven, episode as episode_module, oven_chain, skills
from experiments.robocasa_atomic_tasks.geometry import HorizontalFootprint
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.physics_watch import PhysicsWatch
from experiments.robocasa_atomic_tasks.pick_place import PickPlaceCounterToOven
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName as N
from experiments.robocasa_atomic_tasks.robots import RobotModel
from giskardpy.motion_statechart.tasks.gripper import MoveFingers, MoveFingersToJointState, MoveGripper
import logging; logging.basicConfig(level=logging.INFO, force=True)
folder, seed, variants = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
os.makedirs(folder, exist_ok=True)
log = {}

# %% watching
FINGERS = ["gripper0_right_finger_joint1", "gripper0_right_finger_joint2"]


class Watch(PhysicsWatch):
    last = -1.0
    step = None

    def take_in_step(self, *, model, data):
        if "fingers" not in log:
            log["fingers"] = [dict(joint=j, friction=float(model.dof_frictionloss[model.joint(j).dofadr[0]]), damping=float(model.dof_damping[model.joint(j).dofadr[0]]), armature=float(model.dof_armature[model.joint(j).dofadr[0]]), actuators=[dict(gain=model.actuator_gainprm[a][:3].tolist(), bias=model.actuator_biasprm[a][:3].tolist(), force=model.actuator_forcerange[a].tolist()) for a in range(model.nu) if model.actuator_trnid[a][0] == model.joint(j).id]) for j in FINGERS]
            print("FINGERS", log["fingers"], flush=True)
        for j in FINGERS:
            model.dof_frictionloss[model.joint(j).dofadr[0]] = 0.0 if "F" in on else log["fingers"][FINGERS.index(j)]["friction"]
        food, tray = log["food_name"], log["tray_name"]
        force, pairs = np.zeros(6), {}
        for c in range(data.ncon):
            names = [model.body(model.geom_bodyid[g]).name for g in data.contact[c].geom]
            if food not in names and not (tray in names and any(n.startswith("gripper0") for n in names)):
                continue
            mujoco.mj_contactForce(model, data, c, force)
            pairs[tuple(sorted(names))] = pairs.get(tuple(sorted(names)), 0.0) + abs(float(force[0]))
        s = self.step
        if s is None: return
        for p, f in pairs.items():
            k = " / ".join(p)
            e = s["touches"].setdefault(k, dict(first=round(data.time, 3), last=0, most=0.0, steps=0))
            e["last"] = round(data.time, 3); e["most"] = round(max(e["most"], f), 1); e["steps"] += 1
        if data.time - self.last >= 0.1:
            self.last = data.time
            s["samples"].append([round(data.time, 2), *[round(float(data.joint(j).qpos[0]), 5) for j in FINGERS], *[round(float(x), 4) for x in data.body(food).xpos], *[round(float(x), 4) for x in data.body("gripper0_right_right_gripper").xpos]])
            s.setdefault("drive", []).append([[round(float(data.ctrl[a]), 5), round(float(data.actuator_force[a]), 3), round(float(data.joint(j).qvel[0]), 5)] for j in FINGERS for a in range(model.nu) if model.actuator_trnid[a][0] == model.joint(j).id])


original_run = episode_module.RoboCasaEpisode.run


def scene(e):
    food, tray = log["food"], log["tray"]
    f, t = HorizontalFootprint.from_body(food), e.bounds.of_body(tray)
    b = e.bounds.of_body(food)
    tool = e.arm.end_effector.tool_frame.global_pose.to_np()
    return dict(food_middle=f.middle.round(4).tolist(), food_width=round(f.width, 4), food_length=round(f.length, 4), food_low_high=[round(float(b.lower[2]), 4), round(float(b.upper[2]), 4)], tray_lower=np.round(t.lower, 4).tolist(), tray_upper=np.round(t.upper, 4).tolist(), tool=tool[:3, 3].round(4).tolist(), opening=round(float(e.arm.end_effector.fingertips.separation), 5), torso=round(float(e.robot.mobile_base.torso.active_connections[0].position), 4) if e.robot.mobile_base.torso else None)


def run(self, steps):
    if "steps" not in log: return original_run(self, steps)
    s = dict(step=" ".join(type(x).__name__ for x in steps), before=scene(self), touches={}, samples=[])
    for name in ("width", "distance", "height", "squeeze"):
        for x in steps:
            if name in getattr(x, "__dict__", {}): s[name] = float(getattr(x, name))
    log["steps"].append(s); log["watch"].step = s
    outcome = original_run(self, steps)
    log["watch"].step = None
    s.update(after=scene(self), succeeded=outcome.succeeded, failure=None if outcome.failure is None else f"{type(outcome.failure).__name__}: {outcome.failure}"[:500])
    return outcome


episode_module.RoboCasaEpisode.run = run

# %% the changes
on = set()
original_task = MoveGripper.create_finger_task


def create_finger_task(self):
    if "A" in on and self.width > self.two_finger_gripper.separation_when_open - 0.001:
        self.threshold = 0.003
    return original_task(self)


MoveGripper.create_finger_task = create_finger_task
from semantic_digital_twin.adapters import multi_sim
holder = next(c for c in vars(multi_sim).values() if isinstance(c, type) and "_move_position_set_points" in vars(c))
move_set_points = holder._move_position_set_points


def _move_position_set_points(self, *, positions, previous_positions):
    move_set_points(self, positions=positions, previous_positions=previous_positions)
    if "G" not in on: return
    for actuator in self._world.actuators:
        [dof] = actuator.dofs
        if dof.id in self._position_set_points and any(j in str(dof.name) for j in FINGERS):
            at = float(positions[self._world.state._index[dof.id]]); log["bounded"] = True
            self._position_set_points[dof.id] = min(max(self._position_set_points[dof.id], at - 0.0035), at + 0.0035)


holder._move_position_set_points = _move_position_set_points
original_gripper_goal = MoveFingers.create_gripper_goal.__func__


def create_gripper_goal(cls, *, configuration, finger_stall_minimum_time=None, tolerate_finger_stall=False):
    if "E" in on:
        return MoveFingersToJointState(goal_state=configuration.joint_state, max_joint_velocity=configuration.finger_velocity, finger_stall_minimum_time=finger_stall_minimum_time, tolerate_finger_stall=tolerate_finger_stall)
    return original_gripper_goal(cls, configuration=configuration, finger_stall_minimum_time=finger_stall_minimum_time, tolerate_finger_stall=tolerate_finger_stall)


MoveFingers.create_gripper_goal = classmethod(create_gripper_goal)

seen = {}
touching_tick, check_tick = skills.BodiesTouch.on_tick, skills.TouchCheckAfterLowering.on_tick


def on_touching_tick(self):
    if self.is_touching(): seen["touch"] = True
    return touching_tick(self)


def on_check_tick(self):
    if seen.pop("touch", False):
        now = self.is_touching()
        log["steps"][-1]["touch_seen_then_gone"] = not now
        if "C" in on: return skills.ObservationStateValue.TRUE
    return check_tick(self)


skills.BodiesTouch.on_tick, skills.TouchCheckAfterLowering.on_tick = on_touching_tick, on_check_tick


def vertices_of(body):
    return trimesh.transformations.transform_points(body.collision.combined_mesh.vertices, body.global_pose.to_np())


class NarrowestFootprint(HorizontalFootprint):
    @classmethod
    def from_body(cls, body):
        f = HorizontalFootprint.from_body(body)
        if "D" not in on or body is not log["food"]: return f
        v = vertices_of(body); best = None
        for a in np.radians(np.arange(0, 180, 1.0)):
            d = np.array([np.cos(a), np.sin(a), 0.0]); w = np.ptp(v @ d)
            if best is None or w < best[0]: best = (w, d)
        w, d = best; l = np.cross(d, [0, 0, 1.0]); al, an = v @ l, v @ d
        m = (al.max() + al.min()) / 2 * l + (an.max() + an.min()) / 2 * d; m[2] = f.middle[2]
        return cls(middle=m, long_axis=l, narrow_axis=d, length=float(np.ptp(al)), width=float(w))


counter_to_oven.HorizontalFootprint = NarrowestFootprint
original_close = counter_to_oven.MoveFingersToWidthAction


def width_between_the_fingers(e):
    """The food's extent along the closing axis within the strip the finger pads sweep: 2.2 cm wide, from the fingertips 2 cm up."""
    gripper = e.arm.end_effector; tips = gripper.fingertips
    world = e.world
    a = world.transform(spatial_object=tips.finger_P_facing_point, target_frame=world.root).to_np()[:3]
    b = world.transform(spatial_object=tips.thumb_P_facing_point, target_frame=world.root).to_np()[:3]
    close = (b - a) / np.linalg.norm(b - a); middle = (a + b) / 2; along = np.cross(close, [0, 0, 1.0])
    mesh = log["food"].collision.combined_mesh.copy(); mesh.apply_transform(log["food"].global_pose.to_np())
    points = trimesh.sample.sample_surface(mesh, 200000, seed=0)[0] - middle
    points = points[(np.abs(points @ along) <= 0.011) & (np.abs(points[:, 2]) <= 0.01)]
    if len(points) == 0: return None, None
    along_close = points @ close
    return float(np.ptp(along_close)), [round(float(along_close.min()), 4), round(float(along_close.max()), 4)]


def close(*, two_finger_gripper, width, squeeze):
    local, sides = width_between_the_fingers(log["episode"])
    log["closing"] = dict(overall=round(width, 4), between_the_fingers=None if local is None else round(local, 4), sides=sides)
    print("CLOSING", log["closing"], flush=True)
    if "B" in on and local is not None: width = local
    return original_close(two_finger_gripper=two_finger_gripper, width=width, squeeze=squeeze)


counter_to_oven.MoveFingersToWidthAction = close


# %% the food job, repeated
def solve(self, episode):
    sim = episode.simulation
    e, names = episode, sim.synchronizer.element_names
    log.update(episode=e, food=e.object_body(N.OBJECT), tray=e.object_body(N.OVEN_TRAY))
    log.update(food_name=names.element_name(entity=log["food"]), tray_name=names.element_name(entity=log["tray"]))
    moment = sim.take_snapshot()
    for variant in variants:
        label, _, _ = variant.partition("@")
        on.clear(); on.update([] if label == "base" else label.split("+")); seen.clear()
        sim.restore_snapshot(snapshot=moment); log["steps"] = []; log.pop("closing", None)
        log["watch"] = Watch(simulation=sim); raised = None; since = time.time()
        with log["watch"].watching():
            try:
                outcome = counter_to_oven.MoveFromTheCounterOntoTheOvenTray(episode=e, graspable=e.graspable(N.OBJECT), plate=e.object_body(N.OBJECT_CONTAINER), tray=log["tray"], oven=e.fixture_body(e.environment.oven)).attempt()
                failure = None if outcome.failure is None else f"{type(outcome.failure).__name__}: {outcome.failure}"
            except Exception as error:
                failure = f"{type(error).__name__}: {error}"
            e.let_physics_run()
        done = chain.judge_job(job=self).accomplished
        r = dict(bounded=log.pop("bounded", False), fingers=log.get("fingers"), seed=seed, variant=variant, done=bool(done), failure=failure and failure[:500], failed_step=None if failure is None else len(log["steps"]), closing=log.get("closing"), steps=log.pop("steps"), end=scene(e), seconds=round(time.time() - since))
        json.dump(r, open(f"{folder}/{seed}_{variant}.json", "w"))
        print("TRIAL", seed, variant, "DONE" if done else "not done", "|", len(r["steps"]), r["steps"][-1]["step"], "|", (failure or "").replace("\n", " ")[:170], "|", r["closing"], flush=True)
    os._exit(0)


PickPlaceCounterToOven.solve = solve
original_posture, original_ask, original_prepare = OvenChain.current_posture, OvenChain.ask_for, OvenChain.prepare_the_robot
start = {}


def base_joints(self):
    sim = self.episode.simulation; model = sim.simulator._mj_model
    body = model.body(sim.synchronizer.element_names.element_name(entity=self.episode.robot.root))
    return [model.joint(body.jntadr[0] + i) for i in range(body.jntnum[0])]


def current_posture(self):
    data = self.episode.simulation.simulator._mj_data
    start.update({j.name: float(data.qpos[j.qposadr[0]]) for j in base_joints(self)})
    return original_posture(self)


def ask_for(self, *, job):
    original_ask(self, job=job)
    if isinstance(job, PullOvenRackOut) and len(self.reports) == 1 and not start.get("moved"):
        start["moved"] = True
        data = self.episode.simulation.simulator._mj_data
        for j in base_joints(self): data.qpos[j.qposadr[0]] = start[j.name]; data.qvel[j.dofadr[0]] = 0.0
        self.episode.let_physics_run(timedelta(seconds=0.5))


OvenChain.current_posture, OvenChain.ask_for = current_posture, ask_for
chain = OvenChain(chain=[OvenJob("door open"), OvenJob("rack out"), OvenJob("food onto the tray")], returns_to_the_start_posture_between_jobs=True, seed=seed, robot=RobotModel.PANDA_OMRON)
chain.run()
