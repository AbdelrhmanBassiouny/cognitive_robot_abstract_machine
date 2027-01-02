#!/bin/bash
# survey.sh SCRIPT OUT ITEMS... : one process per 3 items, 3 at a time
s=$1; o=$2; shift 2
cd /opt/cram/co_all; . ../env.sh; export PYTHONPATH=$PWD/experiments/src:$PWD/giskardpy/src:$PWD/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH
printf '%s\n' "$@" | xargs -P3 -n 3 sh -c 'python /opt/cram/bin/'$s' '$o' "$@" >/dev/null 2>&1 || true' x; echo SURVEY_DONE
