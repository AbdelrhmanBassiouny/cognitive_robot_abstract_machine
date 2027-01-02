#!/bin/bash
# whole.sh SEEDS... : the whole oven job, once per seed, filmed
for s in "$@"; do echo $s; done | xargs -P3 -I{} bash -c '
out=/opt/cram/runs/whole; s={}; grep -qs "^seed_$s exit" $out/exits.txt && exit 0
co=/opt/cram/co_all; . /opt/cram/env.sh; export PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/run.py whole $out/seed_$s.json --seed $s --time-limit 5400 --jobs "door open" "rack out" "food onto the tray" "rack in" "door shut" "oven on" --start-posture-between-jobs --arm-gives-way --video $out/seed_$s.mp4 > $out/logs/seed_$s.log 2>&1
echo "seed_$s exit $?" >> $out/exits.txt'
echo WHOLE_DONE
