#!/bin/bash
# collect.sh RUNS RECORDS : copies the runs, each report and probe compressed
for f in $(cd $1 && find . -type f -not -path "./test_setup_error/*" -not -path "./test_container_restarted/*"); do
  mkdir -p $2/$(dirname $f)
  case $f in *.json|*.probe) gzip -9nc $1/$f > $2/$f.gz;; *) cp $1/$f $2/$f;; esac
done
