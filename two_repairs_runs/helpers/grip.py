"""python3 grip.py PRESS EVERY : the fingers' force and place while the rack is pulled."""
import gzip,json,sys
r=[json.loads(l) for l in gzip.open(sys.argv[1],'rt')]; m,r=r[0]['motors'],r[1:]; f=[i for i,x in enumerate(m) if 'finger' in x]
p=[x for x in r if x['step'].startswith('pull the rack along')]
g=[min(abs(x['motor'][i]) for i in f) for x in p]; h=[max(abs(x['motor'][i]) for i in f) for x in p]
print(sys.argv[1], 'ticks',len(p),'weaker finger mean %.0f N, share under 20 N %.2f; stronger mean %.0f N'%(sum(g)/len(g),sum(a<20 for a in g)/len(g),sum(h)/len(h)))
if len(sys.argv)>2:
    for x in p[::int(sys.argv[2])]: print(round(x['t']-r[0]['t'],1),x['rack'],[round(1000*x['at'][i],1) for i in f],[round(1000*(x['ctrl'][i]-x['at'][i]),1) for i in f],[round(x['motor'][i]) for i in f],[(q[0][-12:],q[1][-8:],round(q[2])) for q in x['press'] if q[2]>15])
