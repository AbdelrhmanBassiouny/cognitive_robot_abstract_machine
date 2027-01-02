"""python3 -I part.py SIDE.json : physics and model next to each other at the same door angle."""
import sys,json
import numpy as np
D=json.load(open(sys.argv[1])); P=D["physics"]; M=D["model"]
T=lambda r:np.array(r["hand"]); 
def first(R):  # the grip: the hand as it is when the door starts to move
    return next(i for i,r in enumerate(R) if r["door"]>0.01)
def line(r,g):
    a=np.linalg.inv(T(g))@T(r); ang=np.degrees(np.arccos(np.clip((np.trace(a[:3,:3])-1)/2,-1,1)))
    # shift of the hand in its own frame at the grip, mm: x approach, y closing?, z along
    axis=np.array([a[2,1]-a[1,2],a[0,2]-a[2,0],a[1,0]-a[0,1]]); axis=axis/(np.linalg.norm(axis)+1e-9)*ang
    return np.round(a[:3,3]*1000,1).tolist(),np.round(axis,1).tolist()
gp=P[first(P)]; gm=M[first(M)] if M else None
print("grip in handle frame: physics",np.round(T(gp)[:3,3],3),"model",gm and np.round(T(gm)[:3,3],3)); 
if M: 
    a=np.linalg.inv(T(gm))@T(gp); print(" difference of grips mm",np.round(a[:3,3]*1000,1),"deg",round(float(np.degrees(np.arccos((np.trace(a[:3,:3])-1)/2))),2))
print("approach axes: hand x,y,z in world at the grip", np.round(np.array(gp["tool"])[:3,:3].T,2).tolist())
for x in (0,.02,.1,.2,.3,.4,.5,.6,.65,.7,.75,.78,.8,.85,.9,.95,1.0,1.045):
    i=next((i for i,r in enumerate(P) if r["door"]>=x and i>=first(P)-3),None); j=next((j for j,r in enumerate(M) if r["door"]>=x and j>=first(M)-2),None) if M else None
    if i is not None: r=P[i]; print("P",x,"t",r["t"],"hand",*line(r,gp),"base",np.round(r["base"],3).tolist(),"j",np.round(r["joints"],2).tolist(),"lag",np.round(np.array(r["command"])-r["joints"],2).tolist(),"m",[round(v) for v in r["motor"][:10]],"f",np.round(r["fingers"],3).tolist())
    if j is not None: r=M[j]; print("M",x,"k",j,"hand",*line(r,gm),"base",np.round(r["base"],3).tolist(),"j",np.round(r["joints"],2).tolist())
