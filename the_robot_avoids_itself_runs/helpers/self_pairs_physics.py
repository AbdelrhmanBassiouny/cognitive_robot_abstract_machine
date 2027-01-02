"""What RoboCasa's own description of the robot lets touch, and how near the robot's bodies are in its parked posture."""
import mujoco, itertools, sys
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron, PandaOmronDescription
x=PandaOmronDescription().document(); m=mujoco.MjModel.from_xml_string(x); d=mujoco.MjData(m)
print("nexclude",m.nexclude,[(m.body(s>>16).name,m.body(s&0xffff).name) for s in m.exclude_signature],"npair",m.npair)
B={}
for g in range(m.ngeom):
    if m.geom_contype[g] or m.geom_conaffinity[g]: B.setdefault(m.body(m.geom_bodyid[g]).name,[]).append((g,int(m.geom_contype[g]),int(m.geom_conaffinity[g])))
print({k:len(v) for k,v in B.items()})
r=PandaOmron.from_description(); w=r._world
print("weld roots",{b:m.body(m.body_weldid[m.body(b).id]).name for b in B})
def phys(a,b):
    A,C=m.body(a).id,m.body(b).id; wa,wb=m.body_weldid[A],m.body_weldid[C]
    if wa==wb: return "welded together"
    pa,pb=m.body_weldid[m.body_parentid[wa]],m.body_weldid[m.body_parentid[wb]]
    if (pa==wb or pb==wa) and wa and wb: return "parent and child"
    if ((min(A,C)<<16)+max(A,C)) in set(map(int,m.exclude_signature)): return "excluded"
    if not any((g1[1]&g2[2]) or (g2[1]&g1[2]) for g1 in B[a] for g2 in B[b]): return "masks"
    return "checked"
from semantic_digital_twin.collision_checking.collision_rules import AvoidSelfCollisions
from semantic_digital_twin.collision_checking.collision_matrix import CollisionMatrix
mg=w.collision_manager; A=AvoidSelfCollisions(robot=r); A.update(world=w); M=CollisionMatrix(); A.apply_to_collision_matrix(collision_matrix=M)
for q in mg.ignore_collision_rules: q.update(world=w); q.apply_to_collision_matrix(collision_matrix=M)
ours={frozenset((c.body_a.name.name,c.body_b.name.name)) for c in M.collision_checks}
names=[b.name.name for b in r.bodies_with_collision]; print("no geometry in physics",[n for n in names if n not in B],"only there",[n for n in B if n not in names])
import collections; T=collections.Counter(); L=[]
for a,b in itertools.combinations(names,2):
    o=frozenset((a,b)) in ours; p=phys(a,b) if a in B and b in B else "?"; T[o,p]+=1
    if o!=(p=="checked"): L.append((a,b,"ours" if o else "not ours",p))
print(T); [print(l) for l in L]
