#!/bin/bash
# one.sh before|with2 TASK SEED MODE LAYOUTnnn
tree=/opt/cram/${1}_repairs; out=/opt/cram/seed/out/$1_$2_$3_$4_$5
mkdir -p /opt/cram/seed/pinned; out=/opt/cram/seed/pinned/$1_$2_$3_$4_$5
. /opt/cram/env.sh; cd $tree
export PYTHONPATH=/opt/cram/stub:$tree/experiments/src:$tree/semantic_digital_twin/src:$PYTHONPATH
ulimit -v 40000000
timeout 600 python /opt/cram/seed/probe_pinned.py $out.json $2 $3 $4 $5 > $out.log 2>&1; echo "exit $? $*" >> /opt/cram/seed/done_pinned.log
