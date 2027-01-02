#!/bin/bash
# repair_trial.sh before|with SEED: the food job once, with the whole source tree of before or after the three repairs
tree=/opt/cram/${1}_repairs; out=/opt/cram/repairs/$1; mkdir -p $out
. /opt/cram/env.sh; cd $tree
export PYTHONPATH=/opt/cram/stub:$(ls -d $tree/*/src $tree/*/*/src | tr '\n' ':')$PYTHONPATH
ulimit -v 40000000
timeout 2400 python /opt/cram/bin/food_trials.py $out $2 base > $out/$2.log 2>&1; echo "exit $? $1 $2" >> /opt/cram/repairs/done.log
