#!/bin/bash
# round4.sh : the new test on the old code (must fail) and on the new code (must pass), then the twenty counted runs
mkdir -p /opt/cram/runs/test
t() { . /opt/cram/env.sh; cd $1; export PYTHONPATH=$1/experiments/src:$PYTHONPATH ROS_LOG_DIR=/tmp/ros; ulimit -v 40000000
python -m pytest -q -p no:cacheprovider --confcutdir=test/experiments_test/robocasa_atomic_tasks_test test/experiments_test/robocasa_atomic_tasks_test/test_slide_oven_rack.py -k out_from_fully_in > /opt/cram/runs/test/$2.log 2>&1; echo "$2 exit $?" >> /opt/cram/runs/test/exits.txt; }
t /opt/cram/co_test old_code & t /opt/cram/co_path new_code & wait
cat /opt/cram/runs/test/exits.txt; grep -hE "^(FAILED|ERROR|E  )|passed|failed" /opt/cram/runs/test/*.log | cut -c1-250 | tail -20
grep -q "new_code exit 0" /opt/cram/runs/test/exits.txt || { echo STOPPED; exit 1; }
cd /opt/cram
for s in 70 71 72 73 74 75 76 77 78 79; do echo "/opt/cram/bin/one.sh /opt/cram/co_path /opt/cram/runs/repaired as_it_is $s"; echo "/opt/cram/bin/one.sh /opt/cram/co_cause /opt/cram/runs/unrepaired as_it_is $s"; done > queue4
xargs -a queue4 -d '\n' -P 3 -I{} bash -c '{}'
for v in repaired unrepaired; do python3 -I old/rack_stays_in/helpers/count.py runs/$v | cut -c1-420; python3 -I bin/measures.py runs/$v; done
