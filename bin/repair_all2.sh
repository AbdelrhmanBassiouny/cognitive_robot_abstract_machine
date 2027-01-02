( for s in 215 222 207 216; do echo with2 $s; done; for s in $(seq 223 232); do echo before $s; echo with2 $s; done ) | xargs -P 3 -L 1 /opt/cram/bin/repair_trial.sh
