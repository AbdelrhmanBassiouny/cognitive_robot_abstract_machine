#!/bin/bash
. /opt/cram/env.sh; cd ${CO:-/home/user/cognitive_robot_abstract_machine}
export PYTHONPATH=/opt/cram/testing:/opt/cram/stub:$PWD/experiments/src:$PYTHONPATH CRAM_ORM_BUILD=never; ulimit -v 40000000
python -m pytest -q -p no_generated_orm "$@"
