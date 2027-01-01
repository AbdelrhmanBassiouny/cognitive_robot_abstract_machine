"""python3 -I compare_pulls.py STEP REPORT... : the rack pull over time: rack, torso, base, hand, and the robot's touches."""
import gzip, json, sys
def it(x): return x["__items__"] if isinstance(x, dict) and "__items__" in x else x
step = int(sys.argv[1])
for f in sys.argv[2:]:
    r = json.load((gzip.open if f.endswith("gz") else open)(f, "rt"))
    for j in it(r["jobs"]):
        if j["job"]["name"] != "RACK_OUT": continue
        t = {k: it(v) for k, v in j["trace"].items() if k != "__json_type__"}
        print("==", f.split("runs/")[-1])
        for i in range(0, min(len(t["times"]), 22 * step), step):
            print("%5.1f r%.3f tor%.3f base %s tool %s %s" % (t["times"][i] - t["times"][0], t["rack_positions"][i], t["torso_positions"][i], it(t["base_positions"][i]), it(t["tool_positions"][i]), [c.replace("oven_main_group", "ov").replace("robot0_", "").replace("gripper0_right_", "g:") for c in it(t["touches"][i])][:3]))
