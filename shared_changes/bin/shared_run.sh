#!/bin/bash
# shared_run.sh before|with2 TASK SEED
tree=/opt/cram/${1}_repairs; out=/opt/cram/shared/runs/$1; mkdir -p $out
. /opt/cram/env.sh; cd $tree
export PYTHONPATH=/opt/cram/stub:$tree/experiments/src:$tree/semantic_digital_twin/src:$PYTHONPATH CRAM_ORM_BUILD=never
ulimit -v 40000000
timeout 1500 python /opt/cram/bin/shared_run.py $out/$2_$3.json $2 $3 > $out/$2_$3.log 2>&1; echo "exit $? $1 $2 $3" >> /opt/cram/shared/done.log
