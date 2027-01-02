#!/bin/bash
# own_door.sh SIDE SPEC : one door; for SIDE own nothing of ours is on the path
. /opt/cram/env.sh; O=/opt/cram/runs/own_door; co=/opt/cram/co_self_old; export CRAM_ORM_BUILD=never ROS_LOG_DIR=/tmp/ros; ulimit -v 40000000
if [ $1 = ours ]; then cd $co; export PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH; else cd /tmp; fi
timeout 900 python /opt/cram/bin/own_door.py ${OUT:-$O/doors.jsonl} $1 $2 > $O/$1_${2##*:}.log 2>&1; echo "$1 $2 exit $?"
