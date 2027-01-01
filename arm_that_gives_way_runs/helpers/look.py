"""python -I look.py PRESS_FILE FROM TO EVERY : per row the presses above 5 N, the motors, set point minus position, and the tool."""
import sys
sys.path.insert(0, "/opt/cram/bin")
from read import load
m, rows = load(sys.argv[1]); a, b, n = float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]); t0 = rows[0]["t"]
print([x.replace("robot0_","").replace("gripper0_right_","g:")[-22:] for x in m])
for r in [r for r in rows if a <= r["t"] - t0 <= b][::n]:
    print("%.2f" % (r["t"] - t0), r["step"][:18], "tool", r["tool"], "rack %.3f" % r["rack"], "| tau", [round(x) for x in r["motor"]], "| gap mm/mrad", [round(1000*(c-q)) for c, q in zip(r["ctrl"], r["at"])],
      "|", [(p[0].replace("gripper0_right_", "g:").replace("robot0_","")[:18], p[1][-14:], [round(x) for x in p[2:]]) for p in r["press"] if p[2] > 5])
