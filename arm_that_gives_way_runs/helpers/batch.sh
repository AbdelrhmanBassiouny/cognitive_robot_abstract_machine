#!/bin/bash
# batch.sh PARALLEL JOB... : each job "CHECKOUT FOLDER VARIANT SEED [JOBS...]"; at most PARALLEL at a time
p=$1; shift; printf '%s\n' "$@" | xargs -P $p -I{} bash -c 'bash /opt/cram/bin/one.sh {}'; echo BATCH_DONE
