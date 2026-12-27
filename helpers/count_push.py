import sys,time,json
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.robots import RobotModel
s=int(sys.argv[1]); t=SlideOvenRack(seed=s,robot=RobotModel.PANDA_OMRON,physics=True); f=None; sim=[0]
b=time.time(); let=None
import experiments.robocasa_atomic_tasks.episode as M
o=M.RoboCasaEpisode.start_physical_simulation
def st(self,*a,**k):
    r=o(self,*a,**k); q=r.simulator.read_data_from_simulator
    def rd(): q(); sim[0]=float(r.simulator._mj_data.time)
    r.simulator.read_data_from_simulator=rd; return r
M.RoboCasaEpisode.start_physical_simulation=st
try: t.run()
except Exception as x: f=type(x).__name__+": "+" | ".join(str(x).splitlines())[:600]
j=t.episode.judge.pass_judgement(); r=t.rack(episode=t.episode).joint
print("RESULT "+json.dumps(dict(seed=s,push=not t.episode.environment.should_pull,success=j.accomplished,plan_error=f,rack_m=round(r.position,4),simulated_s=round(sim[0],1),wall_s=round(time.time()-b))),flush=True)
