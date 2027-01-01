"""python summary.py RUNS_FOLDER : one line per counted run, then the counts the report uses."""
import glob, json, os, re, sys
from collections import defaultdict
root = sys.argv[1]
rows = []
for path in sorted(glob.glob(f"{root}/*/*/*.exit")):
    kind, code = path.split("/")[-3:-1]
    name = os.path.basename(path)[:-5]
    if "pilot" in name: continue
    base = path[:-5]
    report = json.load(open(base + ".json"))
    log = open(base + ".log", errors="replace").read()
    jobs = []
    if kind == "sink":
        ok = bool(re.search(r"INFO:__main__:\w+ succeeded", log))
        case, run = re.sub(r"_run_\d", "", name), name.split("_run_")[1][0]
    else:
        ok = False
        if os.path.exists(base + ".chain.json"):
            jobs = [j["accomplished"] for j in json.load(open(base + ".chain.json"))["jobs"]["__items__"]]
            ok = len(jobs) == 3 and jobs[2]
        case, run = name.split("_run_")
    rows.append(dict(kind=kind, code=code, case=case, run=run, ok=bool(ok), jobs=jobs, exit=open(path).read().strip(), ways=report["ways_back"], base=report["base_press"], failures=report["failures"]))
for r in sorted(rows, key=lambda r: (r["kind"], r["case"], r["run"], r["code"])):
    ways = " ".join(f"{w['went']:.3f}/{w['asked']}:{w.get('ended','?')}:{w['press']['newtons']}N:{(w.get('near_after') or [['-']])[0][0]}" for w in r["ways"])
    fails = " ; ".join(f"{f[0]}: {f[1][:110]}" for f in r["failures"][-2:])
    print(f"{r['kind']} {r['case']:48} {r['run']} {r['code']} {'OK  ' if r['ok'] else 'FAIL'} jobs={''.join('x' if j else '-' for j in r['jobs'])} exit={r['exit']} back[{ways}] base={r['base']['newtons']}N on {r['base'].get('on')} {fails}")
json.dump(rows, open(f"{root}/summary.json", "w"), indent=1)
