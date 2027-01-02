import mujoco
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron, PandaOmronDescription as D
r=PandaOmron.from_description(); D._remove_base_motion=staticmethod(lambda d:None); m=mujoco.MjModel.from_xml_string(D().document())
cm=r._world.collision_manager; cm.update_collision_matrix(); ours={frozenset((c.body_a.name.name,c.body_b.name.name)) for c in cm.collision_matrix.collision_checks}
for g in (.5,2,10,1000):
    m.geom_margin[:]=g; d=mujoco.MjData(m); mujoco.mj_forward(m,d); s={frozenset(m.body(m.geom_bodyid[k]).name for k in c.geom) for c in d.contact}
    print(g,len(s),d.ncon,d.narena,d.warning.number, "ours only",[sorted(x) for x in ours-s][:60] if g>2 else "", "sim only",[sorted(x) for x in s-ours] if g>2 else "")
import collections; print(len(ours)); print({m.body(m.geom_bodyid[g]).name:(int(m.geom_type[g]),int(m.geom_contype[g]),int(m.geom_conaffinity[g]),int(m.geom_group[g])) for g in range(m.ngeom) if m.geom_contype[g]})
import numpy as np
for g in range(m.ngeom):
    if m.geom_contype[g] and "support" in m.body(m.geom_bodyid[g]).name: print(m.body(m.geom_bodyid[g]).name,m.geom(g).name,m.geom_type[g],m.geom_size[g],m.geom_rbound[g],m.geom_gap[g],m.geom_aabb[g], m.geom_dataid[g],d.geom_xpos[g])
def n(a,b,mar,q=None):
    m.geom_margin[:]=mar; e=mujoco.MjData(m)
    if q is not None: e.qpos[:]=q
    mujoco.mj_forward(m,e); return sum({m.body(m.geom_bodyid[k]).name for k in c.geom}=={a,b} for c in e.contact)
for mar in (.1,.2,.3,.5,.7,1,2): print(mar,n("mobilebase0_support","robot0_link3",mar),n("mobilebase0_support","robot0_link2",mar),n("mobilebase0_wheeled_base","robot0_link3",mar))
print(mujoco.__version__)
print("=====")
import collections
m.geom_margin[:]=2; e=mujoco.MjData(m); mujoco.mj_forward(m,e); print(collections.Counter(tuple(sorted((int(m.geom_type[c.geom[0]]),int(m.geom_type[c.geom[1]])))) for c in e.contact))
S=[g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name=="mobilebase0_support" and m.geom_contype[g]]; L=[g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name=="robot0_link3" and m.geom_contype[g]]
f=np.zeros(6); print("dist",mujoco.mj_geomDistance(m,e,S[0],L[0],10,f),f,"size",m.geom_size[S[0]],"n body contacts w support",[ (m.geom(c.geom[0]).name,m.geom(c.geom[1]).name) for c in e.contact if set(c.geom)&set(S)][:5])
for bit in ("mjDSBL_MIDPHASE","mjDSBL_NATIVECCD","mjDSBL_FILTERPARENT"):
    m.opt.disableflags=int(getattr(mujoco.mjtDisableBit,bit)); e=mujoco.MjData(m); mujoco.mj_forward(m,e); print(bit,e.ncon,sum(bool(set(c.geom)&set(S)) for c in e.contact))
m.opt.disableflags=0
for t in (.01,.05,.1,.2): 
    m.geom_margin[:]=0; e=mujoco.MjData(m); e.joint("robot0_joint2").qpos[:]=1.7; e.joint("robot0_joint4").qpos[:]=-t*5-1; mujoco.mj_forward(m,e); print(t,[(m.geom(c.geom[0]).name,m.geom(c.geom[1]).name,round(c.dist,3)) for c in e.contact])
