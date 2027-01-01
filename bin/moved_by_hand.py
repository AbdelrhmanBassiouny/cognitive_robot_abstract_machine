"""The whole chain, but the base is set back by hand to where it stood at the start before the rack is pulled.

python moved_by_hand.py REPORT ...the arguments of run_oven_chain.py    (changes the loaded code, no file; a test of a cause, no repair)
"""
import runpy
from datetime import timedelta
from experiments.robocasa_atomic_tasks import oven_chain
from experiments.robocasa_atomic_tasks.oven import PullOvenRackOut

original_posture = oven_chain.OvenChain.current_posture
original_ask = oven_chain.OvenChain.ask_for
start = {}


def base_joints(chain):
    simulation = chain.episode.simulation
    model = simulation.simulator._mj_model
    body = model.body(simulation.synchronizer.element_names.element_name(entity=chain.episode.robot.root))
    joints = [model.joint(body.jntadr[0] + i) for i in range(body.jntnum[0])]
    assert len(joints) == 3, [j.name for j in joints]
    return joints


def current_posture(self):
    data = self.episode.simulation.simulator._mj_data
    start.update({j.name: float(data.qpos[j.qposadr[0]]) for j in base_joints(self)})
    return original_posture(self)


def ask_for(self, *, job):
    original_ask(self, job=job)
    if isinstance(job, PullOvenRackOut) and len(self.reports) == 1 and not start.get("moved"):
        start["moved"] = True
        simulator = self.episode.simulation.simulator
        print("base before", self.episode.robot.root.global_pose.to_np()[:3, 3])
        for joint in base_joints(self):
            simulator._mj_data.qpos[joint.qposadr[0]] = start[joint.name]
            simulator._mj_data.qvel[joint.dofadr[0]] = 0.0
        self.episode.let_physics_run(timedelta(seconds=0.5))
        print("base after", self.episode.robot.root.global_pose.to_np()[:3, 3])


oven_chain.OvenChain.current_posture = current_posture
oven_chain.OvenChain.ask_for = ask_for
runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py", run_name="__main__")
