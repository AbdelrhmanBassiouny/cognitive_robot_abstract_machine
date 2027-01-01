"""python3 -I doorlook.py FILE.press.gz... : the door, and the presses on handle and door, every second."""
import sys, gzip, json
for p in sys.argv[1:]:
    print(p); rows = [json.loads(l) for l in gzip.open(p, "rt")][1:]
    for i in range(0, len(rows), 50):
        part = rows[i:i + 50]; worst = {}
        for r in part:
            for a, b, f, *_ in r["press"]: k = a.split("_")[-3:], b; k = "_".join(k[0]) + ">" + b.replace("oven_main_group_", ""); worst[k] = max(worst.get(k, 0), f)
        r = part[-1]; print(r["t"], "door", r["door"], "tool", r["tool"], {k: round(v) for k, v in sorted(worst.items(), key=lambda x: -x[1])[:4]})
