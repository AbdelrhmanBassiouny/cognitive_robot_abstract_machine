"""python jobs.py REPORT... : which jobs each whole run accomplished, and why one did not."""
import json, sys
for p in sys.argv[1:]:
    try: j = json.load(open(p))
    except Exception as x: print(p, x); continue
    print(p.split("runs/", 1)[-1], [(i["job"]["name"], i["accomplished"]) for i in j["jobs"]["__items__"]], [str(i["plan_failure"])[:300] for i in j["jobs"]["__items__"] if not i["accomplished"]])
