#!/bin/bash
# round_whole.sh : the 15 counted chains, then the two parts alone on the same seeds; three runs at a time
B=/opt/cram/bin; R=/opt/cram/runs; S="40 42 43 44 49 100 101 102 103 104 105 106 107 108 109"
{ for s in $S; do echo "$B/whole.sh $R/whole_chain $s"; done
  for s in $S; do echo "$B/alone.sh $R/rack_out_alone $s 'rack out'"; done
  for s in $S; do echo "$B/alone.sh $R/last_four_jobs $s 'food onto the tray' 'rack in' 'door shut' 'oven on'"; done; } > $R/queue
xargs -a $R/queue -d '\n' -P 3 -I{} bash -c "bash {}"
