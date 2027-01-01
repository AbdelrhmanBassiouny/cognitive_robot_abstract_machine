#!/bin/bash
# alone.sh OUTFOLDER SEED JOBS... : some jobs only, from the state the jobs before them should leave
co=/home/user/cognitive_robot_abstract_machine; out=$1; s=$2; shift 2
grep -qs "^seed_$s exit" $out/exits.txt && exit 0
. /opt/cram/env.sh; export PYTHONPATH=$co/experiments/src:$PYTHONPATH
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py $out/seed_$s.json --seed $s --time-limit 2700 --start-posture-between-jobs --jobs "$@" > $out/logs/seed_$s.log 2>&1
echo "seed_$s exit $?" >> $out/exits.txt
