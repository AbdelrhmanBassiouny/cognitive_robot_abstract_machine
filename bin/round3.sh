#!/bin/bash
# round3.sh PID_OF_ROUND_2 : after round 2, two uncounted tries, then the ten counted runs of round 3
cd /opt/cram
while [ -d /proc/$1 ]; do sleep 5; done
O="/opt/cram/bin/one.sh /opt/cram/co_cause"
for s in 92 93; do echo "$O /opt/cram/runs/try_path_room path_room $s"; done | xargs -d '\n' -P 2 -I{} bash -c '{}'
cat runs/try_path_room/exits.txt
if grep -l "AttributeError\|TypeError\|NameError" runs/try_path_room/logs/*; then echo BROKEN; exit 1; fi
for v in path_room old_room; do for s in 60 61 62 63 64; do echo "$O /opt/cram/runs/$v $v $s"; done; done > queue3
xargs -a queue3 -d '\n' -P 3 -I{} bash -c '{}'
for v in path_room old_room; do python3 -I old/rack_stays_in/helpers/count.py runs/$v | cut -c1-420; python3 -I bin/measures.py runs/$v; done
