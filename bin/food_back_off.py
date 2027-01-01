"""The chain of moved_by_hand.py, also writing what stands round the robot before and after each fixed way back,
and, with CARRY_ON=1, going on with the next step where the way back stopped early (the repair's rule: what room there is is enough).

python food_back_off.py REPORT ...the arguments of run_oven_chain.py    (changes the loaded code, no file)
"""
import os, runpy, sys
import mujoco, numpy as np
from experiments.robocasa_atomic_tasks import episode as episode_module
from experiments.robocasa_atomic_tasks.sink_actions import BackOffAction

original_run = episode_module.RoboCasaEpisode.run


def near(episode, reach=0.25, most=8):
    model, data = episode.simulation.simulator._mj_model, episode.simulation.simulator._mj_data
    names = [model.body(model.geom_bodyid[g]).name for g in range(model.ngeom)]
    solid = [g for g in range(model.ngeom) if model.geom_contype[g] or model.geom_conaffinity[g]]
    robot = [g for g in solid if names[g].startswith(("robot0", "gripper0", "mobilebase0"))]
    others = [g for g in solid if g not in set(robot) and "floor" not in names[g]]
    found = {}
    for a in robot:
        for b in others:
            if np.linalg.norm(data.geom_xpos[a] - data.geom_xpos[b]) - model.geom_rbound[a] - model.geom_rbound[b] > reach and model.geom_rbound[b] > 0:
                continue
            distance = mujoco.mj_geomDistance(model, data, a, b, reach, None)
            key = (names[a], names[b])
            if distance < min(reach, found.get(key, reach)):
                found[key] = distance
    return [(round(d, 3), *k) for k, d in sorted(found.items(), key=lambda item: item[1])[:most]]


# %% the fixed moves away from the oven inside other plans
from experiments.robocasa_atomic_tasks.oven_rack import BackAwayFromTheOvenAction
began = {}
original_steps = BackAwayFromTheOvenAction.create_steps


def create_steps(self):
    began.setdefault("asked", []).append((type(self).__name__, self.distance))
    began.setdefault("bases", []).append(self.robot.root.global_pose.to_np().copy())
    return original_steps(self)


BackAwayFromTheOvenAction.create_steps = create_steps


def run(self, steps):
    steps = list(steps)
    if not (len(steps) == 1 and isinstance(steps[0], BackOffAction)):
        began.clear()
        outcome = original_run(self, steps)
        if began and not outcome.succeeded:
            print("PLAN FAILED", " | ".join(str(outcome.failure).splitlines())[:900], flush=True)
        if began:
            after = self.robot.root.global_pose.to_np()
            went = [round(float(np.linalg.norm(after[:3, 3] - p[:3, 3])), 3) for p in began["bases"]]
            print("RETREATS began", began["asked"], "base went since", went, "succeeded", outcome.succeeded, "near after", near(self), flush=True)
        return outcome
    before = self.robot.root.global_pose.to_np().copy()
    print("WAY BACK asked", steps[0].distance, "base", before[:3, 3].round(3), "backwards is", (-before[:3, 0]).round(2), "near before", near(self), flush=True)
    outcome = original_run(self, steps)
    after = self.robot.root.global_pose.to_np()
    went = float(-(after[:3, 3] - before[:3, 3]) @ before[:3, 0])
    print("WAY BACK went", round(went, 3), "succeeded", outcome.succeeded, "near after", near(self), flush=True)
    if not outcome.succeeded and os.environ.get("CARRY_ON"):
        return original_run(self, [episode_module_hold(self)])
    return outcome


def episode_module_hold(episode):
    from experiments.robocasa_atomic_tasks.skills import RaiseTheToolAction
    print("CARRYING ON after", "the way back stopped early", flush=True)
    return RaiseTheToolAction(arm=episode.arm, height=0.01, hold_base=True)


episode_module.RoboCasaEpisode.run = run
runpy.run_path(os.environ.get("BASE_SCRIPT", "/opt/cram/bin/moved_by_hand.py"), run_name="__main__")
