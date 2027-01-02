import sys
import experiments.robocasa_atomic_tasks.oven_chain
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robots import RobotModel
import numpy as np
for seed in map(int,sys.argv[1:]):
    k=OvenKitchen(robot=RobotModel.PANDA_OMRON,seed=seed,start=OvenState(rack_share=0.0)); e=k.compose(); t=SlideOvenRack()
    rack=t.rack(episode=e); b=rack.body.global_pose.to_np()@rack.front_bar().origin.to_np(); s=e.start_pose.to_np() if hasattr(e,'start_pose') else e.stands.start_pose.to_np()
    d=rack.pull_direction(); yaw=np.arctan2(s[1,0],s[0,0]); here=e.robot.root.global_pose.to_np()
    left=np.array([-s[1,0],s[0,0]])
    def rel(p): v=np.array(p[:2])-b[:2,3]; return "front %.3f left %.3f"%(v@d[:2], v@(-left) if False else v@left)
    print(seed,'bar',b[:3,3].round(3),'scale',rack.front_bar().scale, 'pull dir',d.round(2)); print('  start  ',rel(here[:3,3]),'yaw',round(float(np.arctan2(here[1,0],here[0,0])),2))
    a=t.rack_pull(episode=e)
    print('  pull stand',rel([float(a.stand.x),float(a.stand.y)]),'yaw',round(float(a.stand.yaw),2))
    for p in e.stands.stands_facing(b[:3,3]): q=p.to_np() if hasattr(p,'to_np') else None; print('    cand',rel(q[:3,3] if q.ndim==2 else q), )
