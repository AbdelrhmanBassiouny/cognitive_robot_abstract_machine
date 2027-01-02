"""python compare.py A B : where two recorded runs first differ, per kind of number."""
import pickle, gzip, sys, collections, numpy as np
a, b = [pickle.load(gzip.open(f, "rb")) for f in sys.argv[1:3]]
print(a["end"], "\n", b["end"]); A, B = a["events"], b["events"]
print(len(A), len(B), "events;", dict(collections.Counter(e[0] for e in A)))
n = next((i for i, (x, y) in enumerate(zip(A, B)) if x[:2] != y[:2]), min(len(A), len(B)))
print("same sequence of steps up to event", n, "tick", A[min(n, len(A) - 1)][1])
first = {}
def differ(x, y):
    if isinstance(x, np.ndarray): return x.shape != y.shape or x.tobytes() != y.tobytes()
    return x != y
for i in range(n):
    (k, t, x), (_, _, y) = A[i], B[i]
    for f in x:
        if (k, f) not in first and differ(x[f], y[f]):
            p, q = x[f], y[f]
            size = float(np.abs(p - q).max()) if isinstance(p, np.ndarray) and p.shape == q.shape and p.size and p.dtype.kind == "f" else "other order or length"
            if k == "collisions" and f == "pairs": size = ("same pairs in another order", set(p) == set(q), "same but for A, B", {frozenset(c) for c in p} == {frozenset(c) for c in q}, len(p), len(q))
            if isinstance(p, list) and f != "pairs": size = ("same things", sorted(p) == sorted(q), len(p), len(q), [(u, v) for u, v in zip(p, q) if u != v][:2])
            first[k, f] = (i, t, size)
def closest(e): return {frozenset(p): float(d) for p, d in zip(e["pairs"], e["distances"])}
worst = None
for i in range(n):
    if A[i][0] == "collisions":
        p, q = closest(A[i][2]), closest(B[i][2]); d = {k: abs(p[k] - q[k]) for k in p.keys() & q.keys() if p[k] != q[k]}
        if d or p.keys() != q.keys():
            worst = (i, A[i][1], [(sorted(k), v) for k, v in sorted(d.items(), key=lambda z: -z[1])[:3]], len(d), "pairs in one only", len(p.keys() ^ q.keys())); break
print("first distance of one pair that differs:", worst)
for k, v in sorted(first.items(), key=lambda z: z[1][0]): print("event %6d tick %5d" % v[:2], k, v[2])
if not first and len(A) == len(B) == n: print("EQUAL TO THE LAST DIGIT")
