"""The recording's key moments: python -I ending.py REPORT FROM_SECOND [STEP]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from count import plain
j = plain(json.loads(Path(sys.argv[1]).read_text()))["jobs"][-1]; t = j["trace"]; start = float(sys.argv[2]); step = float(sys.argv[3]) if len(sys.argv) > 3 else 2
shown = -9
for i, x in enumerate(t["times"]):
    s = x - t["times"][0]
    if s >= start and (s - shown >= step or i == len(t["times"]) - 1):
        shown = s
        touch = sorted({y.replace("oven_main_group_", "").replace("gripper0_right_", "g:").replace("robot0_", "") for y in t["touches"][i]})
        print("%5.1f rack %.3f torso %.2f base %.2f %.2f tool %.2f %.2f %.2f | %s" % (s, t["rack_positions"][i], t["torso_positions"][i], *t["base_positions"][i][:2], *t["tool_positions"][i], "; ".join(touch)[:130]))
