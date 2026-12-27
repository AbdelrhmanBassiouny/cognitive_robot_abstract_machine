"""Count the runs again from the raw reports: python helpers/count_door_and_rack.py FOLDER..."""
import json, sys
from pathlib import Path

def plain(v):
    if isinstance(v, dict):
        if "__items__" in v: return [plain(i) for i in v["__items__"]]
        if "keys" in v and "values" in v: return dict(zip(map(str, v["keys"]), map(plain, v["values"])))
        return {k: plain(i) for k, i in v.items() if k != "__json_type__"}
    return v

if __name__ == "__main__":
    for folder in sys.argv[1:]:
        print("==", folder)
        for p in sorted(Path(folder).glob("*.json")):
            r = plain(json.loads(p.read_text()))
            for j in r["jobs"]:
                t = j.get("trace") or {}
                press = {k.replace("oven_main_group_", ""): (round(x["strongest_press"]), x["pressed_by"]) for k, x in j.get("fixture_presses", {}).items()}
                print(p.stem, j["job"]["name"], "check", "y" if j["accomplished"] else "n", "ours", "y" if j["accomplished"] and not j["plan_failure"] else "n",
                      "| door %s rack %s torso %s base %s" % tuple((t.get(k) or [None])[-1] for k in ("door_positions", "rack_positions", "torso_positions", "base_positions")),
                      "| sim %.0f cpu %.0f" % (j["simulated_seconds"], j["computing_seconds"]), "| dmg", [(d["body_name"], d["sign"]["name"], round(d["amount"], 2)) for d in j["damages"]], press,
                      "|", (j["plan_failure"] or "").replace("\n", " ")[:260])
