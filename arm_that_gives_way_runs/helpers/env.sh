source /opt/ros/jazzy/setup.bash
[ -f /opt/cram/msgs_ws/install/setup.bash ] && source /opt/cram/msgs_ws/install/setup.bash
source /opt/cram/venv/bin/activate
export MUJOCO_GL=egl ROS_LOG_DIR=/tmp/ros CRAM_ORM_BUILD=never
