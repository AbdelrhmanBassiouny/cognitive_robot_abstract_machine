"""python3 -I doors.py ROOT : per run of the door step, how it ended, where the door stood, and the hardest presses."""
import sys, json, gzip, re, statistics as st
from pathlib import Path
root = Path(sys.argv[1])
for folder in sorted(p for p in root.iterdir() if p.name != "rack"):
    ends = dict(re.findall(r"(seed_\d+) exit (\d+)", (folder / "exits.txt").read_text())); every = []
    print("==", folder.name)
    for s, code in sorted(ends.items()):
        rows = [json.loads(l) for l in gzip.open(folder / f"{s}.press.gz", "rt")][1:]
        log = (folder / "logs" / f"{s}.log").read_text()
        said = re.findall(r"^coraplex\.plans\.failures\.(.*)", log, re.M)
        names = "no longer moves and stands at" in log
        net = long = 0
        for r in rows:
            n = sum(sum(q[3 + i] for q in r["press"] if "handle" in q[1] or "door" in q[1]) ** 2 for i in range(3)) ** .5
            net = max(net, n); long += .02 * (n > 70)
        every.append((net, long)); stuck = next((r["t"] for r in rows if r["door"] > .5), None)
        print(s, "exit", code, "door %.3f" % rows[-1]["door"], "t %.1f" % rows[-1]["t"], "net %.0f N, above 70 N %.1f s" % (net, long), "names the hinge" if names else "-", said[0][:170] if said else "no error")
    print("  median net %.0f, median above 70 N %.1f s" % tuple(st.median(x) for x in zip(*every)))
