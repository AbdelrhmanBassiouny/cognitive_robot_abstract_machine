. /opt/ros/jazzy/setup.bash
[ -f /opt/cram/ws/install/setup.bash ] && . /opt/cram/ws/install/setup.bash
. /opt/cram/venv/bin/activate
export CRAM_ORM_BUILD=never MUJOCO_GL=osmesa PYTHONUNBUFFERED=1 ROS_LOG_DIR=/tmp/ros OMP_NUM_THREADS=1
