"""python -I read.py FOLDER... [--steps] : hardest press (mean over 20 ms) per thing, when, in which step, and how long above 50 and 100 N."""
import gzip, json, sys, collections
from pathlib import Path
def group(b):
    if b.endswith("_door") or "door" in b: return "door"
    if "rack" in b: return "rack"
    if "tray" in b: return "tray"
    return b.replace("oven_main_group_", "")
def load(p):
    with gzip.open(p, "rt") as f: head = json.loads(next(f)); return head["motors"], [json.loads(l) for l in f]
if __name__ == "__main__":
    steps = "--steps" in sys.argv
    for folder in [a for a in sys.argv[1:] if a != "--steps"]:
        for p in sorted(Path(folder).glob("*.press.gz")):
            _, rows = load(p); t0 = rows[0]["t"]; best = {}; over = collections.Counter(); by = {}
            for r in rows:
                now = collections.Counter()
                for a, b, n, *v in r["press"]:
                    g = group(b); now[g] += n
                    k = (r["step"], g)
                    if n > best.get(g, (0,))[0]: best[g] = (n, a.replace("robot0_", "").replace("gripper0_right_", "g:"), r["step"], round(r["t"] - t0, 1), v)
                    if n > by.get(k, (0,))[0]: by[k] = (n, a, round(r["t"] - t0, 1), v)
                for g, n in now.items():
                    for lim in (50, 100): over[g, lim] += 0.02 * (n > lim)
            print("##", folder.split("/")[-1], p.name.split(".")[0], "end %.0f s rack %.3f" % (rows[-1]["t"] - t0, rows[-1]["rack"]))
            for g, b in sorted(best.items(), key=lambda x: -x[1][0]): print("   %-22s %5.0f N  >50: %.1f s >100: %.1f s  %s" % (g, b[0], over[g, 50], over[g, 100], b[1:]))
            if steps:
                for k, b in by.items(): print("      ", k, [round(b[0])] + list(b[1:]))
