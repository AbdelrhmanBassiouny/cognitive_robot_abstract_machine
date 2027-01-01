#!/bin/bash
# food.sh OUTFOLDER SEED : the first three jobs of the cause test, with what stands round the robot at the way back
co=/home/user/cognitive_robot_abstract_machine; out=$1; s=$2
. /opt/cram/env.sh; export PYTHONPATH=/opt/cram/stub:$co/experiments/src:$PYTHONPATH CRAM_ORM_BUILD=never
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/food_back_off.py $out/seed_$s.json --seed $s --time-limit 1500 --start-posture-between-jobs --jobs "door open" "rack out" "food onto the tray" "rack in" > $out/logs/seed_$s.log 2>&1
echo "seed_$s exit $?" >> $out/exits.txt
