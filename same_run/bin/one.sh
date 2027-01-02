#!/bin/bash
# one.sh NAME SEED LAST_TICK CHANGE... : one run in a fresh process, code 6287a4946
tree=${TREE:-/opt/cram/with2_repairs}; . /opt/cram/env.sh; cd $tree
export PYTHONPATH=/opt/cram/rep/bin:/opt/cram/stub:$tree/experiments/src:$tree/semantic_digital_twin/src:$PYTHONPATH
ulimit -v 40000000; n=$1; shift
timeout 2400 python /opt/cram/rep/bin/record.py /opt/cram/rep/out/$n.pkl.gz "$@" > /opt/cram/rep/out/$n.log 2>&1; echo "exit $? $n $*" >> /opt/cram/rep/done.log
