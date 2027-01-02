#!/bin/bash
# kitchens.sh LAYOUT:STYLE:SEED... : the whole oven job once in each kitchen, not filmed
printf '%s\n' "$@" | xargs -P2 -I{} bash -c '
IFS=: read LAYOUT STYLE s <<< "{}"; export LAYOUT STYLE
out=/opt/cram/runs/kitchens/films; mkdir -p $out; n=seed_$s; grep -qs "^$n exit" $out/exits.txt && exit 0
co=/opt/cram/co_all; . /opt/cram/env.sh; export PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/run.py kitchen $out/$n.json --seed $s --time-limit 5400 --jobs "door open" "rack out" "food onto the tray" "rack in" "door shut" "oven on" --start-posture-between-jobs --arm-gives-way --video $out/$n.mp4 > $out/logs/$n.log 2>&1
echo "$n exit $? kitchen $LAYOUT:$STYLE" >> $out/exits.txt'
echo KITCHENS_DONE
