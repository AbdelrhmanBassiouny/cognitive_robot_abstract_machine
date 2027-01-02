import sys,json
import numpy as np
D=json.load(open(sys.argv[1])); P=D["physics"]; lo,hi=float(sys.argv[2]),float(sys.argv[3])
g=next(r for r in P if r["door"]>0.01); 
for r in P:
    if lo<=r["t"]<=hi:
        a=np.linalg.inv(np.array(g["hand"]))@np.array(r["hand"]); R=np.array(r["tool"])[:3,:3]
        f=[(x[0][-12:],x[1][-12:],round(x[2]),np.round(R.T@np.array(x[3:6])).tolist()) for x in r["press"]]
        print(r["t"],r["door"],"slip",np.round(a[:3,3]*1000,1).tolist(),"deg",round(float(np.degrees(np.arccos(np.clip((np.trace(a[:3,:3])-1)/2,-1,1)))),1),"F",np.round(r["fingers"],4).tolist(),"lag",np.round(np.array(r["command"][1:])-r["joints"][1:],3).tolist(),"m",[round(v) for v in r["motor"][:8]],"bm",[round(v) for v in r["motor"][10:]],"j2",r["joints"][2],"base",np.round(r["base"],3).tolist(),f)
