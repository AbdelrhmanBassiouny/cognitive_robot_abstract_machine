#!/bin/bash
( true
  for s in 100 101 102 40 42 43 44 49 103 104 105 106 107 108 109; do echo "stand stand_chain $s --jobs door_open rack_out --start-posture-between-jobs"; done
  for s in 70 71 72 73 74 75 76 77 78 79; do echo "stand stand_alone $s --jobs rack_out"; done ) |
xargs -P3 -L1 bash -c 'c=$0; f=$1; s=$2; shift 2; bash /opt/cram/bin/one.sh /opt/cram/co_$c /opt/cram/runs/$f as_it_is $s "$@"'
echo STAND_DONE
