#!/bin/bash
# ways_itself.sh "SEED LAYOUT STYLE"... : the trial in the model with the robot avoiding itself, same limits as before
mkdir -p /opt/cram/runs/itself/ways; printf '%s\n' "$@" | xargs -P${P:-3} -I{} bash -c 'set -- {}; export WAYS_IN=/opt/cram/runs/itself/ways; grep -qs "^$1 exit" $WAYS_IN/exits.txt && exit 0
co=/opt/cram/co_self_new; cd $co; . /opt/cram/env.sh; export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros; ulimit -v 40000000
timeout 4200 python /opt/cram/bin/one_plan.py $1 $2 $3 $WAYS_IN/rounds.jsonl 5000 2700 > $WAYS_IN/run_$1.log 2>&1; echo "$1 exit $?" >> $WAYS_IN/exits.txt'
echo WAYS_DONE
