"""python -I probe.py REPORT FROM TO STEP : per moment the rack, torso, where the grasp is (world), the hand's tilt below the horizontal, controller against physics, and the step"""
import sys,json,math
sys.path.insert(0,'/opt/cram/old/rack_stays_in/helpers')
from count import plain
f=sys.argv[1];a,b,st=map(float,sys.argv[2:5])
t=plain(json.load(open(f)))["jobs"][-1]["trace"]
rows=[json.loads(l) for l in open(f.replace(".json",".probe"))];sh=-9;last=None
for i,r in enumerate(rows):
    s=r["time"]-rows[0]["time"];step=(r["step"] or ["-"])
    step=step[0] if step else "-"
    if a<=s<=b and (s-sh>=st or step!=last):
        sh=s;last=step
        c=" ".join(y.replace("oven_main_group_","").replace("gripper0_right_","g:").replace("robot0_","").replace("finger_joint","f") for y in sorted(t["touches"][i]))
        def d(m): return [round(x[3],3) for x in m], [round(x[2],2) for x in m]
        bp,bz=d(r["believed"]);pp,pz=d(r["physical"])
        tl=lambda z:round(math.degrees(math.asin(max(-1,min(1,-z[2])))))
        print("%5.1f r%.3f tor%.2f b%.2f,%.2f tool %s phys %s tilt %d/%d az%s| %s | %s"%(s,t["rack_positions"][i],t["torso_positions"][i],*t["base_positions"][i],bp,pp,tl(bz),tl(pz),pz[:2],step[:28],c[:95]))
