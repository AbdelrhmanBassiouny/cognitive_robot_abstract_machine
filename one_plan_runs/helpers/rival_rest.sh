#!/bin/bash
# the rest: kitchen A went on from where one try hung; D and A with the door opened only as far as needed
O=/opt/cram/runs/rival; printf '%s\n' "46 400 7 1 rest" "0 400 7 1 0.84" "0 403 12 1 0.84" | xargs -P2 -I{} bash -c 'set -- {}; s=$5; a=$5; [ $5 = rest ] && a=; FIRST=$1 timeout 3000 bash /opt/cram/bin/one_plan.sh $2 $3 $4 '$O'/rounds.jsonl 5000 2400 $a > '$O'/run_$2_$s.log 2>&1; echo "$2 $s exit $?" >> '$O'/exits.txt'
