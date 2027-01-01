#!/bin/bash
# sink.sh OUTFOLDER TASK LAYOUT SEED
co=/home/user/cognitive_robot_abstract_machine; out=$1
. /opt/cram/env.sh; export PYTHONPATH=/opt/cram/stub:$co/experiments/src:$PYTHONPATH CRAM_ORM_BUILD=never
mkdir -p $out/logs; cd $co; ulimit -v 40000000
python /opt/cram/bin/sink_back_off.py $2 --layout $3 --seed $4 --physics --robot panda_omron --time-limit 900 > $out/logs/$2_$3_seed_$4.log 2>&1
echo "$2 $3 seed_$4 exit $?" >> $out/exits.txt
