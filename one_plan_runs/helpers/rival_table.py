import sys,json,collections,glob
for f in sorted(glob.glob("/opt/cram/runs/rival/run_*.log")):
    rows=[json.loads(l[6:]) for l in open(f) if l.startswith("TRIED")]; ok=[r for r in rows if r["ok"]]
    c=collections.Counter(); hmax={}
    for r in rows:
        h=tuple(r["hold"][:3]); hmax[h]=max(hmax.get(h,0),r["door"])
        w=str(r["why"]); stage="door" if "hinge goal" in w else "rack" if "PullTheOvenRack" in w else "touch" if "Violated" in w else "reach" if "CartesianPose/" in w and r["door"]<.1 else "back out" if "Straight" in w else w[:60]
        if not r["ok"]: c[stage]+=1
    print(f[-16:-4],"tried",len(rows),"found",len(ok),"first",ok[0]["number"] if ok else None,"full",rows and rows[0]["door_full"],dict(c)); print("   ",{str(k):v for k,v in hmax.items()})
    for r in ok: print("    WAY",r["number"],r["stand"],r["hold"][:3],r["rack_stand"],r["distances"]["nearest"][:3],r["distances"]["rack_out"])
