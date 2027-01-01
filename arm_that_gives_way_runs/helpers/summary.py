"""python3 -I summary.py ROOT : per way, the counts PLAN.md asks for."""
import sys, json, gzip, statistics as st
sys.path.insert(0, "/opt/cram/bin")
from pathlib import Path
from read import load, group
from count import plain
LET = ("open the free finger", "wipe off the bar", "open the hand", "lift the hand", "back away")
for folder in sorted(Path(sys.argv[1]).iterdir()):
    d = []
    for p in sorted(folder.glob("*.press.gz")):
        _, rows = load(p); j = plain(json.loads(Path(str(p).replace(".press.gz", ".json")).read_text()))["jobs"]
        door = let = net = 0; long = tn = 0
        for r in rows:
            on = [q for q in r["press"] if group(q[1]) == "door"]
            h = max([q[2] for q in on], default=0); door = max(door, h); long += 0.02 * (sum(q[2] for q in on) > 70)
            if r["step"] in LET: let = max(let, h)
            n = sum(sum(q[3 + i] for q in r["press"] if group(q[1]) in ("rack", "handle")) ** 2 for i in range(3)) ** .5; net = max(net, n); tn += 0.02 * (n > 70)
        d.append((door, long, let, net, tn, all(x["accomplished"] for x in j), not any(x["plan_failure"] for x in j), sum(len(x["damages"]) for x in j), sum(x["simulated_seconds"] for x in j)))
    c = list(zip(*d)); print("%-26s n %d | door hardest median %.0f max %.0f, >100 N in %d, longest above 70 N %.1f s, >1 s in %d | letting go >70 N in %d, max %.0f | net on rack or handle median %.0f max %.0f, above 70 N median %.1f s | check %d, no error %d, damage %d | seconds median %.0f" % (folder.name, len(d), st.median(c[0]), max(c[0]), sum(x > 100 for x in c[0]), max(c[1]), sum(x > 1 for x in c[1]), sum(x > 70 for x in c[2]), max(c[2]), st.median(c[3]), max(c[3]), st.median(c[4]), sum(c[5]), sum(c[6]), sum(c[7]), st.median(c[8])))
