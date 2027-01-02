"""The distance between link 5 and link 7, and link 5 and the hand, as joint 6 turns through its whole range (least over joint 7)."""
import numpy as np
from trimesh.collision import CollisionManager
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
r=PandaOmron.from_description(); w=r._world; b={x.name.name:x for x in r.bodies_with_collision}; c={x.name.name:x for x in w.connections}
M={}
for n in ("robot0_link5","robot0_link7","gripper0_right_right_gripper"):
    M[n]=CollisionManager(); [M[n].add_object(str(i),s.mesh) for i,s in enumerate(b[n].collision)]
def d(o):
    for n in M:
        T=b[n].global_pose.to_np(); [M[n].set_transform(str(i),T@s.origin.to_np()) for i,s in enumerate(b[n].collision)]
    return M["robot0_link5"].min_distance_other(M[o])*1000
for q in np.linspace(-.018,3.752,16):
    c["robot0_joint6"].position=q; A=[];B=[]
    for s in np.linspace(-2.89,2.89,13): c["robot0_joint7"].position=s; A.append(d("robot0_link7")); B.append(d("gripper0_right_right_gripper"))
    print(round(q,2),"link7 %.1f..%.1f"%(min(A),max(A)),"hand %.1f..%.1f"%(min(B),max(B)))
