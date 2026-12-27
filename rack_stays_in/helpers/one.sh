#!/bin/bash
# one.sh CHECKOUT OUTFOLDER NAME SEED JOBS... : one run, never repeated once its report or exit is there
co=$1; out=$2; name=$3; seed=$4; shift 4
grep -qs "^$name exit" $out/exits.txt && exit 0
. /opt/ros/jazzy/setup.bash; . /opt/cram/ws/install/setup.bash
. /opt/cram/env/bin/activate
export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$PYTHONPATH OMP_NUM_THREADS=1 MUJOCO_GL=egl
mkdir -p $out/logs; cd $co
python ${SCRIPT:-experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py} $out/$name.json --seed $seed --time-limit 2700 "$@" > $out/logs/$name.log 2>&1
echo "$name exit $?" >> $out/exits.txt
