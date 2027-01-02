"""python hashes.py RUN.pkl.gz OUT.txt.gz : one line per step: cycle, kind, and a hash of each number list in full precision."""
import sys, gzip, pickle, hashlib, numpy as np
h = lambda v: hashlib.md5(v.tobytes() if isinstance(v, np.ndarray) else repr(v).encode()).hexdigest()[:10]
with gzip.open(sys.argv[2], "wt") as out:
    for kind, tick, values in pickle.load(gzip.open(sys.argv[1]))["events"]: print(tick, kind, *(f"{k}={h(v)}" for k, v in values.items()), file=out)
