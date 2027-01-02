"""python3 -I eased_in_the_food_job.py FOLDER : when the food was lifted and lay on the tray, and whether the arm gave way in between."""
import json,gzip,sys
from pathlib import Path
for p in sorted(Path(sys.argv[1]).glob('seed_*.events.gz')):
    ev=[json.loads(l) for l in gzip.open(p,'rt')]; f=g=None
    for e in ev:
        if e.get('job')=='PickPlaceCounterToOven' and f is None:f=e['t']
        if e.get('job')=='SlideOvenRack' and g is None:g=e['t']
    if g is None or g<=f: g=ev[-1]['t']
    loose=[(e['t']-f,e['loose']['obj_main'],e['loose']['oven_tray_main']) for e in ev if 'loose' in e and f<=e['t']<=g]
    if not loose: print(p.name[5:8],'no steps in the food job'); continue
    z0=loose[0][1][2]; up=[t for t,o,_ in loose if o[2]>z0+.02]
    down=[t for t,o,tr in loose if up and t>up[0] and abs(o[0]-tr[0])<.25 and abs(o[1]-tr[1])<.25 and o[2]-tr[2]<.06]
    ez=[(e['t']-f,e['eased']) for e in ev if 'eased' in e and f<=e['t']<=g]
    lift,land=(up[0] if up else None),(down[0] if down else None)
    carry=[(round(t,1),s) for t,s in ez if lift and land and lift<=t<land]
    print(p.name[5:8],'lift',lift and round(lift,1),'on tray',land and round(land,1),'eased ticks',len(ez),'while carrying',len(carry),carry[:4],'hardest felt',max([s for _,s in ez],default=0))
