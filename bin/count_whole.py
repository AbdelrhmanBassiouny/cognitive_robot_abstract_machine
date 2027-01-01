"""python3 -I count_whole.py FOLDER... : every job of every whole chain, read from the raw reports (.json or .json.gz)."""
import gzip, json, re, sys
from pathlib import Path


def plain(v):
    if isinstance(v, dict):
        if "__items__" in v: return [plain(i) for i in v["__items__"]]
        if "keys" in v and "values" in v: return dict(zip(map(str, v["keys"]), map(plain, v["values"])))
        return {k: plain(i) for k, i in v.items() if k != "__json_type__"}
    return v


def robot_press(trace, ending):
    """The hardest press of the robot itself on a body of the kitchen, ten times a second."""
    best = (0, "")
    for touches in trace["touches"]:
        for c in touches:
            m = re.match(r"(\S+) on (\S+) (\d+) N", c)
            if m and re.search(ending, m[2]) and int(m[3]) > best[0]: best = (int(m[3]), m[1])
    return best


if __name__ == "__main__":
  for folder in sys.argv[1:]:
      print("==", folder)
      for p in sorted(Path(folder).glob("seed_*.json*"), key=lambda p: int(re.findall(r"\d+", p.name)[0])):
          r = plain(json.loads((gzip.open(p, "rt") if p.suffix == ".gz" else p.open()).read()))
          print("\n#", p.name.split(".")[0], "at the end:", " ".join(f"{k}={'y' if v else 'n'}" for k, v in r["accomplished_at_the_end"].items()),
                "| sim %.0f cpu %.0f" % (sum(j["simulated_seconds"] for j in r["jobs"]), sum(j["computing_seconds"] for j in r["jobs"])))
          for j in r["jobs"]:
              t = j["trace"]; d, k = t["door_positions"], t["rack_positions"]
              press = {n.split("oven_main_group_")[-1]: (round(x["strongest_press"]), x["pressed_by"]) for n, x in j["fixture_presses"].items()}
              loads = {n: (round(x["strongest_press"]), x["pressed_by"]) for n, x in j["loads"].items()}
              print("%-18s %s%s door %.3f>%.3f (%.3f..%.3f) rack %.3f>%.3f (%.3f..%.3f) sim %.0f cpu %.0f" % (
                  j["job"]["name"], "y" if j["accomplished"] else "n", "!" if j["plan_failure"] else " ",
                  d[0], d[-1], min(d), max(d), k[0], k[-1], min(k), max(k), j["simulated_seconds"], j["computing_seconds"]))
              print("    any press", press, loads, "| robot on door", robot_press(t, "door"), "rack", robot_press(t, "rack"), "tray", robot_press(t, "tray"), "oven front", robot_press(t, "oven_main_group_main$"))
              if j["damages"]: print("    DAMAGE", [(x["body_name"], x["sign"]["name"], round(x["amount"], 2)) for x in j["damages"]])
              if j["moved_joints"]: print("    moved", {n.split("_main_group_")[-1]: round(v, 2) for n, v in j["moved_joints"].items()})
              if j["plan_failure"]: print("    ERROR", j["plan_failure"].replace("\n", " ")[:330])
