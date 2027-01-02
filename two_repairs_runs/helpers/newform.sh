#!/bin/bash
while pgrep -f "bin/seed70.sh" >/dev/null; do sleep 5; done
for a in "a as_it_is 70 rack_out" "a as_it_is 120 rack_out" "a as_it_is 75 rack_out" "a as_it_is 200 food_onto_the_tray" "a as_it_is 208 food_onto_the_tray" "a as_it_is 72 rack_out" "b as_it_is 70 rack_out" "a as_it_is 121 rack_out" "a old_bound_on_the_arm_only 70 rack_out" "b old_bound_on_the_arm_only 70 rack_out"; do echo "$a"; done |
xargs -P3 -L1 bash -c 'bash /opt/cram/bin/one.sh /opt/cram/co_way /opt/cram/runs/newform/$1_$0 $1 $2 --jobs $3'
echo DONE
