"""python food_show.py RESULT.json... : one line per step of a trial."""
import json, sys
for p in sys.argv[1:]:
    r = json.load(open(p)); print("##", r["seed"], r["variant"], "DONE" if r["done"] else "not done", r["closing"], (r["failure"] or "").replace("\n", " ")[:150])
    for s in r["steps"]:
        a = s.get("after") or s["before"]; b = s["before"]
        print(f"  {s['step'][:32]:33}opening {1000*b['opening']:5.1f}>{1000*a['opening']:5.1f} tool z {b['tool'][2]:.3f}>{a['tool'][2]:.3f} food z {b['food_middle'][2]:.3f}>{a['food_middle'][2]:.3f} torso {a['torso']} {'ok' if s.get('succeeded') else 'FAILED'} gone={s.get('touch_seen_then_gone')} fingers={s['samples'][-1][1:3] if s['samples'] else ''}", {k.replace('gripper0_right_', '').replace('_main', ''): (x['most'], x['steps']) for k, x in s["touches"].items()})
