"""Replay food and rack only; how far in did the rack get, and where did it end? rackback.py SEED PARK"""
import sys, numpy as np
import experiments.robocasa_atomic_tasks.episode as M
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robots import RobotModel
seed,park=int(sys.argv[1]),sys.argv[2]=="1"
from physics_simulators.mujoco_simulator import MujocoSimulator as MS
H={}; TL=[]
o=M.RoboCasaEpisode.start_physical_simulation
def st(self,*a,**k): r=o(self,*a,**k); H["sim"]=r.simulator; H["ep"]=self; return r
M.RoboCasaEpisode.start_physical_simulation=st
sc=MS.step_callback
def step(self,*a,**k):
    r=sc(self,*a,**k); d=self._mj_data
    if not TL or d.time-TL[-1][0]>=0.04:
        TL.append((d.time,float(d.joint("oven_main_group_rack0_joint").qpos[0]),float(H["ep"].tool_position[2]) if len(TL)%5==0 else None))
    return r
MS.step_callback=step
c=OvenChain(chain=[OvenJob.FOOD_ONTO_THE_TRAY,OvenJob.RACK_IN],seed=seed,robot=RobotModel.PANDA_OMRON,parks_the_arm_between_jobs=park)
try: c.run()
except Exception as e: __import__("traceback").print_exc(); print("ERR",type(e).__name__)
x=np.abs(np.array([t[1] for t in TL])); t=np.array([t[0] for t in TL]); i=int(x.argmin())
print("RACK seed",seed,"park",park,"nearest to in %.3f m at %.1f s, end %.3f m at %.1f s"%(x[i],t[i],x[-1],t[-1]),"checks",[(j.job.value,j.accomplished) for j in c.reports])
k=[(round(float(a),1),round(float(b),3)) for a,b in zip(t,x)]; out=[k[0]]
for p in k:
    if abs(p[1]-out[-1][1])>0.01: out.append(p)
print("PATH",out)
