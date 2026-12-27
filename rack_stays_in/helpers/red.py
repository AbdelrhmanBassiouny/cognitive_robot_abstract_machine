"""The unrepaired push, told to stop 20 cm short: does the plan end in silence?"""
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen
from experiments.robocasa_atomic_tasks.oven_rack_push import PushStage
from experiments.robocasa_atomic_tasks.robots import RobotModel
k = OvenKitchen(robot=RobotModel.PANDA_OMRON, seed=101, physics=True)
push = SlideOvenRack().rack_push(episode=k.compose())
push.stages = [PushStage(tilt=push.stages[0].tilt, way_left=0.2)]
with k.episode.executed(k.collision_avoidance, k.physics):
    o = k.episode.run([push])
    push.rack.take_the_simulated_position()
print("RED succeeded:", o.succeeded, "rack at", push.rack.joint.position)
