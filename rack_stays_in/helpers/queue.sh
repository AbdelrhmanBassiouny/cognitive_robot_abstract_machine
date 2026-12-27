#!/bin/bash
# all counted runs of A, B1 and C, three at a time, in this order
R=/opt/cram/records; O=/opt/cram/co_old; K=/opt/cram/corrected
P='--jobs "food onto the tray" "rack in"'
{ for v in "A1_return_old_stand $O --start-posture-between-jobs" "A2_return_old_stand_again $O --start-posture-between-jobs" "B1_no_return_old_stand_unrepaired $O --park-between-jobs" "A3_return_corrected_stand $K --start-posture-between-jobs"; do set -- $v
  for s in 40 42 43 44 49; do echo "/opt/cram/one.sh $2 $R/$1 seed_$s $s $P $3"; done; done
  for s in 60 61 62 63 64; do echo "SCRIPT=/opt/cram/bin/run_half_out.py /opt/cram/one.sh $O $R/C_rack_starts_half_out seed_$s $s --jobs \"rack out\""; done
  for s in 40 42 43 44 49; do echo "/opt/cram/one.sh $O $R/A4_whole_chain seed_$s $s --start-posture-between-jobs"; done
} | xargs -d '\n' -P 3 -I{} bash -c '{}'
