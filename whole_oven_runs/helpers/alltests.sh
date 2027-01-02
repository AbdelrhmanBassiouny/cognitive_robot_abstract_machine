#!/bin/bash
D=test/experiments_test/robocasa_atomic_tasks_test; mkdir -p /tmp/all
for t in test_pick_place_counter_to_oven test_oven_chain test_slide_oven_rack test_open_oven test_close_oven test_opening_the_oven_door test_taking_hold_from_above test_closing_on_a_body test_lowering_until_touching test_back_off test_oven_kitchen test_counter_to_oven_trials test_oven_rack_trials test_oven_door_trials; do [ -f /opt/cram/co_all/$D/$t.py ] && echo $t; done |
xargs -P3 -I{} bash -c 'T=3600 N=14 bash /opt/cram/bin/t.sh /opt/cram/co_all '$D' '$D'/{}.py > /tmp/all/{}.log 2>&1'
echo ALL_DONE > /tmp/all/done
