import sys
import experiments.robocasa_atomic_tasks.oven_chain
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robots import RobotModel
for seed in map(int,sys.argv[1:]):
    e=OvenKitchen(robot=RobotModel.PANDA_OMRON,seed=seed,start=OvenState(rack_share=0.0)).compose(); a=SlideOvenRack().rack_pull(episode=e)
    print(seed,[round(float(v),3) for v in (a.stand.x,a.stand.y,a.stand.yaw)], flush=True)
