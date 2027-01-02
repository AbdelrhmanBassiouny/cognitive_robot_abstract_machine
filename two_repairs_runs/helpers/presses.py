"""python3 -I presses.py FOLDER LIMIT: per run, what but rack and tray was pressed above LIMIT, by step."""
import sys;sys.path.insert(0,'/opt/cram/bin')
from read import load,group
from pathlib import Path
import collections
for p in sorted(Path(sys.argv[1]).glob('*.press.gz')):
    _,press=load(str(p)); m=collections.OrderedDict()
    for row in press:
        for a,b,n,*v in row['press']:
            if group(b) in('rack','tray'): continue
            k=(str(row['step'])[:30],a[-14:],b[-20:]); m[k]=max(m.get(k,0),n)
    print(p.name[:9],*[f'{k} {v:.0f}' for k,v in m.items() if v>float(sys.argv[2]) and k[2]!='handle'])
