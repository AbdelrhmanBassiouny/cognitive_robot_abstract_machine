#!/bin/bash
# one.sh CHECKOUT OUTFOLDER VARIANT SEED [JOBS...] : one run, never repeated once its exit is written
co=$1; out=$2; v=$3; s=$4; shift 4
grep -qs "^seed_$s exit" $out/exits.txt && exit 0
. /opt/cram/env.sh; export PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH; export ROS_LOG_DIR=/tmp/ros
mkdir -p $out/logs; cd $co; ulimit -v 40000000
[ $# = 0 ] && set -- --jobs rack_out; set -- "${@//_/ }"   # job names without spaces on the way here
python /opt/cram/bin/run.py $v $out/seed_$s.json --seed $s --time-limit 2700 "$@" > $out/logs/seed_$s.log 2>&1
echo "seed_$s exit $?" >> $out/exits.txt
