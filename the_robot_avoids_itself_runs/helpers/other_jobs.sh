#!/bin/bash
# other_jobs.sh CODE:TASK:SEED[:REPEAT]... : other RoboCasa tasks in physics; CODE is old or new
printf '%s\n' "$@" | xargs -P${P:-3} -I{} bash -c '
IFS=: read c t s r <<< "{}"; co=/opt/cram/co_self_$c; out=/opt/cram/runs/itself/other/$c; n=${t}_$s${r:+_$r}; grep -qs "^$n exit" $out/exits.txt && exit 0
. /opt/cram/env.sh; export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros
mkdir -p $out/logs; cd $co; ulimit -v 40000000
timeout 1500 python /opt/cram/bin/other_job.py $out/$n.json $t $s > $out/logs/$n.log 2>&1
echo "$n exit $?" >> $out/exits.txt'
echo OTHER_DONE
