import sys
import experiments.robocasa_atomic_tasks.oven_chain
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen, OvenState
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_rack import PullTheOvenRackOutAction as P
from experiments.robocasa_atomic_tasks.robots import RobotModel
import numpy as np
for seed in map(int,sys.argv[1:]):
    e=OvenKitchen(robot=RobotModel.PANDA_OMRON,seed=seed,start=OvenState(rack_share=0.0)).compose(); print(seed,'start',e.robot.root.global_pose.to_np()[:2,3])
    e.stands.candidates.number=200; [t]=e.robot.mobile_base.torso.active_connections; t.position=P.torso_height
    for n,x in (('left',.631),('right',1.069)):
        end=np.array([x,-.668,.8]); rows=[]
        for p in e.stands.stands_facing(end):
            q=p.to_np(); q=q[:3,3] if q.ndim==2 else q[:3]
            rows.append((round(float(np.hypot(*(q[:2]-end[:2]))),3),n,q[:2].round(3).tolist()))
        for r in sorted(rows)[:7]: print('  ',r)
        print('  ',len(rows),'max x',max(r[2][0] for r in rows))
