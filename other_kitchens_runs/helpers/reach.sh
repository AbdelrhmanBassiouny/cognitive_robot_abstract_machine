#!/bin/bash
cd /opt/cram/co_all; . ../env.sh; export PYTHONPATH=$PWD/experiments/src:$PWD/giskardpy/src:$PWD/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH
xargs -P3 -L1 python /opt/cram/bin/could_be_done.py > /tmp/reach.log 2>&1; echo REACH_DONE
