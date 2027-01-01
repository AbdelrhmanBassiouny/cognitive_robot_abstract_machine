"""python3 -I variety.py FIXTURES: what the joints of RoboCasa's doors, drawers and racks differ in, read from their XML."""
import sys, glob, os, collections, xml.etree.ElementTree as E
root = sys.argv[1]
for kind in sorted(os.listdir(root)):
    seen = collections.defaultdict(list); models = set()
    for p in glob.glob(f"{root}/{kind}/**/*.xml", recursive=True):
        try: t = E.parse(p).getroot()
        except E.ParseError: continue
        classes = {d.get("class"): dict((c.tag, c.attrib) for c in d) for d in t.iter("default")}
        for body in t.iter("body"):
            for j in body.findall("joint"):
                n = (j.get("name") or "").lower()
                word = next((w for w in ("door", "rack", "drawer", "slide", "hinge", "tray") if w in n), None)
                if not word: continue
                a = dict(classes.get(j.get("class"), {}).get("joint", {})); a.update(j.attrib); models.add(p)
                seen[word, a.get("type", "hinge")].append(tuple(a.get(k, "-") for k in ("damping", "frictionloss", "stiffness", "armature")))
    for key, v in seen.items():
        c = collections.Counter(v); print(kind, len(models), "models", key, len(v), "joints; (damping, friction, stiffness, armature):", c.most_common(5), "distinct", len(c))
