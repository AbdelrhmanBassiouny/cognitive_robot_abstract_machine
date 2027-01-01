#!/bin/bash
# one.sh food old|new SEED REPETITION   |   one.sh sink old|new TASK LAYOUTnnn SEED REPETITION look|nolook
kind=$1; code=$2; out=/opt/cram/out/runs/$kind/$code; mkdir -p $out
. /opt/cram/env.sh; cd /opt/cram/$code
export PYTHONPATH=/opt/cram/stub:$PWD/experiments/src:$PYTHONPATH CRAM_ORM_BUILD=never; ulimit -v 40000000
if [ $kind = food ]; then
  name=seed_$3_run_$4; [ -s $out/$name.exit ] && exit
  OUT=$out/$name.json BASE_SCRIPT=/opt/cram/bin/moved_by_hand.py python /opt/cram/bin/measure.py $out/$name.chain.json --seed $3 --time-limit 1500 --start-posture-between-jobs --jobs "door open" "rack out" "food onto the tray" > $out/$name.log 2>&1
else
  name=$3_$4_seed_$5_run_$6_$7; [ -s $out/$name.exit ] && exit
  [ $7 = nolook ] && export SKIP_LOOK=1
  OUT=$out/$name.json BASE_SCRIPT=experiments/scripts/robocasa_atomic_tasks/run_task.py python /opt/cram/bin/measure.py $3 --layout $4 --seed $5 --physics --robot panda_omron --time-limit 900 > $out/$name.log 2>&1
fi
echo $? > $out/$name.exit
