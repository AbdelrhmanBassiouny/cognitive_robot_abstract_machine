#!/bin/bash
# many.sh PARALLEL OUTROOT "VARIANT..." "SEED..." [JOBS...] : every variant on every seed
p=$1; root=$2; vs=$3; ss=$4; shift 4; j=()
for s in $ss; do for v in $vs; do j+=("${CO:-/home/user/cognitive_robot_abstract_machine} $root/$v $v $s $*"); done; done
bash /opt/cram/bin/batch.sh $p "${j[@]}"
