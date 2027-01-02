#!/bin/bash
# in_new.sh CODE SCRIPT ARGS... : one script with the old or the new code
co=/opt/cram/co_self_$1; shift; cd $co; . /opt/cram/env.sh; export CRAM_ORM_BUILD=never WAYS_IN=${WAYS_IN:-/opt/cram/runs/itself/ways} PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros; ulimit -v 40000000; python /opt/cram/bin/"$@"
