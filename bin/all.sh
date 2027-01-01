#!/bin/bash
# all counted runs, three at a time
{ for r in 1 2; do for s in $(seq 200 209); do for c in old new; do echo food $c $s $r; done; done; done
for s in 1 0; do for r in 1 2; do for t in TurnOnSinkFaucet TurnOffSinkFaucet TurnSinkSpout AdjustWaterTemperature; do for lk in "LAYOUT014 look" "LAYOUT014 nolook" "LAYOUT004 look" "LAYOUT007 look"; do set -- $lk; for c in old new; do echo sink $c $t $1 $s $r $2; done; done; done; done; done; } > /opt/cram/out/runs/todo.txt
xargs -P 3 -L 1 /opt/cram/bin/one.sh < /opt/cram/out/runs/todo.txt
echo all done
