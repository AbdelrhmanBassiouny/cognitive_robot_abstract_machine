import json,sys
for f in sys.argv[1:]:
    d=json.load(open(f))
    for s in d["steps"]:
        if s["step"]!="SetGripperAction": continue
        S=s["samples"]; n=max(1,len(S)//12)
        print(f,s.get("error"),[(x[0],round(x[1]*1000,1),round(x[2]*1000,1),round(x[8],3)) for x in S[::n]], S[-1][:3], s["touches"]); break
