"""How the rack went in and out in each push: python -I pushes.py FOLDER... Prints the outcome and each time the rack got in (under 5 mm) or stood out (over 1 cm) again."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from count import plain
for folder in sys.argv[1:]:
    print("==", Path(folder).name)
    for p in sorted(Path(folder).glob("*.json")):
        for j in plain(json.loads(p.read_text()))["jobs"]:
            if j["job"]["name"] != "RACK_IN": continue
            t = j["trace"]; inside = False; story = []; far = 0.0
            for time, rack in zip(t["times"], t["rack_positions"]):
                if not inside and rack < 0.005: inside = True; story.append(f"in at {time - t['times'][0]:.0f}s")
                elif inside and rack > 0.01: inside = False; story.append(f"out at {time - t['times'][0]:.0f}s"); far = 0.0
                if len(story) > 1: far = max(far, rack)
            print(p.stem, "y" if j["accomplished"] else "n", "error" if j["plan_failure"] else "no error", "| rack %.3f" % t["rack_positions"][-1], "| furthest out again %.3f |" % far, ", ".join(story), "| %.0fs simulated" % j["simulated_seconds"], (j["plan_failure"] or "").replace("\n", " ")[:200])
