#!/bin/bash
# t.sh CHECKOUT CONFCUTDIR TESTS... : tests as CI runs them, memory capped
co=$1; cut=$2; shift 2; . /opt/cram/env.sh; cd $co; ulimit -v 25000000
CI=true PYTHONPATH=$co/experiments/src:$co/giskardpy/src:$co/semantic_digital_twin/src:$PYTHONPATH timeout ${T:-900} python -m pytest -q --confcutdir=$cut "$@" 2>&1 | grep -vE 'WARN' | tail -${N:-30}
