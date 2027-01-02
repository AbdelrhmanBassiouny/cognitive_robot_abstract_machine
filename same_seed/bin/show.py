"""Group the composes by what they gave; prints one line per different result."""
import json,glob,collections,re
g=collections.defaultdict(lambda: collections.defaultdict(list))
for f in sorted(glob.glob('out/*.json')):
    r=json.load(open(f)); side=f.split('/')[1].split('_')[0]
    if 'failure' in r: key='FAIL '+r['failure'][:90]
    else: key=json.dumps([{k:(v['model'],v['size'],v['position'],v['rotation']) for k,v in r['objects'].items()},r['robot'],r['generator']])
    g[r['task'],r['seed']][key].append((side,r['mode'],r['loads'],r['tops']))
for (t,s),d in sorted(g.items()):
    n=sum(map(len,d.values())); multi=max((len(x) for v in d.values() for e in v for x in e[3]),default=0)
    print(f"{t} seed {s}: {n} composes, {len(d)} different; most counter tops in one set: {multi}")
    if len(d)>1:
        for k,v in d.items():
            o={} if k[:4]=='FAIL' else json.loads(k)[0]; first=next(iter(o.items()),None)
            print('   ',collections.Counter((a,b) for a,b,_,_ in v).most_common(), 'loads',sorted({e[2] for e in v}), (first[0],first[1][0],first[1][2]) if first else k[:100], 'orders',sorted({str([x for x in e[3] if len(x)>1]) for e in v})[:3])
