#!/bin/bash
# moved.sh OUTFOLDER SEED : the cause test, moved_by_hand.py
co=/home/user/cognitive_robot_abstract_machine; out=$1; s=$2; shift 2
grep -qs "^seed_$s exit" $out/exits.txt && exit 0
. /opt/cram/env.sh; export PYTHONPATH=$co/experiments/src:$PYTHONPATH
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/moved_by_hand.py $out/seed_$s.json --seed $s --time-limit 2700 --start-posture-between-jobs --jobs "door open" "rack out" "food onto the tray" "rack in" "door shut" "oven on" "$@" > $out/logs/seed_$s.log 2>&1
echo "seed_$s exit $?" >> $out/exits.txt
