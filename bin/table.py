"""python3 -I table.py FOLDER... : one line per seed: each job (y, n, ! for an error), the end, hardest presses by anything, times."""
import sys, json, gzip, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from count_whole import plain
for folder in sys.argv[1:]:
    print("==", folder)
    for p in sorted(Path(folder).glob("seed_*.json*"), key=lambda p: int(re.findall(r"\d+", p.name)[0])):
        r = plain(json.loads((gzip.open(p, "rt") if p.suffix == ".gz" else p.open()).read()))
        J = r["jobs"]
        f = lambda e: max(round(x["strongest_press"]) for j in J for n, x in j["fixture_presses"].items() if n.endswith(e))
        l = lambda e: max(round(x["strongest_press"]) for j in J for n, x in j["loads"].items() if n.startswith(e))
        k = J[-1]["trace"]
        print(p.name.split(".")[0], " ".join(j["job"]["name"].split("_")[0] + ":" + ("y" if j["accomplished"] else "n") + ("!" if j["plan_failure"] else "") for j in J),
              "| end", "".join("y" if v else "n" for v in r["accomplished_at_the_end"].values()), "| door", f("door"), "rack", f("rack0"), "tray", l("oven_tray"), "food", l("obj_main"),
              "| rack/door end %.3f %.3f" % (k["rack_positions"][-1], k["door_positions"][-1]), "| sim %d cpu %d" % (sum(j["simulated_seconds"] for j in J), sum(j["computing_seconds"] for j in J)),
              "| dmg", sorted({(d["body_name"], d["sign"]["name"], round(d["amount"], 2)) for j in J for d in j["damages"]}), "|", *[(j["plan_failure"]).replace("\n", " ")[:170] for j in J if j["plan_failure"]])
