"""One line per run: where it ended, and for every step that moves the fingers how long a finger stood still with its set point more than 5 mm away."""
import json, glob, sys
for p in sorted(glob.glob(sys.argv[1] + "/*/*_base.json"), key=lambda p: (p.split("/")[-1], p)):
    r = json.load(open(p)); which = p.split("/")[-2]
    print(r["seed"], which, "DONE" if r["done"] else "not done", "| step", len(r["steps"]), r["steps"][-1]["step"] if r["steps"] else "-", "|", (r["failure"] or "").replace("\n", " ")[:190])
    for n, s in enumerate(r["steps"], 1):
        if not any(w in s["step"] for w in ("Gripper", "Width", "Close")): continue
        x, d = s["samples"], s.get("drive", [])
        stuck = []
        for f in range(2):
            held = [i for i in range(1, len(x)) if abs(x[i][1 + f] - x[i - 1][1 + f]) < 2e-4 and abs(d[i][f][0] - x[i][1 + f]) > 0.005]
            stuck.append(f"{len(held) / 10:.1f}s max {1000 * max([abs(d[i][f][0] - x[i][1 + f]) for i in held], default=0):.0f}mm")
        print("    ", n, s["step"][:34], "ok" if s.get("succeeded") else "FAILED", f"{len(x) / 10:.1f}s opening {1000 * s['before']['opening']:.1f}>{1000 * s.get('after', s['before'])['opening']:.1f}", stuck)
