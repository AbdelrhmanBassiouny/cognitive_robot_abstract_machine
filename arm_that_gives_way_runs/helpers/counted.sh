#!/bin/bash
# the counted runs of PLAN.md, then the check in other jobs
export CO=/opt/cram/co_way
bash /opt/cram/bin/many.sh 3 /opt/cram/runs/counted "as_it_is relax_once arm_gives_way relax_once+arm_gives_way" "120 121 122 123 124 125 126 127 128 129"
echo COUNTED_DONE
bash /opt/cram/bin/many.sh 3 /opt/cram/runs/door_open "as_it_is arm_gives_way" "120 121 122 123 124" --jobs door_open
bash /opt/cram/bin/many.sh 3 /opt/cram/runs/rack_in "as_it_is arm_gives_way" "120 121 122 123 124" --jobs rack_in
echo ALL_DONE
