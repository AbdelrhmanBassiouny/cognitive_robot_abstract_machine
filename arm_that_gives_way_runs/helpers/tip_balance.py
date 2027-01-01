"""python3 -I tip_balance.py CONTACTS.gz... : at the hardest press of a fingertip, in the handle's frame (x along the bar, y towards the room, z across the bar): each face it touches, pushing force and whole force with friction."""
import gzip, json, sys
for path in sys.argv[1:]:
    lines = [json.loads(l) for l in gzip.open(path, "rt")]; rows = [l for l in lines if "c" in l]
    print("\n" + "/".join(path.split("/")[-2:]), *[l for l in lines if "loose" in l or "smooth" in l])
    row, tip = max(((r, t) for r in rows for t in r["tip_at"]), key=lambda p: sum(c["f"] for c in p[0]["c"] if c["tip"] == p[1]))
    turn = [max(abs(r["tip_turn"][t][0][2]) for t in r["tip_at"]) for r in rows if .05 < r["door"] < 1]
    print("  t %.3f door %.2f %s ; fingers turned against the handle while it swings at most %.3f rad" % (row["t"], row["door"], tip, max(turn, default=0)))
    faces = {}
    for c in row["c"]:
        if c["tip"] == tip: faces.setdefault(tuple(round(x) + 0 for x in c["n"]), []).append(c)
    for n, cs in faces.items():
        v = [round(sum(c["v"][i] for c in cs)) if "v" in cs[0] else None for i in range(3)]
        print("  face", n, "points", len(cs), "at different places", len({tuple(c["at"]) for c in cs}), "pushes %.0f N" % sum(c["f"] for c in cs), "whole force", v, "deepest %.2f mm" % min(c["d"] for c in cs), "friction over push %.2f" % max(sum(x * x for x in c["t"]) ** .5 / max(c["f"], .1) for c in cs))
