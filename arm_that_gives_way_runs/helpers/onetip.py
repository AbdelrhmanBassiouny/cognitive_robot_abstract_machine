"""python3 -I onetip.py ROOT : at the hardest fingertip press of each door run: its contact forces added up as numbers, and as vectors; the squeeze between both fingers; the door angle and how long above 300 N."""
import sys, gzip, json
from pathlib import Path
n = lambda v: sum(x * x for x in v) ** .5
for p in sorted(Path(sys.argv[1]).rglob("*.press.gz")):
    rows = [json.loads(l) for l in gzip.open(p, "rt")][1:]; best = None; long = 0
    for r in rows:
        tips = {q[0][-10:-4]: q for q in r["press"] if "_tip" in q[0] and "handle" in q[1]}
        if not tips: continue
        q = max(tips.values(), key=lambda q: q[2]); long += .02 * (q[2] > 300)
        if best is None or q[2] > best[0]:
            vs = [t[3:6] for t in tips.values()]; net = [sum(v[i] for v in vs) for i in range(3)]
            best = (q[2], n(q[3:6]), (sum(n(v) for v in vs) - n(net)) / 2, n(net), r["door"])
    if best: print(p.parent.name[:38].ljust(38), p.name[:8], "sum %5.0f | same tip as a vector %4.0f | squeeze between fingers %4.0f | net %4.0f | door %.2f | above 300 N %.2f s" % (*best, long))
