"""Do two folders of reports hold the same runs, sample by sample? python -I same.py FOLDER FOLDER"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from count import plain
a, b = map(Path, sys.argv[1:3])
for p in sorted(a.glob("*.json")):
    q = b / p.name
    if not q.exists(): continue
    for x, y in zip(*(plain(json.loads(f.read_text()))["jobs"] for f in (p, q))):
        s, t = x["trace"], y["trace"]
        n = min(len(s["times"]), len(t["times"]))
        k = next((i for i in range(n) if any(s[c][i] != t[c][i] for c in ("rack_positions", "base_positions", "tool_positions"))), None)
        print(p.stem, x["job"]["name"], "same outcome", x["accomplished"] == y["accomplished"], "| samples", len(s["times"]), len(t["times"]),
              "| identical" if k is None and len(s["times"]) == len(t["times"]) else f"| first differ at {k and s['times'][k]-s['times'][0]}",
              "| largest rack gap %.4f m" % max(abs(s["rack_positions"][i] - t["rack_positions"][i]) for i in range(n)))
