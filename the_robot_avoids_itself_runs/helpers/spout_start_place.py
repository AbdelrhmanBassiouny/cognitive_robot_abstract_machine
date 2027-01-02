from experiments.robocasa_atomic_tasks.robots import RobotModel
from experiments.robocasa_atomic_tasks.sink import TurnSinkSpout
ep=TurnSinkSpout(robot=RobotModel("panda_omron")).compose()
e=ep.environment
import numpy as np
print("FIX", np.round(e.init_robot_base_pos_anchor if hasattr(e,'init_robot_base_pos_anchor') else [0],4), np.round(getattr(e,'init_robot_base_pos',[0]),4))
m=e.sim.model; 
print("SIM", [ (m.body_id2name(i), np.round(e.sim.data.body_xpos[i],3).tolist()) for i in range(m.nbody) if 'base' in m.body_id2name(i) and 'robot0' in m.body_id2name(i) or 'mobilebase' in m.body_id2name(i)][:4])
print("SINK", [(n,np.round(f.pos,3).tolist()) for n,f in e.fixtures.items() if 'sink' in n])
print('BASE', np.round(ep.robot.root.global_pose.to_np()[:3,3],3).tolist())
