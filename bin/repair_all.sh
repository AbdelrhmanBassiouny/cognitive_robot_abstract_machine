( for s in 202 203 204 200 205 206 207 208 209 210 211 212; do echo with $s; done; for s in $(seq 213 222); do echo before $s; echo with $s; done ) | xargs -P 3 -L 1 /opt/cram/bin/repair_trial.sh
