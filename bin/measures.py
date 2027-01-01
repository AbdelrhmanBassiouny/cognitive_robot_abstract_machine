"""python -I measures.py FOLDER... : per run, what each cause predicts.
back: the furthest the rack went back in from its furthest point, before the hand lets go; front: hardest press of the arm on the oven's body; door: on its door;
slip: how far the hand slid against the bar (along the pull) and off: how far its tilt was outside the tilts told, before the arm first touched the oven."""
import json, sys, math, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, "/opt/cram/old/rack_stays_in/helpers")
from count import plain
TOLD = {"pull at the first tilt": (34, 34), "turn about the bar to 66 deg": (34, 66.5), "pull at 66 degrees": (66.5, 66.5), "turn about the bar to 90 deg": (66.5, 90), "pull at 90 degrees": (90, 90)}
for folder in sys.argv[1:]:
    print("==", folder)
    for p in sorted(Path(folder).glob("seed_*.json")):
        t = plain(json.loads(p.read_text()))["jobs"][-1]["trace"]
        rows = [json.loads(l) for l in p.with_suffix(".probe").open()]
        high = back = 0; front = door = 0; slip = off = 0; held = None; touched = None; when = 0; start = rows[0]["time"]
        for i, r in enumerate(rows):
            step = (r["step"] or ["-"])[0]; rack = t["rack_positions"][i]
            letting = any(w in step for w in ("open", "wipe", "lift", "back away", "take hold"))
            high = max(high, rack)
            if not letting and high - rack > back: back = high - rack; when = r["time"] - start
            for c in t["touches"][i]:
                m = re.match(r"(\S+) on (\S+) (\d+) N", c)
                if not m or not m[1].startswith("robot0_link"): continue
                if m[2].endswith("_main") and "oven_main" in m[2]: front = max(front, int(m[3]))
                if m[2].endswith("_door"): door = max(door, int(m[3]))
                if "oven_main" in m[2] and touched is None: touched = (round(r["time"] - start, 1), m[1][7:], m[2][16:], round(rack, 3), step)
            if step in TOLD and touched is None:
                y = r["physical"][1][3]
                if held is None: held = y + rack
                slip = max(slip, abs(y + rack - held))
                tilt = math.degrees(math.asin(max(-1, min(1, -r["physical"][2][2]))))
                low, top = TOLD[step]; off = max(off, low - tilt, tilt - top)
        print(p.stem, "out max %.3f end %.3f | back %.3f at %.0f s | arm on front %d N, on door %d N | slip %.3f off %.0f | first arm touch %s" % (high, t["rack_positions"][-1], back, when, front, door, slip, off, touched))
