#!/bin/bash
# the counted runs of the repair and the extra rounds, three at a time, after queue.sh has ended
while pgrep -f /opt/cram/queue.sh >/dev/null; do sleep 3; done
R=/opt/cram/records; N='--jobs "food onto the tray" "rack in" --park-between-jobs'
{ for v in "B2_no_return_old_stand_keeps_rack_in keep_old" "B3_no_return_corrected_stand_keeps_rack_in keep_corrected" \
 "B1_round_2 co_old" "B2_round_2 keep_old" "B1_round_3 co_old" "B2_round_3 keep_old"; do set -- $v
  for s in 40 42 43 44 49; do echo "/opt/cram/one.sh /opt/cram/$2 $R/$1 seed_$s $s $N"; done; done
} | xargs -d '\n' -P 3 -I{} bash -c '{}'
