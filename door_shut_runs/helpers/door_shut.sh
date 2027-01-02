#!/bin/bash
# door_shut.sh : each oven with the old code, the new code, and the handle left on
L="2:1:1:Oven033 2:4:1:Oven032 31:10:1:Oven043 2:2:1:Oven037 2:5:1:Oven036 2:11:1:Oven039 2:3:1:Oven031 2:6:1:Oven040 2:12:1:Oven042 4:13:1:Oven051 2:17:1:Oven046 2:21:1:Oven041 2:14:1:Oven054 2:19:1:Oven053 34:24:1:Oven038 2:16:1:Oven047 42:54:1:Oven052 35:20:1:Oven050 2:42:1:Oven044 2:43:1:Oven034 2:48:1:Oven045"
mkdir -p /opt/cram/runs/shut
for c in new old whole; do for k in $L; do echo $c $k; done; done | xargs -P3 -L1 bash -c '
co=/opt/cram/co_new; [ $0 = old ] && co=/opt/cram/co_three; . /opt/cram/env.sh; export CRAM_ORM_BUILD=never PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH
cd $co; ulimit -v 40000000; timeout 900 python /opt/cram/bin/door_shut.py /opt/cram/runs/shut/door_shut.jsonl $0 $1 > /opt/cram/runs/shut/$0_${1//:/_}.log 2>&1; echo "$0 $1 exit $?" >> /opt/cram/runs/shut/exits.txt'
echo SHUT_DONE
