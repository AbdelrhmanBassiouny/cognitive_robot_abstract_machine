"""Summarise width_probe.py: per task and robot the grasps that change width by over 0.1 mm, and those that are now let through."""
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
errs = [r for r in rows if "error" in r]
print("finished", sum("done" in r for r in rows), "errors", [(r["task"], r["robot"], r["error"][:110]) for r in errs])
same = []
for r in sorted((r for r in rows if "widths" in r), key=lambda r: (r["task"], r["robot"])):
    w = [x for x in r["widths"] if x]
    d = [x for x in w if abs(x[0] - x[1]) > 1e-4]
    new = [i for i, x in enumerate(w) if x[0] > r["opening"] >= x[1]]
    lost = [i for i, x in enumerate(w) if x[1] > r["opening"] >= x[0]]
    used = [x for x in w if x[1] <= r["opening"]]
    if not d: same.append(f"{r['task']}/{r['robot']}"); continue
    first = lambda k: next((i for i, x in enumerate(w) if x[k] <= r["opening"]), None)
    print(r["task"], r["robot"], r["part"], f"opening {r['opening']*1000:.0f} grasps {len(w)} changed {len(d)} fit old {sum(x[0]<=r['opening'] for x in w)} new {len(used)} newly let through {new} lost {lost} first {first(0)}->{first(1)}", "first width", [round(v*1000,1) for v in w[first(1)]] if first(1) is not None else None)
print("SAME", len(same), *same)
