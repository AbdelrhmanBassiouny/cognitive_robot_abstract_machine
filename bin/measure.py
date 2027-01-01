"""Run one script with every BackOffAction measured, in the code before and after the repair alike.

OUT=report.json BASE_SCRIPT=script.py [SKIP_LOOK=1] python measure.py ...the arguments of that script
Changes the loaded code, no file. For every way back in the physics (not in the trial copies): asked, went, how it ended, the
hardest press of the robot on anything meanwhile, and what is near afterwards; and the hardest press of the base over the whole run.
A press is the normal force between two bodies, summed over their contacts and averaged over 5 steps of the physics.
"""
import json, os, runpy, sys, types
from collections import deque
import mujoco, numpy as np
from experiments.robocasa_atomic_tasks import episode as episode_module, sink_actions
from experiments.robocasa_atomic_tasks.physics_watch import PhysicsWatch
from experiments.robocasa_atomic_tasks.sink_actions import BackOffAction

ROBOT = ("robot0", "gripper0", "mobilebase0")
report = dict(arguments=sys.argv[1:], skip_look=bool(os.environ.get("SKIP_LOOK")), ways_back=[], base_press=dict(newtons=0.0, on=None), failures=[])
running = []


def save():
    json.dump(report, open(os.environ["OUT"], "w"), indent=1)


def near(model, data, reach=0.1, most=6):
    names = [model.body(model.geom_bodyid[g]).name for g in range(model.ngeom)]
    solid = [g for g in range(model.ngeom) if model.geom_contype[g] or model.geom_conaffinity[g]]
    robot = [g for g in solid if names[g].startswith(("mobilebase0", "robot0"))]
    others = [g for g in solid if not names[g].startswith(ROBOT) and "floor" not in names[g]]
    found = {}
    for a in robot:
        for b in others:
            if model.geom_rbound[b] > 0 and np.linalg.norm(data.geom_xpos[a] - data.geom_xpos[b]) - model.geom_rbound[a] - model.geom_rbound[b] > reach:
                continue
            distance = mujoco.mj_geomDistance(model, data, a, b, reach, None)
            key = (names[a], names[b])
            if distance < min(reach, found.get(key, reach)):
                found[key] = distance
    return [(round(d, 4), *k) for k, d in sorted(found.items(), key=lambda item: item[1])[:most]]


class Watch(PhysicsWatch):
    recent = deque(maxlen=5)

    def take_in_step(self, *, model, data):
        forces, force = {}, np.zeros(6)
        for c in range(data.ncon):
            contact = data.contact[c]
            if contact.efc_address < 0:
                continue
            a, b = (model.body(model.geom_bodyid[g]).name for g in contact.geom)
            if a.startswith(ROBOT) == b.startswith(ROBOT):
                continue
            mine, other = (a, b) if a.startswith(ROBOT) else (b, a)
            if "floor" in other:
                continue
            mujoco.mj_contactForce(model, data, c, force)
            forces[mine, other] = forces.get((mine, other), 0.0) + abs(float(force[0]))
        self.recent.append(forces)
        for pair in forces:
            newtons = sum(f.get(pair, 0.0) for f in self.recent) / 5
            if pair[0].startswith("mobilebase0") and newtons > report["base_press"]["newtons"]:
                report["base_press"] = dict(newtons=round(newtons, 3), on=pair[1], while_backing_off=bool(running))
            for _, way, _ in running:
                kind = "hand_press" if pair[0].startswith("gripper0") else "press"
                if newtons > way[kind]["newtons"]:
                    way[kind] = dict(newtons=round(newtons, 3), by=pair[0], on=pair[1])
        for entry in list(running):
            node, way, before = entry
            after = node.robot.root.global_pose.to_np()
            way["went"] = round(float(-(after[:3, 3] - before[:3, 3]) @ before[:3, 0]), 4)
            if node.life_cycle_state.is_terminal:
                end(entry, model, data)


def end(entry, model, data):
    node, way, _ = entry
    way.update(ended=node.life_cycle_state.name, near_after=near(model, data))
    running.remove(entry)
    print("WAY BACK", way, flush=True)
    save()


name = "create_steps" if "create_steps" in vars(BackOffAction) else "create_goal"
original_create = getattr(BackOffAction, name)
current = {}


def create(self):
    if current.get("world") is self.world:  # not a trial in a copy of the world
        way = dict(asked=self.distance, went=0.0, press=dict(newtons=0.0), hand_press=dict(newtons=0.0))
        report["ways_back"].append(way)
        running.append((self, way, self.robot.root.global_pose.to_np().copy()))
    return original_create(self)


setattr(BackOffAction, name, create)
original_run = episode_module.RoboCasaEpisode.run


def run(self, steps):
    if not self.physically_simulated:
        return original_run(self, steps)
    current["world"] = self.world
    with Watch(simulation=self.simulation).watching():
        outcome = original_run(self, steps)
    simulator = self.simulation.simulator
    for entry in list(running):
        end(entry, simulator._mj_model, simulator._mj_data)
    if not outcome.succeeded:
        report["failures"].append([type(outcome.failure).__name__, " | ".join(str(outcome.failure).splitlines())[:600]])
        print("PLAN FAILED", report["failures"][-1], flush=True)
    save()
    return outcome


episode_module.RoboCasaEpisode.run = run
if os.environ.get("SKIP_LOOK"):  # leave the basin without first looking for room behind the base
    sink_actions.LiftTheHandOutOfTheSinkAction.raise_unless_the_preconditions_hold = lambda self: None
no_database = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database")
no_database.TaskRunDatabase = None  # no run is stored, and the generated database classes are not built here
sys.modules[no_database.__name__] = no_database
save()
runpy.run_path(os.environ["BASE_SCRIPT"], run_name="__main__")
