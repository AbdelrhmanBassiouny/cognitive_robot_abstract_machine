"""footage.py NAME push|chain SEED PARK(0/1): replay and record; writes NAME.mp4 and NAME.json (timeline)"""
import sys, os, json, numpy as np
from pathlib import Path
import experiments.robocasa_atomic_tasks.recording as REC
import experiments.robocasa_atomic_tasks.episode as M
from experiments.robocasa_atomic_tasks.oven import SlideOvenRack
from experiments.robocasa_atomic_tasks.oven_chain import OvenChain, OvenJob
from experiments.robocasa_atomic_tasks.robots import RobotModel
name,kind,seed,park=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4]=="1"
out=Path("/tmp/claude-0/s/032849110193/scratchpad/footage"); H={"sim":None}; TL=[]; EV=[]
o=M.RoboCasaEpisode.start_physical_simulation
def st(self,*a,**k): r=o(self,*a,**k); H["sim"]=r.simulator; H["ep"]=self; return r
M.RoboCasaEpisode.start_physical_simulation=st
def now(): return float(H["sim"]._mj_data.time) if H["sim"] is not None and H["sim"]._mj_data is not None else 0.0
old=REC.PoseRecorder.on_state_change
def rec(self,**k):
    t=now()
    if self.poses and t-TL[-1][0]<0.04: return
    n=len(self.poses); old(self,**k)
    if len(self.poses)>n:
        q=[]
        for j in ("rack0","door","knob_temp"):
            c=[c for c in self._world.connections if c.name.name=="oven_main_group_%s_joint"%j]; q.append(round(float(c[0].position),4) if c else None)
        T=self.poses[-1]; q+= [round(float(x),3) for x in (*T[-1][:2,3],*T[-2][:3,3])]
        TL.append([round(t,3),*q])
REC.PoseRecorder.on_state_change=rec
init=REC.RobotViewVideo.__init__
def vi(self,*a,**k): init(self,*a,**{**k,"width":960,"height":720}); H["video"]=self
VIEW={"c":None}
fp=REC.RobotViewVideo.frame_poses; gp=REC.RobotViewVideo.gaze_points
def frame_poses(self):
    P=fp(self)
    if os.environ.get("TUNE") and VIEW["c"]: P=P[np.linspace(0,len(P)-1,6).astype(int)]
    if VIEW["c"]: P=P.copy(); P[:,-3,:3,3]=VIEW["c"][0]
    return P
def gaze_points(self,poses,**k):
    return np.tile(np.array(VIEW["c"][1],float),(len(poses),1)) if VIEW["c"] else gp(self,poses,**k)
REC.RobotViewVideo.frame_poses=frame_poses; REC.RobotViewVideo.gaze_points=gaze_points
VIEWS=json.loads(os.environ.get("VIEWS","{}"))
REC.RobotViewVideo.__init__=vi
if os.environ.get("STAND_Y"):
    from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
    from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as HT
    rp=SlideOvenRack.rack_push
    def rack_push(self,*,episode):
        a=rp(self,episode=episode); b=a.rack.body.global_pose.to_np()@a.rack.front_bar().origin.to_np(); y=float(os.environ["STAND_Y"])
        T=min(episode.stands.stands_facing(b[:3,3]),key=lambda s:np.linalg.norm(s.to_np()[:2,3]-[0.65,y])).to_np(); T[0,3],T[1,3]=0.65,y
        a.stand=Pose2Dimensional.from_pose(pose=HT(T,reference_frame=episode.world.root).pose); return a
    SlideOvenRack.rack_push=rack_push
class Chain(OvenChain):
    def judge_job(self,*,job):
        r=super().judge_job(job=job); EV.append([round(now(),2),type(job).__name__,bool(r.accomplished)]); print("EV",EV[-1],flush=True); return r
v=out/f"{name}.mp4"
if kind=="push": t=SlideOvenRack(seed=seed,robot=RobotModel.PANDA_OMRON,physics=True,video=v)
else: t=Chain(chain=list(OvenJob),seed=seed,robot=RobotModel.PANDA_OMRON,parks_the_arm_between_jobs=park,video=v)
err=None; ok=None
if VIEWS: REC.RobotViewVideo.render=lambda self,path,**k: True
rr=REC.RobotViewVideo.render_in_this_process
try: ok=t.run()
except Exception as x: err=type(x).__name__+": "+str(x)[:400]
end=None
if kind=="push": end={"rack in":bool(t.episode.judge.pass_judgement().accomplished)}; rep=None
else:
    r=t.create_report(); end=r.accomplished_at_the_end
    rep=[dict(job=j.job.value,done=bool(j.accomplished),plan_failure=j.plan_failure,damages=[str(d) for d in j.damages],sim=float(j.simulated_seconds),moved={k:float(x) for k,x in j.moved_joints.items()}) for j in t.reports]
(out/f"{name}.json").write_text(json.dumps(dict(name=name,seed=seed,park=park,error=err,events=EV,end=end,reports=rep,timeline=TL)))
import multiprocessing
for w,c in VIEWS.items():
    VIEW["c"]=c; H["video"].field_of_view=c[2] if c else 75.0
    H["video"].stop(); pr=multiprocessing.get_context("fork").Process(target=rr,args=(H["video"],out/f"{name}_{w}.mp4")); pr.start(); pr.join(1500); print("VIEW",w,pr.exitcode,flush=True)
print("DONE",name,err,end,len(TL),v.exists(),flush=True)
