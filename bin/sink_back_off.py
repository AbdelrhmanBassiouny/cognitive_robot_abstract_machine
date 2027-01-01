"""One of RoboCasa's sink tasks through run_task.py, also writing where each fixed way back began and, where a plan failed, how far the
base got and what stands round the robot.

python sink_back_off.py ...the arguments of run_task.py    (changes the loaded code, no file)
"""
import runpy, sys, re
source = open("/opt/cram/bin/food_back_off.py").read()
exec(source[source.index("import os"):source.index("def run(")])
began = {}
original_goal = BackOffAction.create_goal


def create_goal(self):
    began.update(pose=self.robot.root.global_pose.to_np().copy(), distance=self.distance)
    print("WAY BACK asked", self.distance, "base", began["pose"][:3, 3].round(3), flush=True)
    return original_goal(self)


def run(self, steps):
    began.clear()
    outcome = original_run(self, steps)
    if began:
        before, after = began["pose"], self.robot.root.global_pose.to_np()
        went = float(-(after[:3, 3] - before[:3, 3]) @ before[:3, 0])
        print("WAY BACK went", round(went, 3), "of", began["distance"], "plan succeeded", outcome.succeeded, "failure", " | ".join(str(outcome.failure).splitlines())[:400], "near after", near(self, reach=0.15), flush=True)
    return outcome


BackOffAction.create_goal = create_goal
from experiments.robocasa_atomic_tasks import sink_actions
if os.environ.get("SKIP_LOOK"):  # leave the basin with the plain LeaveTheSinkAction, which does not look for room
    sink_actions.LiftTheHandOutOfTheSinkAction.raise_unless_the_preconditions_hold = lambda self: None
if os.environ.get("BACK"):  # back off less than the fixed distance
    original_init = BackOffAction.__init__
    def init(self, *, distance, **others):
        original_init(self, distance=min(distance, float(os.environ["BACK"])) if isinstance(distance, float) else distance, **others)
    BackOffAction.__init__ = init
episode_module.RoboCasaEpisode.run = run
import types
no_database = types.ModuleType("experiments.robocasa_atomic_tasks.task_run_database")
no_database.TaskRunDatabase = None  # no run is stored, and the generated database classes are not built here
sys.modules[no_database.__name__] = no_database
runpy.run_path("experiments/scripts/robocasa_atomic_tasks/run_task.py", run_name="__main__")
