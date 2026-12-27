"""What physically happened, from the recording: python helpers/tell_story.py REPORT JOB_NAME"""
import json, sys
from count import plain
r = plain(json.load(open(sys.argv[1])))
for j in r["jobs"]:
    if len(sys.argv) > 2 and j["job"]["name"] != sys.argv[2]: continue
    t = j["trace"]; n = len(t["times"]); last = None; t0 = t["times"][0]
    print(sys.argv[1], j["job"]["name"])
    for i in range(n):
        touch = sorted({" ".join(x.split(" ")[:-2]).replace("oven_main_group_", "").replace("robot0_", "").replace("gripper0_right_", "g:") for x in t["touches"][i]})
        state = (round(t["rack_positions"][i] / 0.03), tuple(touch))
        if i in (0, n - 1) or last is None or state[0] != last[0] or (state != last and t["times"][i] - shown > 4):
            shown = t["times"][i]
            print("%6.1f rack %.3f torso %.2f base %.2f %.2f tool %.2f %.2f %.2f | %s" % (t["times"][i] - t0, t["rack_positions"][i], t["torso_positions"][i], *t["base_positions"][i], *t["tool_positions"][i], "; ".join(touch)[:150]))
            last = state
