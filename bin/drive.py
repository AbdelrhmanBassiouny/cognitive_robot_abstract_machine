import json,sys
for f in sys.argv[1:]:
    d=json.load(open(f'/opt/cram/food/out/{f}.json'))
    for s in d["steps"]:
        if "Gripper" in s["step"] or "Width" in s["step"]:
            n=max(1,len(s["samples"])//14)
            print("##",f,d["done"],s["step"],s.get("width"),{k:(v["most"],v["steps"]) for k,v in s["touches"].items()})
            for x,y in list(zip(s["samples"],s.get("drive",[])))[::n]: print("   t",x[0],"| f1 pos %.3f set %.3f force %.2f | f2 pos %.3f set %.3f force %.2f"%(x[1]*1e3,y[0][0]*1e3,y[0][1],x[2]*1e3,y[1][0]*1e3,y[1][1]))
