#!/bin/bash
# the 36 follow-up runs of the temperature task, two at a time while tests run beside them
{ for r in 1 2; do for lk in "LAYOUT004 look" "LAYOUT007 look" "LAYOUT014 nolook"; do set -- $lk
for s in 1 0; do echo sink changed AdjustWaterTemperature $1 $s $r $2; done
for s in 2 3; do for c in old changed; do echo sink $c AdjustWaterTemperature $1 $s $r $2; done; done; done; done; } > /opt/cram/out/followup_todo.txt
xargs -P 2 -L 1 /opt/cram/bin/one.sh < /opt/cram/out/followup_todo.txt
echo all done
