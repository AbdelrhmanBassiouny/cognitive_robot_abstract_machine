"""python3 -I fail_look.py SEED [SECONDS] : the last steps before the run ended, where the base and hand were, and what was pressed."""
import gzip, json, sys
d = "/opt/cram/runs/kitchens/count/seed_%s" % sys.argv[1]; back = float(sys.argv[2]) if len(sys.argv) > 2 else 8
E = [json.loads(l) for l in gzip.open(d + ".events.gz", "rt")]; P = [json.loads(l) for l in gzip.open(d + ".press.gz", "rt")]
head, P = P[0], P[1:]; end = P[-1]["t"]; last = None
print("motors", head["motors"]); print("end", end, "jobs", [(e["t"], e["job"]) for e in E if "job" in e][:12])
noise = ("Collision", "Sequence", "StillProg", "/")
for e in E:
    if "steps" in e:
        s = [x for x in e["steps"] if not any(n in x for n in noise)]
        if s != last: print("step", e["t"], s[:6]); last = s
k = 0
for p in P:
    if p["t"] < end - back: continue
    k += 1
    if k % 25 == 1: print(p["t"], "tool", p["tool"], "door", p["door"], "rack", p["rack"], "torso", p["at"][0], "arm", [round(a, 2) for a in p["at"][1:8]], "fingers", p["at"][8:10], "press", [(a[-18:], b[-22:], n) for a, b, n, *_ in p["press"] if n > 3])
