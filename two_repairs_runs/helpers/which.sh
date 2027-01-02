#!/bin/bash
for s in 100 40; do for v in right_end left_end back_to_start right_end_far; do echo "$v $s"; done; done |
xargs -P3 -L1 bash -c 'bash /opt/cram/bin/one.sh /opt/cram/co_stand /opt/cram/runs/which/$0 $0 $1 --jobs door_open rack_out --start-posture-between-jobs'
echo WHICH_DONE
