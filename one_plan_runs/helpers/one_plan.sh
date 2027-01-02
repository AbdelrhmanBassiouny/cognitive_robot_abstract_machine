cd /opt/cram/co_rival; . /opt/cram/env.sh; export CRAM_ORM_BUILD=never PYTHONPATH=$PWD/experiments/src:$PWD/giskardpy/src:$PWD/semantic_digital_twin/src:/opt/cram/bin:$PYTHONPATH ROS_LOG_DIR=/tmp/ros
ulimit -v 40000000; python /opt/cram/bin/one_plan.py "$@"
