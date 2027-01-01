#!/bin/bash
# push_records.sh MESSAGE : copies runs, scripts and versions to the records branch and pushes it
set -e
repo=/home/user/cognitive_robot_abstract_machine; d=/opt/cram/records
if [ ! -d $d ]; then git -C $repo worktree add -q --detach $d; cd $d; git checkout -q --orphan experiment/whole-oven-chain-runs; git rm -rfq . ; fi
cd $d; mkdir -p bin records setup
cp /opt/cram/bin/{whole.sh,alone.sh,moved.sh,moved_by_hand.py,round_whole.sh,round_moved.sh,count_whole.py,compare_pulls.py,push_records.sh,assets.py,table.py,round_videos.sh} bin/
cp /opt/cram/{setup.sh,env.sh} /opt/cram/rec/{ros_packages.txt,robosuite_for_mujoco_4.patch} setup/; cp /opt/cram/packages_now.txt setup/packages.txt
bash /opt/cram/rec/bin/collect.sh /opt/cram/runs records
[ -f /opt/cram/README_records.md ] && cp /opt/cram/README_records.md README.md
git add -A; git commit -q -m "$1

Made with AI assistance"; git push -q -u origin experiment/whole-oven-chain-runs; git log -1 --format='%h %an'
