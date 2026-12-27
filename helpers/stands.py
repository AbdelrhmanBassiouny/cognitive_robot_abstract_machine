"""Where the robot stood when it first touched the rack, and how far in the rack got: python helpers/compare_stands.py"""
import json, sys
from pathlib import Path
from count import plain
for p in sorted(Path(sys.argv[1]).glob("*.json")):
    for j in plain(json.loads(p.read_text()))["jobs"]:
        if j["job"]["name"] != "RACK_IN": continue
        t = j["trace"]; k = [i for i, x in enumerate(t["touches"]) if any("rack0" in y for y in x)]
        i = k[0]; m = min(range(len(t["times"])), key=lambda q: t["rack_positions"][q]); e = k[-1]
        print(p.stem, "stand", t["base_positions"][i], "torso", t["torso_positions"][i], "| innermost %.3f at %.0fs | end %.3f, last touch %.0fs | end touch %s" % (t["rack_positions"][m], t["times"][m]-t["times"][0], t["rack_positions"][-1], t["times"][e]-t["times"][0], t["touches"][e]))
