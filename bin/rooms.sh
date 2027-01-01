. /opt/cram/env.sh; co=/home/user/cognitive_robot_abstract_machine; cd $co
export PYTHONPATH=/opt/cram/stub:$co/experiments/src:$PYTHONPATH CRAM_ORM_BUILD=never
ulimit -v 40000000
for l in "2 3 4" "5 6 8" "10 11 12" "13 14 15" "16 17 18" "19 20 21" "22 23 24" "25 26 27" "28 29 30"; do python /opt/cram/bin/room_at_the_sink.py $l 2>&1 | grep ROOM >> /opt/cram/out/room/rooms.txt; done
