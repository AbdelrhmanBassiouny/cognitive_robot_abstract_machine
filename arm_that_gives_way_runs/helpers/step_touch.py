"""python3 -I step_touch.py CONTACTS.gz... : how hard a fingertip's contacts add up while it also touches a side step of the handle, and while it touches the bar's face only."""
import gzip, json, sys
for path in sys.argv[1:]:
    rows = [r for r in map(json.loads, gzip.open(path, "rt")) if "c" in r]; kinds = {True: [], False: []}
    for r in rows:
        for t in r["tip_at"]:
            c = [c for c in r["c"] if c["tip"] == t]
            if c: kinds[any(abs(k["n"][0]) > .9 and k["f"] > 1 for k in c)].append((sum(k["f"] for k in c), r["door"], r["tip_at"][t][0]))
    print("/".join(path.split("/")[-2:]), "end door", rows[-1]["door"])
    for k, v in kinds.items():
        f = sorted(x[0] for x in v)
        if f: print("  step touched" if k else "  face only   ", "steps of 2 ms", len(f), "middle %.0f N" % f[len(f) // 2], "most %.0f N" % f[-1], "above 300 N", sum(x > 300 for x in f), "door %.2f to %.2f" % (min(x[1] for x in v), max(x[1] for x in v)))
    last = None
    for r in rows:
        if last is None or r["door"] - last > .08: last = r["door"]; print("   door %.2f fingertip along the bar %.2f mm" % (last, r["tip_at"]["joint1"][0] * 1000))
