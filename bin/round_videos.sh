#!/bin/bash
# round_videos.sh : replays with a camera, never counted: the counted chain on seed 104, the cause test on seed 108
bash /opt/cram/bin/whole.sh /opt/cram/runs/video_whole 104 --video /opt/cram/runs/whole_chain_seed_104.mp4 &
bash /opt/cram/bin/moved.sh /opt/cram/runs/video_moved 108 --video /opt/cram/runs/moved_by_hand_seed_108.mp4 &
wait
