#!/bin/bash
# one.sh before|with2 TASK SEED MODE REPEAT
tree=/opt/cram/${1}_repairs; out=/opt/cram/seed/out/$1_$2_$3_$4_$5
. /opt/cram/env.sh; cd $tree
export PYTHONPATH=/opt/cram/stub:$tree/experiments/src:$tree/semantic_digital_twin/src:$PYTHONPATH
ulimit -v 40000000
timeout 600 python /opt/cram/seed/compose_probe.py $out.json $2 $3 $4 > $out.log 2>&1; echo "exit $? $*" >> /opt/cram/seed/done.log
