"""python3 -I table.py FOLDER... : one line per run: RoboCasa's check, done without error, damage, hardest press and seconds above 70 N per thing."""
import sys, json
sys.path.insert(0, "/opt/cram/bin")
from pathlib import Path
from count import plain
from read import load, group
import collections
LIMIT = 70
rows = []
for folder in sys.argv[1:]:
    for p in sorted(Path(folder).glob("*.json")):
        r = plain(json.loads(p.read_text())); jobs = r["jobs"]
        best, over = collections.Counter(), collections.Counter()
        _, press = load(str(p).replace(".json", ".press.gz"))
        letting = collections.Counter()
        for row in press:
            now = collections.Counter(); hardest = collections.Counter()
            for a, b, n, *v in row["press"]:
                g = group(b); g = g if g in ("door", "rack", "tray") else "else"
                hardest[g] = max(hardest[g], n); now[g] += n
            for g in hardest: best[g] = max(best[g], hardest[g]); over[g] += 0.02 * (now[g] > LIMIT)
            if row["step"] in ("open the free finger", "wipe off the bar", "open the hand", "lift the hand", "back away"):
                letting["door"] = max(letting["door"], hardest["door"])
        rows.append((folder.rstrip("/").split("/")[-1], best, over))
        print("%-22s %-8s" % (folder.rstrip("/").split("/")[-1], p.stem), "".join("y" if j["accomplished"] else "n" for j in jobs), "done " + "".join("n" if j["plan_failure"] else "y" for j in jobs),
              "| " + "  ".join("%s %4.0f N %5.1f s" % (g, best[g], over[g]) for g in ("door", "rack", "tray", "else")), "| door while letting go %4.0f" % letting["door"],
              "| sim %.0f" % sum(j["simulated_seconds"] for j in jobs), "rack %.3f" % press[-1]["rack"], [(d["body_name"][-16:], d["sign"]["name"], round(d["amount"], 2)) for j in jobs for d in j["damages"]], *[(j["plan_failure"] or "").replace("\n", " ")[:110] for j in jobs if j["plan_failure"]])
