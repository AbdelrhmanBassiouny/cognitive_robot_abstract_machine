#!/bin/bash
# itself_runs.sh CODE:KITCHEN:SEED[:REPEAT]... : the whole oven job once each; CODE old or new, KITCHEN is LAYOUT,STYLE or "whole" for the old kitchen
printf '%s\n' "$@" | xargs -P${P:-3} -I{} bash -c '
IFS=: read c k s r <<< "{}"; co=/opt/cram/co_self_$c
mode=whole; [ $k != whole ] && { mode=kitchen; export LAYOUT=${k%,*} STYLE=${k#*,}; }
out=/opt/cram/runs/itself/whole/$c; n=seed_$s${r:+_$r}; grep -qs "^$n exit" $out/exits.txt && exit 0
. /opt/cram/env.sh; export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/run.py $mode $out/$n.json --seed $s --time-limit 5400 --jobs "door open" "rack out" "food onto the tray" "rack in" "door shut" "oven on" --start-posture-between-jobs --arm-gives-way > $out/logs/$n.log 2>&1
echo "$n exit $? $k" >> $out/exits.txt'
echo RUNS_DONE
