"""python3 -I whole_table.py FOLDER : per run, every job (check/our error), what moved, the hardest press of the robot per job, when the arm gave way, and the first error."""
import collections, gzip, json, sys
sys.path.insert(0, "/opt/cram/bin")
from pathlib import Path
from count import plain
from read import load
JOBS = ["DOOR_OPEN", "RACK_OUT", "FOOD_ONTO_THE_TRAY", "RACK_IN", "DOOR_SHUT", "OVEN_ON"]
TASKS = dict(OpenOven=0, PullOvenRackOut=1, PickPlaceCounterToOven=2, SlideOvenRack=3, CloseOven=4, PreheatOven=5)
def what(b):
    for k in ("handle", "door", "rack", "tray"):
        if k in b.lower(): return k
    return b.replace("oven_main_group_", "")
totals = collections.Counter()
for p in sorted(Path(sys.argv[1]).glob("seed_*.json")):
    r = plain(json.loads(p.read_text())); jobs = r["jobs"]
    events = [json.loads(l) for l in gzip.open(str(p).replace(".json", ".events.gz"), "rt")]
    starts = [(e["t"], TASKS[e["job"]]) for e in events if "job" in e]
    at = lambda t: max([j for s, j in starts if s <= t], default=0)
    _, rows = load(str(p).replace(".json", ".press.gz")); hard = collections.defaultdict(lambda: (0, "", ""))
    for row in rows:
        for a, b, n, *v in row["press"]:
            k = (at(row["t"]), what(b))
            if n > hard[k][0]: hard[k] = (n, a.replace("robot0_", "").replace("gripper0_right_", "g:"), row["t"])
    eased = collections.Counter(at(e["t"]) for e in events if "eased" in e)
    end = r["accomplished_at_the_end"]
    whole = len(jobs) == 6 and all(j["accomplished"] and not j["plan_failure"] for j in jobs) and all(list(end.values())[2:])
    totals["whole"] += whole
    print("##", p.stem, "WHOLE" if whole else "", "".join(("y" if j["accomplished"] else "n") + ("!" if j["plan_failure"] else "") for j in jobs), "end", "".join("y" if v else "n" for v in end.values()), "sim %d cpu %d" % (sum(j["simulated_seconds"] for j in jobs), sum(j["computing_seconds"] for j in jobs)))
    for i, j in enumerate(jobs):
        totals[JOBS[i], "reached"] += 1; totals[JOBS[i], "check"] += j["accomplished"]; totals[JOBS[i], "no error"] += not j["plan_failure"]; totals[JOBS[i], "done"] += j["accomplished"] and not j["plan_failure"]
        over = sorted(((v[0], k[1], v[1]) for k, v in hard.items() if k[0] == i and v[0] > 70), reverse=True)
        print("   %-19s sim %4.0f eased %4d ticks" % (JOBS[i], j["simulated_seconds"], eased[i]), "press", ["%s %.0f by %s" % (b, n, a) for n, b, a in over], "dmg" if j["damages"] else "", [(d["body_name"][-14:], d["sign"]["name"], round(d["amount"], 2)) for d in j["damages"]], "| " + (j["plan_failure"] or "").replace("\n", " ")[:230] if j["plan_failure"] else "")
for k, v in totals.items(): print(k, v)
