#!/bin/bash
# seed70.sh : the bound on more joints, rack out alone; repeats go to folders of their own
for a in "arm_bounded 70 a" "as_it_is 70 a" "arm_and_lift_bounded 70 a" "arm_bounded 70 b" "arm_and_lift_bounded 70 b" "arm_bounded 75 a" "arm_bounded 72 a" "as_it_is 70 b"; do echo "$a"; done |
xargs -P${P:-3} -L1 bash -c 'bash /opt/cram/bin/one.sh /opt/cram/co_way /opt/cram/runs/bound/$0_$2 $0 $1'
