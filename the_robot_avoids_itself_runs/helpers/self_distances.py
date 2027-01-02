"""How near the robot's own bodies, that RoboCasa's physics keeps apart, are: parked, and the least and most over random arm postures and lift heights."""
import runpy,io,contextlib,itertools,numpy as np,mujoco
with contextlib.redirect_stdout(io.StringIO()): G=runpy.run_path("/opt/cram/bin/self_pairs_physics.py")
r,w,phys,names=G["r"],G["w"],G["phys"],G["names"]
from trimesh.collision import CollisionManager
by={b.name.name:b for b in r.bodies_with_collision}; man={}
for n,b in by.items():
    m=CollisionManager(); [m.add_object(str(i),s.mesh) for i,s in enumerate(b.collision)]; man[n]=m
def dist(pairs):
    for n,b in by.items():
        T=b.global_pose.to_np(); [man[n].set_transform(str(i),T@s.origin.to_np()) for i,s in enumerate(b.collision)]
    return [man[a].min_distance_other(man[b])*1000 for a,b in pairs]
pairs=[(a,b) for a,b in itertools.combinations(names,2) if phys(a,b)=="checked"]; other=[(a,b) for a,b in itertools.combinations(names,2) if phys(a,b)!="checked" and frozenset((a,b)) in G["ours"]]
P=pairs+other; C=[c for c in w.connections if hasattr(c,"dof") and c.dof.has_position_limits()]
print([(c.name.name,round(float(c.dof.limits.lower.position),3),round(float(c.dof.limits.upper.position),3)) for c in C])
for part in (r,):
    pass
states=[s for p in w.semantic_annotations if hasattr(p,"joint_states") for s in p.joint_states]; print([getattr(s,"name",s) for s in states][:12])
rng=np.random.default_rng(0); now=dist(P); S=[]
for s in states:
    try: s.apply_to_world(w)
    except Exception as e: pass
parked=dist(P)
for k in range(400):
    for c in C: c.position=rng.uniform(float(c.dof.limits.lower.position),float(c.dof.limits.upper.position))
    S.append(dist(P))
S=np.array(S)
for i,p in enumerate(P):
    if S[:,i].max()<150 or now[i]<50 or parked[i]<50 or i>=len(pairs): print("physics lets touch" if i>=len(pairs) else "kept apart",p,"zero",round(now[i]),"states",round(parked[i]),"random least/median/most",*np.percentile(S[:,i],[0,50,100]).round())
