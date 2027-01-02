import sys
from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.sink import TurnSinkSpout, SinkActions
import coraplex; print("coraplex", coraplex.__path__)
ep=TurnSinkSpout(robot=RobotModel("panda_omron")).compose()
d=ep.__dict__
env=[v for v in d.values() if hasattr(v,"layout_id")]
print("KITCHEN",[(e.layout_id,e.style_id,getattr(e,"seed",None)) for e in env], list(d))
with ep.executed(physics=True):
    s=SinkActions(episode=ep)
    print("IN", s.hand_is_in_the_basin, ep.robot.root.global_pose.to_np()[:3,3] if hasattr(ep,'robot') and hasattr(ep.robot,'root') else '')
