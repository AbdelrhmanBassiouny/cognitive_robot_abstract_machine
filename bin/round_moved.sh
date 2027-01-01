#!/bin/bash
# round_moved.sh : after round_whole.sh, the cause test on the 15 seeds; three runs at a time
while pgrep -f round_whole.sh >/dev/null || ! [ -s /opt/cram/runs/try_moved/exits.txt ]; do sleep 5; done
printf '%s\n' 40 42 43 44 49 100 101 102 103 104 105 106 107 108 109 | xargs -P 3 -I{} bash /opt/cram/bin/moved.sh /opt/cram/runs/moved_by_hand {}
