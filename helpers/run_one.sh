#!/bin/bash
# one.sh CHECKOUT OUTFOLDER NAME SEED JOBS... [-- EXTRA]
co=$1; out=$2; name=$3; seed=$4; shift 4
[ -f $out/$name.json ] && exit 0
. /opt/ros/jazzy/setup.bash; . /home/user/ws/install/setup.bash; . /home/user/venv/bin/activate
export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$PYTHONPATH OMP_NUM_THREADS=1
mkdir -p $out $out/logs; cd $co
python experiments/scripts/robocasa_atomic_tasks/run_oven_chain.py $out/$name.json --seed $seed --time-limit 2700 "$@" > $out/logs/$name.log 2>&1
echo "$name exit $?" >> $out/exits.txt
